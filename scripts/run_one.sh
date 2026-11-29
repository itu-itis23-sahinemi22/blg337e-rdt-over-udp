#!/usr/bin/env bash
#
# one run (issue #10): the receiver, the emulator and the sender over loopback, one transfer of
# data/test.bin, and the SHA-256 check of the received file.
#
#   scripts/run_one.sh -o <run dir> -c <scenario> -s <seed> -p <sw|gbn|sr> [-w W] [-k k]
#                      [-S "<sender options>"] [-R "<receiver options>"]
#
# -w and -k go to both programs (defaults 16 and 7), -S and -R to one side only, e.g.
# -S "-x 20" -R "-q 45000". the run dir must be under runs/ and is emptied first. afterwards it
# holds:
#
#   emulator.conf    the scenario with seed, log_path and the two ports replaced: replaced, not
#                    appended, since docs/interfaces.md section 7.2 rejects duplicate keys
#   params.txt       protocol, w (1 for sw, whose window is always 1), k, seed, scenario,
#                    sender_args, receiver_args
#   sender.log, receiver.log, emulator.log    the three logs (section 6)
#   result.txt       input_sha256, output_sha256, hash_match (yes/no), sender_status,
#                    receiver_status, emulator_status (exit statuses, or not_started),
#                    timeout (yes/no)
#   received.bin     only when the hashes differ, as evidence (Experiment 5)
#
# the programs start in the order of section 5.4, each once the one before has bound its port,
# so that no packet goes to a port that is not open yet: a lost first packet would cost the
# initial RTO of 1 s. after the sender, the receiver lingers -q ms and exits; then the emulator
# is stopped with SIGTERM, on which it flushes its log and exits with 0 (section 7.6).
#
# run from the repository root after make. exit status 0 when all three programs exit with 0
# and the hashes match, 1 otherwise (result.txt says why), 2 for a usage or set-up error, which
# leaves no result.txt.

set -u

EMULATOR=${EMULATOR:-bin/emulator} # can be replaced, to test this script with a stand-in
SENDER=bin/sender
RECEIVER=bin/receiver
INPUT=data/test.bin
EMULATOR_PORT=9001 # fixed ports: runs are sequential
RECEIVER_PORT=9002
LIMIT=${RUN_TIMEOUT:-600} # seconds per program: a hung run fails instead of blocking run_all.sh

usage() {
    echo "usage: scripts/run_one.sh -o <run dir> -c <scenario> -s <seed> -p <sw|gbn|sr>" \
        "[-w W] [-k k] [-S \"<sender options>\"] [-R \"<receiver options>\"]" >&2
    exit 2
}

# fail <message>: a set-up error, before anything has started
fail() {
    echo "run_one: $*" >&2
    exit 2
}

dir= scenario= seed= proto= w=16 k=7 sender_args= receiver_args=
while getopts ":o:c:s:p:w:k:S:R:" opt; do
    case $opt in
        o) dir=${OPTARG%/} ;;
        c) scenario=$OPTARG ;;
        s) seed=$OPTARG ;;
        p) proto=$OPTARG ;;
        w) w=$OPTARG ;;
        k) k=$OPTARG ;;
        S) sender_args=$OPTARG ;;
        R) receiver_args=$OPTARG ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))
if [ $# -ne 0 ] || [ -z "$dir" ] || [ -z "$scenario" ] || [ -z "$seed" ] || [ -z "$proto" ]; then
    usage
fi
case $proto in
    sw | gbn | sr) ;;
    *) usage ;;
esac
# the run dir is deleted with rm -rf, so only plain paths under runs/ are accepted
if ! [[ $dir =~ ^runs/[A-Za-z0-9._/-]+$ ]] || [[ $dir == *..* ]]; then
    fail "the run dir must be under runs/ and contain only letters, digits and . _ - /: $dir"
fi
# the seed is an unsigned 32-bit integer (section 7.3); 10# reads it as decimal even with
# leading zeros
if ! [[ $seed =~ ^[0-9]{1,10}$ ]] || ((10#$seed > 4294967295)); then
    fail "the seed must be an integer from 0 to 4294967295: $seed"
fi
# the ranges of -w and -k are checked by the programs themselves (section 5.2)
if ! [[ $w =~ ^[0-9]+$ ]] || ! [[ $k =~ ^[0-9]+$ ]]; then
    usage
fi
read -r -a sender_extra <<< "$sender_args"
read -r -a receiver_extra <<< "$receiver_args"

for f in "$SENDER" "$RECEIVER" "$EMULATOR"; do
    [ -x "$f" ] || fail "$f is missing: run make from the repository root"
done
[ -f "$INPUT" ] || fail "$INPUT is missing: run from the repository root"
[ -f "$scenario" ] || fail "no scenario file $scenario"
command -v ss > /dev/null || fail "ss (iproute2) is needed to see when a port is open"

# the keys run_one.sh sets must be in the scenario exactly once, as section 7.2 requires
for key in seed log_path listen_port receiver_port; do
    count=$(grep -c "^[[:space:]]*$key[[:space:]]*=" "$scenario")
    [ "$count" -eq 1 ] || fail "$scenario sets $key $count times instead of once"
done

# bound <port>: whether a UDP socket is bound to <port>
bound() {
    [ -n "$(ss -Hlun "sport = :$1")" ]
}

for port in "$EMULATOR_PORT" "$RECEIVER_PORT"; do
    bound "$port" && fail "UDP port $port is already in use (a run still going?)"
done

rm -rf -- "$dir"
mkdir -p -- "$dir" || fail "cannot create $dir"

sed -e "s|^[[:space:]]*seed[[:space:]]*=.*|seed=$seed|" \
    -e "s|^[[:space:]]*log_path[[:space:]]*=.*|log_path=$dir/emulator.log|" \
    -e "s|^[[:space:]]*listen_port[[:space:]]*=.*|listen_port=$EMULATOR_PORT|" \
    -e "s|^[[:space:]]*receiver_port[[:space:]]*=.*|receiver_port=$RECEIVER_PORT|" \
    "$scenario" > "$dir/emulator.conf"

{
    echo "protocol=$proto"
    echo "w=$([ "$proto" = sw ] && echo 1 || echo "$w")"
    echo "k=$k"
    echo "seed=$seed"
    echo "scenario=$scenario"
    echo "sender_args=$sender_args"
    echo "receiver_args=$receiver_args"
} > "$dir/params.txt"

receiver_pid= emulator_pid= sender_pid=

# stop <pid> <group>: SIGTERM, and SIGKILL if it is still running 5 s later. the sender and the
# receiver run under timeout(1), which forwards SIGTERM to the program and puts it in a process
# group of its own; group=yes kills that whole group. the emulator shares this script's group,
# so it is killed alone.
stop() {
    local pid=$1 group=$2 i
    kill -TERM "$pid" 2> /dev/null || return 0
    for ((i = 0; i < 50; i++)); do
        kill -0 "$pid" 2> /dev/null || return 0
        sleep 0.1
    done
    echo "run_one: process $pid still running 5 s after SIGTERM, killing it" >&2
    if [ "$group" = yes ]; then
        kill -KILL -- "-$pid" 2> /dev/null
    else
        kill -KILL "$pid" 2> /dev/null
    fi
    return 0
}

# however the script ends (an error, Ctrl-C, SIGTERM from above), no program is left running:
# one that kept port 9001 or 9002 would make every later run fail
cleanup() {
    if [ -n "$sender_pid" ]; then stop "$sender_pid" yes; fi
    if [ -n "$receiver_pid" ]; then stop "$receiver_pid" yes; fi
    if [ -n "$emulator_pid" ]; then stop "$emulator_pid" no; fi
    wait 2> /dev/null
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# wait_bound <pid> <port> <name>: waits until <port> is bound, at most 5 s. fails when the
# program exits first or the time runs out.
wait_bound() {
    local pid=$1 port=$2 name=$3 i
    for ((i = 0; i < 100; i++)); do
        bound "$port" && return 0
        if ! kill -0 "$pid" 2> /dev/null; then
            echo "run_one: the $name exited before opening port $port" >&2
            return 1
        fi
        sleep 0.05
    done
    echo "run_one: the $name did not open port $port within 5 s" >&2
    return 1
}

sender_status=not_started receiver_status=not_started emulator_status=not_started

# every program runs in the background and is collected with wait, so that a signal to this
# script is handled at once instead of after the program has finished
timeout "$LIMIT" "$RECEIVER" -p "$proto" -w "$w" -k "$k" -P "$RECEIVER_PORT" \
    -f "$dir/received.bin" -L "$dir/receiver.log" "${receiver_extra[@]}" &
receiver_pid=$!
if wait_bound "$receiver_pid" "$RECEIVER_PORT" receiver; then
    "$EMULATOR" "$dir/emulator.conf" &
    emulator_pid=$!
    if wait_bound "$emulator_pid" "$EMULATOR_PORT" emulator; then
        timeout "$LIMIT" "$SENDER" -p "$proto" -w "$w" -k "$k" -P "$EMULATOR_PORT" \
            -f "$INPUT" -L "$dir/sender.log" "${sender_extra[@]}" &
        sender_pid=$!
        wait "$sender_pid"
        sender_status=$?
        sender_pid=
    fi
fi

# after a sender that finished (0) or gave up (1), the receiver ends by itself after -q ms of
# silence (section 4.2). otherwise it may never get a datagram and would wait for ever.
case $sender_status in
    0 | 1) ;;
    *) stop "$receiver_pid" yes ;;
esac
wait "$receiver_pid"
receiver_status=$?
receiver_pid=

if [ -n "$emulator_pid" ]; then
    stop "$emulator_pid" no
    wait "$emulator_pid"
    emulator_status=$?
    emulator_pid=
fi

timed_out=no
if [ "$sender_status" = 124 ] || [ "$receiver_status" = 124 ]; then
    timed_out=yes
fi

input_sha256=$(sha256sum < "$INPUT" | cut -d' ' -f1)
output_sha256=
if [ -f "$dir/received.bin" ]; then
    output_sha256=$(sha256sum < "$dir/received.bin" | cut -d' ' -f1)
fi
hash_match=no
if [ "$input_sha256" = "$output_sha256" ]; then
    hash_match=yes
    rm -f -- "$dir/received.bin"
fi

{
    echo "input_sha256=$input_sha256"
    echo "output_sha256=$output_sha256"
    echo "hash_match=$hash_match"
    echo "sender_status=$sender_status"
    echo "receiver_status=$receiver_status"
    echo "emulator_status=$emulator_status"
    echo "timeout=$timed_out"
} > "$dir/result.txt"

echo "run_one: $dir: hash match $hash_match, exit status sender $sender_status," \
    "receiver $receiver_status, emulator $emulator_status"

if [ "$hash_match" = yes ] && [ "$sender_status" = 0 ] && [ "$receiver_status" = 0 ] &&
    [ "$emulator_status" = 0 ]; then
    exit 0
fi
exit 1
