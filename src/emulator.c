/* Impairment emulator: relays datagrams between sender and receiver (#8, #14, #15). */

#include "udp.h"
#include "log.h"
#include "packet.h"
#include "prng.h"

#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <poll.h>
#include <signal.h>
#include <ctype.h>
#include <inttypes.h>

typedef enum {
    ACTION_DROP,
    ACTION_CORRUPT,
    ACTION_DUPLICATE,
    ACTION_REORDER,
    ACTION_DELAY
} action_type_t;

typedef struct {
    action_type_t type;
    bool is_ack;
    uint64_t index;
    uint32_t delay_ms;
} scenario_action_t;

typedef struct {
    uint64_t rate_bps;
    uint32_t queue_capacity;
    uint32_t delay_ms;
    uint32_t jitter_ms;
    double loss;
    double corruption;
    double duplication;
    double reordering;
} direction_config_t;

typedef struct {
    uint16_t listen_port;
    uint16_t receiver_port;
    char log_path[1024];
    uint32_t seed;
    direction_config_t data;
    direction_config_t ack;
    scenario_action_t *actions;
    size_t action_count;
    size_t action_capacity;
} emulator_config_t;



typedef struct queued_packet {
    uint8_t *bytes;
    size_t size;
    uint64_t id;

    uint8_t type;
    uint8_t flags;
    uint16_t len;
    uint32_t num;

    uint64_t tx_start_us;
    uint64_t tx_end_us;
    uint64_t arrival_us;
    int64_t jitter_us;
    uint64_t extra_delay_us;
    bool duplicate;
    bool reorder;
    struct queued_packet *next;
} queued_packet_t;

typedef struct {
    queued_packet_t *head;
    queued_packet_t *tail;
    size_t count;
} packet_queue_t;

typedef struct {
    direction_config_t config;
    packet_queue_t waiting;
    packet_queue_t propagating;
    queued_packet_t *transmitting;
    queued_packet_t *held_packet;
    uint64_t received_count;
    const char *name;
    prng_t rng;
    uint64_t last_arrival_us;
} direction_state_t;

typedef struct {
    bool loss;
    bool corruption;
    bool duplication;
    bool reordering;
    double jitter;
    uint64_t extra_delay_us;
    uint32_t corrupt_bit;
} impairment_decisions_t;

static volatile sig_atomic_t running = 1;

static impairment_decisions_t draw_impairments(
    direction_state_t *state)
{
    impairment_decisions_t decisions = {0};

    decisions.loss =
        prng_chance(&state->rng, state->config.loss);

    decisions.corruption =
        prng_chance(&state->rng, state->config.corruption);

    decisions.duplication =
        prng_chance(&state->rng, state->config.duplication);

    decisions.reordering =
        prng_chance(&state->rng, state->config.reordering);

    decisions.jitter = prng_uniform(&state->rng);

    decisions.corrupt_bit = prng_next(&state->rng);

    return decisions;
}

static void apply_actions(const emulator_config_t *config, const direction_state_t *state, impairment_decisions_t *decisions)
{
    bool is_ack = strcmp(state->name, "ack") == 0;

    for (size_t i = 0; i < config->action_count; i++) {

        const scenario_action_t *action = &config->actions[i];

        if (action->is_ack != is_ack || action->index != state->received_count) {
            continue;
        }

        switch (action->type) {
            case ACTION_DROP:
                decisions->loss = true;
                break;

            case ACTION_CORRUPT:
                decisions->corruption = true;
                break;

            case ACTION_DUPLICATE:
                decisions->duplication = true;
                break;

            case ACTION_REORDER:
                decisions->reordering = true;
                break;

            case ACTION_DELAY:
                decisions->extra_delay_us +=
                    (uint64_t)action->delay_ms * 1000ULL;
                break;
        }
    }
}

static char *trim(char *str)
{
    while (isspace((unsigned char)*str)) {
        str++;
    }

    char *end = str + strlen(str);

    while (end > str && isspace((unsigned char)end[-1])) {
        end--;
    }

    *end = '\0';

    return str;
}

static bool parse_uint(const char *str, uint64_t min,
                       uint64_t max, uint64_t *out)
{
    if (!isdigit((unsigned char)str[0])) {
        return false;
    }

    char *end;
    errno = 0;

    unsigned long long value = strtoull(str, &end, 10);

    if (errno != 0 || *end != '\0' ||
        value < min || value > max) {
        return false;
    }

    *out = value;

    return true;
}

static bool parse_probability(const char *str, double *out)
{
    char *end;
    errno = 0;

    double value = strtod(str, &end);

    if (errno != 0 || end == str || *end != '\0' ||
        !(value >= 0.0 && value <= 1.0)) {
        return false;
    }

    *out = value;

    return true;
}

static bool set_direction_config(
    direction_config_t *config,
    const char *key,
    const char *value)
{
    uint64_t number;

    if (strcmp(key, "rate_bps") == 0) {
        return parse_uint(value, 1, UINT64_MAX,
                          &config->rate_bps);
    }

    if (strcmp(key, "queue") == 0) {
        if (!parse_uint(value, 1, UINT32_MAX, &number)) {
            return false;
        }

        config->queue_capacity = (uint32_t)number;
        return true;
    }

    if (strcmp(key, "delay_ms") == 0) {
        if (!parse_uint(value, 0, UINT32_MAX, &number)) {
            return false;
        }

        config->delay_ms = (uint32_t)number;
        return true;
    }

    if (strcmp(key, "jitter_ms") == 0) {
        if (!parse_uint(value, 0, UINT32_MAX, &number)) {
            return false;
        }

        config->jitter_ms = (uint32_t)number;
        return true;
    }

    if (strcmp(key, "loss") == 0) {
        return parse_probability(value, &config->loss);
    }

    if (strcmp(key, "corruption") == 0) {
        return parse_probability(value, &config->corruption);
    }

    if (strcmp(key, "duplication") == 0) {
        return parse_probability(value, &config->duplication);
    }

    if (strcmp(key, "reordering") == 0) {
        return parse_probability(value, &config->reordering);
    }

    return false;
}


static bool set_config_value(
    emulator_config_t *config,
    const char *key,
    const char *value)
{
    uint64_t number;

    if (strcmp(key, "listen_port") == 0) {
        if (!parse_uint(value, 1, 65535, &number)) {
            return false;
        }

        config->listen_port = (uint16_t)number;
        return true;
    }

    if (strcmp(key, "receiver_port") == 0) {
        if (!parse_uint(value, 1, 65535, &number)) {
            return false;
        }

        config->receiver_port = (uint16_t)number;
        return true;
    }

    if (strcmp(key, "seed") == 0) {
        if (!parse_uint(value, 0, UINT32_MAX, &number)) {
            return false;
        }

        config->seed = (uint32_t)number;
        return true;
    }

    if (strcmp(key, "log_path") == 0) {
        if (*value == '\0' ||
            strlen(value) >= sizeof(config->log_path)) {
            return false;
        }

        strcpy(config->log_path, value);
        return true;
    }

    if (strncmp(key, "data_", 5) == 0) {
        return set_direction_config(
            &config->data, key + 5, value);
    }

    if (strncmp(key, "ack_", 4) == 0) {
        return set_direction_config(
            &config->ack, key + 4, value);
    }

    return false;
}

static bool add_action(emulator_config_t *config, scenario_action_t action)
{
    if (config->action_count == config->action_capacity) {

        size_t new_capacity = config->action_capacity == 0 ? 8 : config->action_capacity * 2;

        scenario_action_t *new_actions = realloc(config->actions, new_capacity * sizeof(scenario_action_t));

        if (new_actions == NULL) {
            return false;
        }

        config->actions = new_actions;
        config->action_capacity = new_capacity;
    }

    config->actions[config->action_count] = action;
    config->action_count++;

    return true;
}

static bool parse_action(emulator_config_t *config, char *text)
{
    char *saveptr = NULL;

    char *type = strtok_r(text, " \t", &saveptr);
    char *direction = strtok_r(NULL, " \t", &saveptr);
    char *index = strtok_r(NULL, " \t", &saveptr);
    char *delay = strtok_r(NULL, " \t", &saveptr);
    char *extra = strtok_r(NULL, " \t", &saveptr);

    if (type == NULL || direction == NULL || index == NULL || extra != NULL) {
        return false;
    }

    scenario_action_t action = {0};

    if (strcmp(type, "drop") == 0) {
        action.type = ACTION_DROP;
    } else if (strcmp(type, "corrupt") == 0) {
        action.type = ACTION_CORRUPT;
    } else if (strcmp(type, "duplicate") == 0) {
        action.type = ACTION_DUPLICATE;
    } else if (strcmp(type, "reorder") == 0) {
        action.type = ACTION_REORDER;
    } else if (strcmp(type, "delay") == 0) {
        action.type = ACTION_DELAY;
    } else {
        return false;
    }

    if (strcmp(direction, "data") == 0) {
        action.is_ack = false;
    } else if (strcmp(direction, "ack") == 0) {
        action.is_ack = true;
    } else {
        return false;
    }

    if (!parse_uint(index, 1, UINT64_MAX, &action.index)) {
        return false;
    }

    if (action.type == ACTION_DELAY) {
        uint64_t value;

        if (delay == NULL || !parse_uint(delay, 0, UINT32_MAX, &value)) {
            return false;
        }

        action.delay_ms = (uint32_t)value;

    } else if (delay != NULL) {
        return false;
    }

    return add_action(config, action);
}

static bool load_config(const char *path,
                        emulator_config_t *config)
{
    const char *required_keys[] = {
        "listen_port",
        "receiver_port",
        "log_path",
        "seed",
        "data_rate_bps",
        "ack_rate_bps",
        "data_queue",
        "ack_queue",
        "data_delay_ms",
        "ack_delay_ms",
        "data_jitter_ms",
        "ack_jitter_ms",
        "data_loss",
        "ack_loss",
        "data_corruption",
        "ack_corruption",
        "data_duplication",
        "ack_duplication",
        "data_reordering",
        "ack_reordering"
    };

    bool seen[20] = {false};

    FILE *file = fopen(path, "r");

    if (file == NULL) {
        perror("fopen");
        return false;
    }

    char line[2048];
    unsigned int line_number = 0;

    while (fgets(line, sizeof(line), file) != NULL) {
        line_number++;

        if (strchr(line, '\n') == NULL && !feof(file)) {
            fprintf(stderr, "Line %u is too long\n",
                    line_number);
            fclose(file);
            return false;
        }

        char *text = trim(line);

        if (*text == '\0' || *text == '#') {
            continue;
        }

        char *separator = strchr(text, '=');

        if (separator == NULL) {
            if (!parse_action(config, text)) {
                fprintf(stderr, "Invalid action at line %u\n", line_number);
                fclose(file);
                return false;
            }
        
            continue;
        }

        *separator = '\0';

        char *key = trim(text);
        char *value = trim(separator + 1);

        int index = -1;

        for (int i = 0; i < 20; i++) {
            if (strcmp(key, required_keys[i]) == 0) {
                index = i;
                break;
            }
        }

        if (index == -1) {
            fprintf(stderr, "Unknown key at line %u: %s\n",
                    line_number, key);
            fclose(file);
            return false;
        }

        if (seen[index]) {
            fprintf(stderr, "Duplicate key at line %u: %s\n",
                    line_number, key);
            fclose(file);
            return false;
        }

        if (!set_config_value(config, key, value)) {
            fprintf(stderr, "Invalid value at line %u: %s\n",
                    line_number, key);
            fclose(file);
            return false;
        }

        seen[index] = true;
    }

    bool success = !ferror(file);

    if (fclose(file) != 0 || !success) {
        return false;
    }

    for (int i = 0; i < 20; i++) {
        if (!seen[i]) {
            fprintf(stderr, "Missing key: %s\n",
                    required_keys[i]);
            return false;
        }
    }

    if (config->listen_port == config->receiver_port) {
        fprintf(stderr, "Ports must be different\n");
        return false;
    }

    if (config->data.jitter_ms > config->data.delay_ms ||
        config->ack.jitter_ms > config->ack.delay_ms) {
        fprintf(stderr, "Jitter cannot exceed delay\n");
        return false;
    }

    return true;
}

static queued_packet_t *packet_create(
    const uint8_t *bytes,
    size_t size,
    uint64_t id)
{
    queued_packet_t *packet = calloc(1, sizeof(*packet));

    if (packet == NULL) {
        return NULL;
    }

    packet->bytes = malloc(size);

    if (packet->bytes == NULL) {
        free(packet);
        return NULL;
    }

    memcpy(packet->bytes, bytes, size);

    packet->size = size;
    packet->id = id;

    packet->type = bytes[OFF_TYPE];
    packet->flags = bytes[OFF_FLAGS];
    packet->len = read_u16(bytes, OFF_LEN);
    packet->num = read_u32(bytes, OFF_NUM);

    return packet;
}

static void packet_destroy(queued_packet_t *packet)
{
    if (packet == NULL) {
        return;
    }

    free(packet->bytes);
    free(packet);
}

static void corrupt_packet(queued_packet_t *packet, uint32_t random_value)
{
    size_t bit_index = random_value % (packet->size * 8);

    size_t byte_index = bit_index / 8;
    size_t bit_offset = bit_index % 8;

    packet->bytes[byte_index] ^= (1U << bit_offset);
}

static void log_packet(const char *event, const direction_state_t *state, const queued_packet_t *packet, const char *reason, int dup)
{
    log_event(
    event,
    packet->type,
    packet->num,
    packet->len,
    packet->flags,
    "dir=%s id=%" PRIu64 " dup=%d reason=%s"
    " tx_start_us=%" PRIu64
    " tx_end_us=%" PRIu64
    " arrival_us=%" PRIu64,
    state->name,
    packet->id,
    dup,
    reason != NULL ? reason : "none",
    packet->tx_start_us,
    packet->tx_end_us,
    packet->arrival_us
    );
}
static void queue_push(packet_queue_t *queue,queued_packet_t *packet)
{
    packet->next = NULL;

    if (queue->tail == NULL) {
        queue->head = packet;
    } else {
        queue->tail->next = packet;
    }

    queue->tail = packet;
    queue->count++;
}

static queued_packet_t* queue_pop(packet_queue_t *queue)
{
    if (queue->head == NULL) {
        return NULL;
    }

    queued_packet_t *packet = queue->head;

    queue->head = packet->next;

    if (queue->head == NULL) {
        queue->tail = NULL;
    }

    queue->count--;

    packet->next = NULL;

    return packet;
}

static void queue_insert_sorted(packet_queue_t *queue, queued_packet_t *packet)
{
    queued_packet_t *current = queue->head;
    queued_packet_t *previous = NULL;

    while (current != NULL &&current->arrival_us <= packet->arrival_us) {

        previous = current;
        current = current->next;
    }

    packet->next = current;

    if (previous == NULL) {
        queue->head = packet;
    } else {
        previous->next = packet;
    }

    if (current == NULL) {
        queue->tail = packet;
    }

    queue->count++;
}

static void queue_clear(packet_queue_t *queue)
{
    while (queue->head != NULL) {
        packet_destroy(queue_pop(queue));
    }
}

static uint64_t transmission_time_us(size_t size, uint64_t rate_bps)
{
    uint64_t numerator = (uint64_t)size * 8ULL * 1000000ULL;

    uint64_t duration = numerator / rate_bps;

    if (numerator % rate_bps != 0) {
        duration++;
    }

    return duration;
}

static void start_transmission(direction_state_t *state, uint64_t now)
{
    if (state->transmitting != NULL || state->waiting.head == NULL) {
        return;
    }

    queued_packet_t *packet = queue_pop(&state->waiting);

    packet->tx_start_us = now;
    packet->tx_end_us = now + transmission_time_us(packet->size, state->config.rate_bps);
    state->transmitting = packet;

    log_packet("tx_start", state, packet, NULL,0);
}

static void finish_transmission(direction_state_t *state, uint64_t now)
{
    while (state->transmitting != NULL && state->transmitting->tx_end_us <= now) 
    {

        queued_packet_t *packet = state->transmitting;

        uint64_t finished_at = packet->tx_end_us;

        int64_t delay_us = (int64_t)state->config.delay_ms * 1000 + packet->jitter_us;
    
        packet->arrival_us = finished_at + (uint64_t)delay_us;
    
        if (packet->arrival_us < state->last_arrival_us) {
            packet->arrival_us = state->last_arrival_us;
        }
    
        state->last_arrival_us = packet->arrival_us;

        packet->arrival_us += packet->extra_delay_us;

        log_packet("tx_end", state, packet, NULL,0);

        state->transmitting = NULL;
        
        queue_insert_sorted(&state->propagating, packet);

        start_transmission(state, finished_at);

    }

}
static bool deliver_packet(direction_state_t *state, int fd, const struct sockaddr_in *destination, queued_packet_t *packet)
{
    ssize_t sent = sendto(
        fd,
        packet->bytes,
        packet->size,
        0,
        (const struct sockaddr *)destination,
        sizeof(*destination)
    );

    if (sent < 0 || (size_t)sent != packet->size) {
        log_packet("drop", state, packet, "send_failed",0);
        packet_destroy(packet);
        return false;
    }

    log_packet("forward", state, packet, NULL,0);

    if (packet->duplicate) {
        ssize_t duplicate_sent = sendto(
            fd,
            packet->bytes,
            packet->size,
            0,
            (const struct sockaddr *)destination,
            sizeof(*destination)
        );

        if (duplicate_sent < 0 ||
            (size_t)duplicate_sent != packet->size) {
            log_packet("drop", state, packet, "send_failed",1);
            packet_destroy(packet);
            return false;
        }

        log_packet("duplicate", state, packet, NULL,1);
    }

    packet_destroy(packet);
    return true;
}
static bool forward_packets(
    direction_state_t *state,
    int fd,
    const struct sockaddr_in *destination,
    uint64_t now)
{
    while (state->propagating.head != NULL &&
           state->propagating.head->arrival_us <= now) {

        queued_packet_t *packet =
            queue_pop(&state->propagating);

        if (packet->reorder &&
            state->held_packet == NULL) {

            state->held_packet = packet;

            log_packet("reorder", state, packet, NULL,0);

            continue;
        }

        if (!deliver_packet(state, fd, destination, packet)) {
            return false;
        }

        if (state->held_packet != NULL) {

            queued_packet_t *held = state->held_packet;

            state->held_packet = NULL;

            if (!deliver_packet(state, fd, destination, held)) {
                return false;
            }
        }
    }

    return true;
}
static bool receive_packet(
    int fd,
    direction_state_t *data,
    direction_state_t *ack,
    const struct sockaddr_in *receiver_addr,
    struct sockaddr_in *sender_addr,
    bool *sender_known,
    uint64_t *next_id,
    const emulator_config_t *config)
{
    uint8_t buffer[MAX_PKT];

    struct sockaddr_in source = {0};
    socklen_t source_len = sizeof(source);

    ssize_t received = recvfrom(
        fd,
        buffer,
        sizeof(buffer),
        0,
        (struct sockaddr *)&source,
        &source_len
    );

    if (received < 0) {
        if (errno == EINTR) {
            return true;
        }

        perror("recvfrom");
        return false;
    }

    if (received < HDR_LEN) {
        return true;
    }

    direction_state_t *state;

    if (source.sin_port == receiver_addr->sin_port &&
        source.sin_addr.s_addr == receiver_addr->sin_addr.s_addr) {

        if (!*sender_known) {
            return true;
        }

        state = ack;

    } else {

        if (!*sender_known) {
            *sender_addr = source;
            *sender_known = true;
        }

        if (source.sin_port != sender_addr->sin_port ||
            source.sin_addr.s_addr != sender_addr->sin_addr.s_addr) {
            return true;
        }

        state = data;
    }

    state->received_count++;

    uint64_t id = (*next_id)++;

    queued_packet_t *packet = packet_create(buffer, (size_t)received, id);

    if (packet == NULL) {
        fprintf(stderr, "Failed to allocate packet\n");
        return false;
    }

    log_packet("recv", state, packet, NULL,0);

    uint64_t now = now_us();

    finish_transmission(state, now);

    impairment_decisions_t decisions = draw_impairments(state);
    apply_actions(config, state, &decisions);

    if (decisions.loss) {
        log_packet("drop", state, packet, "loss",0);
        packet_destroy(packet);
        return true;
    }
    
    if (state->waiting.count >= state->config.queue_capacity) {
        log_packet("drop", state, packet, "queue_full",0);
        packet_destroy(packet);
        return true;
    }

    if (decisions.corruption) {
        corrupt_packet(packet, decisions.corrupt_bit);
        log_packet("corrupt", state, packet, NULL,0);
    }

    packet->jitter_us = (int64_t)(
        (2.0 * decisions.jitter - 1.0)
        * state->config.jitter_ms
        * 1000.0
    );
    packet->duplicate = decisions.duplication;
    packet->reorder = decisions.reordering;
    packet->extra_delay_us = decisions.extra_delay_us;

    queue_push(&state->waiting, packet);
    log_packet("enqueue", state, packet, NULL,0);
    start_transmission(state, now);

    return true;
}

static uint64_t next_event_us(const direction_state_t *state)
{
    uint64_t earliest = UINT64_MAX;

    if (state->transmitting != NULL) {
        earliest = state->transmitting->tx_end_us;
    }

    if (state->propagating.head != NULL &&
        state->propagating.head->arrival_us < earliest) {

        earliest = state->propagating.head->arrival_us;
    }

    return earliest;
}

static int poll_timeout_ms(
    const direction_state_t *data,
    const direction_state_t *ack,
    uint64_t now)
{
    uint64_t data_event = next_event_us(data);
    uint64_t ack_event = next_event_us(ack);

    uint64_t earliest = data_event;

    if (ack_event < earliest) {
        earliest = ack_event;
    }

    if (earliest == UINT64_MAX) {
        return 1000;
    }

    if (earliest <= now) {
        return 0;
    }

    uint64_t remaining = earliest - now;

    uint64_t timeout = remaining / 1000ULL;

    if (remaining % 1000ULL != 0) {
        timeout++;
    }

    if (timeout > INT_MAX) {
        return INT_MAX;
    }

    return (int)timeout;
}

static void handle_signal(int signal_number)
{
    (void)signal_number;

    running = 0;
}

static bool setup_signals(void)
{
    struct sigaction action = {0};

    action.sa_handler = handle_signal;

    if (sigemptyset(&action.sa_mask) == -1) {
        perror("sigemptyset");
        return false;
    }

    if (sigaction(SIGINT, &action, NULL) == -1) {
        perror("sigaction");
        return false;
    }

    if (sigaction(SIGTERM, &action, NULL) == -1) {
        perror("sigaction");
        return false;
    }

    return true;
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <scenario_file>\n",
                argv[0]);
        return 2;
    }

    emulator_config_t config = {0};

    if (!load_config(argv[1], &config)) {
        free(config.actions);
        return 2;
    }

    if (!setup_signals()) {
        free(config.actions);
        return 2;
    }

    int fd = udp_open(config.listen_port);

    if (fd < 0) {
        free(config.actions);
        perror("udp_open");
        return 2;
    }

    if (log_open(config.log_path, "emulator") != 0) {
        free(config.actions);
        perror("log_open");
        close(fd);
        return 2;
    }

    log_event("start", 0, 0, 0, 0,
        "listen_port=%u receiver_port=%u seed=%" PRIu32,
        (unsigned int)config.listen_port,
        (unsigned int)config.receiver_port,
        config.seed);

    struct sockaddr_in receiver_addr = udp_addr(config.receiver_port);

    struct sockaddr_in sender_addr = {0};

    bool sender_known = false;

    direction_state_t data = {0};
    direction_state_t ack = {0};

    data.config = config.data;
    ack.config = config.ack;

    data.name = "data";
    ack.name = "ack";

    prng_init(&data.rng, config.seed);
    prng_init(&ack.rng, config.seed ^ 0x80000000U);

    uint64_t next_id = 1;

    printf("Emulator listening on port %u\n",(unsigned int)config.listen_port);

    struct pollfd pfd = {0};

    pfd.fd = fd;
    pfd.events = POLLIN;
           
    int exit_code = 0;
           
    while (running) {
        uint64_t now = now_us();

           
        finish_transmission(&data, now);
        finish_transmission(&ack, now);
           
        if (!forward_packets(&data, fd, &receiver_addr, now)) {
            exit_code = 2;
            break;
       }
       
        if (sender_known) {
           if (!forward_packets(&ack, fd, &sender_addr, now)) {
               exit_code = 2;
               break;
            }
        }
           
        int timeout = poll_timeout_ms(&data, &ack, now_us());
           
        if (!running) {
           break;
        }
           
        int result = poll(&pfd, 1, timeout > 1000 ? 1000 : timeout);
       
        if (result < 0) {
            if (errno == EINTR) {
                continue;
            }
           
            perror("poll");
            exit_code = 2;
            break;
        }
           
        if (pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) {
            fprintf(stderr, "Socket polling error\n");
            exit_code = 2;
            break;
        }
           
        if (result > 0 && (pfd.revents & POLLIN)) {
            now = now_us();
           
            finish_transmission(&data, now);
            finish_transmission(&ack, now);
           
            if (!receive_packet(fd, &data, &ack, &receiver_addr, &sender_addr, &sender_known, &next_id, &config)) {
                exit_code = 2;
                break;
            }
        }
    }
           
    queue_clear(&data.waiting);
    queue_clear(&data.propagating);
    packet_destroy(data.transmitting);
    packet_destroy(data.held_packet);

    queue_clear(&ack.waiting);
    queue_clear(&ack.propagating);
    packet_destroy(ack.transmitting);
    packet_destroy(ack.held_packet);
           
    close(fd);
           
    if (log_close() != 0) {
        perror("log_close");
        exit_code = 2;
    }

    free(config.actions);

    return exit_code;
}