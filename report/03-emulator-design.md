# 3. Emulator design

The emulator is a separate process between the sender and the receiver (`src/emulator.c`). It
relays every datagram in both directions and models a full-duplex link: each direction, DATA and
ACK, has its own link rate, queue, propagation delay, jitter, impairment probabilities and random
number generator. Its whole configuration is one scenario file, read at start-up, so every parameter
can be changed without recompiling.

## 3.1 Process and addressing

The emulator opens one UDP socket on `127.0.0.1:listen_port` (9001) and runs one `poll()` loop in a
single thread. The sender sends every DATA packet to this port, and the receiver answers to the
address the DATA came from, which is the emulator (section 1 of `docs/interfaces.md`). A datagram that comes from the
receiver's port is an ACK; the first datagram from any other address fixes the sender's address,
and every later DATA packet must come from it. ACKs go back to that address, DATA packets to
`127.0.0.1:receiver_port` (9002).

The emulator uses the packet's header only to log it: it reads the type, flags, length and number
of each datagram for its log, but forwards the bytes unchanged unless it corrupts them.

## 3.2 The path of a packet

Each direction keeps three places for its packets: a FIFO queue of packets waiting for the link, the
one packet on the link, and the packets in propagation, ordered by their arrival time. A datagram
goes through these steps, which `docs/interfaces.md` section 7.4 specifies:

1. **Receive.** The datagram gets an id, the direction's counter is incremented, and the emulator
   draws its random decisions for it (section 3.4).
2. **Loss.** A lost packet is dropped here, before the queue, and takes no link time. A packet
   lost on its way into a router behaves the same, and the loss model of Experiment 2 relies on it.
3. **Queue.** If the queue already holds `queue` packets (128 at the baseline), the packet is
   dropped with the reason `queue_full`. The packet on the link is not counted.
4. **Link.** Packets leave one at a time; a packet of $L$ bytes occupies the link for
   $8L/R$ at the rate $R$, rounded up to a microsecond. $L$ is the size of the UDP payload, our
   12-byte header included: 1036 bytes for a full DATA packet (8.288 ms at 1 Mbit/s) and 12 bytes for
   an ACK (0.096 ms). Each transmission starts exactly when the previous one is scheduled to end, so
   no delay accumulates however late the loop wakes up.
5. **Corruption.** One bit, chosen at random among all the bits of the datagram, header or payload,
   is flipped. The receiver's CRC-32 then fails.
6. **Delay and jitter.** The packet arrives at
   $$
   \text{arrival} = \max(t_{\text{end}} + d + J,\ \text{arrival of the previous packet}),
   $$
   where $t_{\text{end}}$ is the end of its transmission, $d$ the propagation delay and $J$ uniform
   in $[-j, +j]$. The maximum keeps the order: jitter changes the delay of a packet, never which
   packet arrives first. Reordering is a separate impairment with its own probability, so the
   effect of jitter (Experiment 3) and of reordering (Experiment 4) can be measured apart. A
   scripted `delay` action is added after this step and may let later packets overtake.
7. **Reordering.** A packet chosen for reordering is held until the next packet of the same
   direction is forwarded, and is forwarded right after it. At most one packet per direction is
   held.
8. **Forward.** The packet is sent to its destination. A duplicated packet is sent a second time
   right after the original; the copy takes neither queue space nor link time.

## 3.3 Event loop and timing

The loop moves every transmission that has ended into propagation, forwards every packet whose
arrival time has passed, and then waits in `poll()` until the next scheduled event (the end of a
transmission or an arrival) or until a datagram arrives. Every time is in microseconds on
`CLOCK_MONOTONIC`, the clock of the sender and the receiver too.

`poll()` takes its timeout in milliseconds and the emulator rounds it up, so it forwards a packet a
little after its scheduled arrival, never before. Section 10.3 measures this delay, about 1.0 ms for
a DATA packet and 0.6 ms for an ACK, and its effect on the experiments.

The emulator keeps the operating system's default receive buffer. Section 10.3 asks that the buffer
hold a whole window, since a datagram lost there would be lost outside the emulator's model. It did:
in all 164 runs of Experiments 1 to 5, the number of DATA datagrams in the emulator's log equals the
number of transmissions in the sender's log, and the number of ACKs equals the number the receiver
sent. No packet was dropped for a full queue either.

## 3.4 Randomness and reproducibility

The random decisions come from xorshift32, a 32-bit pseudo-random number generator
(`src/common/prng.c`). The seed of the scenario first goes through the finalizer of MurmurHash3,
because the raw xorshift32 state gives small, correlated first values for small seeds such as 1 or
337. Each direction has its own generator: DATA uses the seed, ACK the seed XOR `0x80000000`, so
the two directions draw independent sequences.

For every datagram the emulator draws the same six values whatever happens to the packet: loss,
corruption, duplication, reordering, the jitter offset and the bit to corrupt. The $n$-th datagram
of a direction therefore always gets the same decisions for a given seed, and the same scenario and
seed reproduce the same run. Experiment 2 shows it: with the same seed, Stop-and-Wait and Selective
Repeat lost exactly the same transmissions (section 6.5).

## 3.5 Scenario file

The scenario file holds one `key=value` per line; `#` starts a comment. All 20 keys are required,
and an unknown key, a repeated key or a value out of range stops the emulator with the line number
and exit status 2.

| Keys | Meaning | Baseline |
|---------------------------------------|-------------------------------------------------|----------------------------------|
| `listen_port`, `receiver_port` | the emulator's port and the receiver's | 9001, 9002 |
| `log_path`, `seed` | the log file and the seed of the generators | `runs/scratch/emulator.log`, 337 |
| `data_rate_bps`, `ack_rate_bps` | link rate | 1000000 |
| `data_queue`, `ack_queue` | queue capacity in packets | 128 |
| `data_delay_ms`, `ack_delay_ms` | propagation delay | 20 |
| `data_jitter_ms`, `ack_jitter_ms` | jitter $j$, at most the delay | 0 |
| `data_loss`, `ack_loss` | probability of dropping a packet | 0 |
| `data_corruption`, `ack_corruption` | probability of flipping one bit | 0 |
| `data_duplication`, `ack_duplication` | probability of delivering a packet twice | 0 |
| `data_reordering`, `ack_reordering` | probability of holding a packet behind the next | 0 |

A line without `=` is an action on one packet: `drop`, `corrupt`, `duplicate` or `reorder`, then
`data` or `ack` and the index of the datagram in that direction, counted from 1 with
retransmissions included; `delay` takes an extra number of milliseconds. An action forces its
impairment on that packet whatever the random draw says. Experiment 5 uses `drop ack` actions to
make its failures deterministic.

## 3.6 Log and shutdown

The emulator logs every step in the format of section 4.3: `recv`, `enqueue`, `tx_start`, `tx_end`,
`forward`, `drop` with its reason (`loss`, `queue_full`), `corrupt`, `duplicate` and `reorder`.
Each line carries the packet's direction, id and the scheduled transmission start, transmission end
and arrival times, so the link utilization can be computed from the schedule rather than from the
moment the operating system ran the loop. On SIGINT or SIGTERM the loop stops, the packets still in
the emulator are discarded, the log is written and closed, and the emulator exits with status 0;
`run_one.sh` stops it this way after every run.
