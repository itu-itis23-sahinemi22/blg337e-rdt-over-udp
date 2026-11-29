# 8. Experiment 4: corruption, reordering, duplication and ACK loss

This experiment checks that the three protocols still deliver the file intact under corruption,
reordering, duplication and ACK loss, and why each impairment costs them differently. All 36 files
arrived intact. Duplication cost nothing anywhere; ACK loss cost Go-Back-N nothing, reordering cost
Selective Repeat nothing, and every other combination cost about one timeout per impaired packet.

## 8.1 Parameters and methodology

Each run applies one impairment at 5 %; every other parameter keeps its baseline value
(section 4.1), with $W$ = 16 for Go-Back-N and Selective Repeat. Corruption, reordering and
duplication apply to both directions, as the assignment asks; ACK loss applies to ACKs only.

| Impairment | Scenario file | Setting |
|-------------|-----------------------------------|-----------------------------------------------|
| Corruption | `scenarios/exp4-corruption.conf` | `data_corruption` = `ack_corruption` = 0.05 |
| Reordering | `scenarios/exp4-reordering.conf` | `data_reordering` = `ack_reordering` = 0.05 |
| Duplication | `scenarios/exp4-duplication.conf` | `data_duplication` = `ack_duplication` = 0.05 |
| ACK loss | `scenarios/exp4-ackloss.conf` | `ack_loss` = 0.05 |

Each of the 12 combinations of impairment and protocol runs with the seeds 3141592653, 2718281828
and 1414213562: 36 runs, which `scripts/run_all.sh exp4` writes to `runs/exp4/`.

## 8.2 How each protocol handles each impairment

**Corruption.** A flipped bit makes the CRC fail, and the receiver or the sender drops the packet
without a reply (section 2.2), so corruption is a loss. For Stop-and-Wait and Selective Repeat a
packet is lost when either the DATA packet or its ACK is corrupted, with probability
$q = 1 - 0.95^2 = 9.75\,\%$: the loss model of section 6.2 with $p = q$ applies, $N q / (1-q)$ =
27.7 timeouts and an overhead of $q$. Go-Back-N loses only through its DATA packets: a corrupted ACK
is covered by the next cumulative one. It behaves like 5 % DATA loss in Experiment 2.

**Reordering.** A packet chosen for reordering is held until the next packet in its direction
passes (section 3.2).

- Stop-and-Wait has only one packet in flight, so the next packet in that direction is the
  retransmission after a timeout. A held DATA packet or ACK therefore costs one timeout, like a
  loss, and the late copy is then discarded as a duplicate: again $q$ = 9.75 %.
- Go-Back-N: the packet after the held one arrives first and is discarded as out of order, and the
  window is resent after a timeout, so a held DATA packet costs as much as a lost one (5 % DATA
  loss). A held ACK costs nothing: the next cumulative ACK covers it.
- Selective Repeat stores the packet that overtakes and delivers both as soon as the held one
  arrives. A held ACK is just a late individual ACK. Nothing is resent.

**Duplication.** The second copy of a DATA packet is a duplicate: it is discarded and acknowledged
again. A repeated ACK acknowledges nothing new and is ignored, and it does not restart a timer
(section 2.4). No protocol should resend anything.

**ACK loss.** For Stop-and-Wait and Selective Repeat a lost ACK means the sender never learns of
that packet: it times out and resends it, and the receiver discards the copy and acknowledges it
again. This is the loss model with $p$ = 5 %. For Go-Back-N the next cumulative ACK acknowledges the
packet too; a timeout needs all ACKs to be lost until the timer expires, which at 5 % practically
never happens.

## 8.3 Expected outcome

| Impairment | SW | GBN | SR |
|-------------|---------------------------|---------------------------|---------------------------|
| Corruption | 21.2 s, overhead 9.8 % | 13.9 s, overhead 45.7 % | 6.5 s, overhead 9.8 % |
| Reordering | 21.2 s, overhead 9.8 % | 13.9 s, overhead 45.7 % | 2.16 s, no retransmission |
| Duplication | 12.4 s, no retransmission | 2.16 s, no retransmission | 2.16 s, no retransmission |
| ACK loss | 16.1 s, overhead 5 % | 2.16 s, no retransmission | 4.3 s, overhead 5 % |

## 8.4 Results

All 36 runs delivered the file intact, and `scripts/run_all.sh exp4` ended with every run as
expected. The tables are computed from `runs/exp4/metrics.csv`; "impaired packets" counts the
emulator's `drop`, `corrupt`, `duplicate` and `reorder` events of the run, in both directions.

Raw data, one row per run:

| Impairment | Protocol | Seed | Time (s) | Overhead (%) | Timeouts | Impaired packets | Intact |
|-------------|----------|------------|--------|----------|----------|----------|--------|
| Corruption | SW | 1414213562 | 23.645 | 10.2 | 29 | 29 | yes |
| Corruption | SW | 2718281828 | 21.380 | 9.9 | 28 | 28 | yes |
| Corruption | SW | 3141592653 | 23.630 | 10.8 | 31 | 31 | yes |
| Corruption | GBN | 1414213562 | 12.927 | 44.1 | 13 | 39 | yes |
| Corruption | GBN | 2718281828 | 16.001 | 41.0 | 12 | 44 | yes |
| Corruption | GBN | 3141592653 | 11.516 | 45.3 | 14 | 48 | yes |
| Corruption | SR | 1414213562 | 7.820 | 10.2 | 29 | 29 | yes |
| Corruption | SR | 2718281828 | 5.032 | 9.9 | 28 | 28 | yes |
| Corruption | SR | 3141592653 | 6.624 | 10.8 | 31 | 31 | yes |
| Reordering | SW | 1414213562 | 21.647 | 10.8 | 31 | 31 | yes |
| Reordering | SW | 2718281828 | 22.157 | 11.4 | 33 | 36 | yes |
| Reordering | SW | 3141592653 | 20.877 | 9.9 | 28 | 30 | yes |
| Reordering | GBN | 1414213562 | 16.502 | 46.7 | 14 | 47 | yes |
| Reordering | GBN | 2718281828 | 11.796 | 43.6 | 14 | 61 | yes |
| Reordering | GBN | 3141592653 | 10.265 | 44.8 | 13 | 47 | yes |
| Reordering | SR | 1414213562 | 2.164 | 0.0 | 0 | 26 | yes |
| Reordering | SR | 2718281828 | 2.164 | 0.0 | 0 | 33 | yes |
| Reordering | SR | 3141592653 | 2.163 | 0.0 | 0 | 28 | yes |
| Duplication | SW | 1414213562 | 12.807 | 0.0 | 0 | 23 | yes |
| Duplication | SW | 2718281828 | 12.829 | 0.0 | 0 | 26 | yes |
| Duplication | SW | 3141592653 | 12.816 | 0.0 | 0 | 35 | yes |
| Duplication | GBN | 1414213562 | 2.164 | 0.0 | 0 | 23 | yes |
| Duplication | GBN | 2718281828 | 2.164 | 0.0 | 0 | 26 | yes |
| Duplication | GBN | 3141592653 | 2.164 | 0.0 | 0 | 35 | yes |
| Duplication | SR | 1414213562 | 2.164 | 0.0 | 0 | 23 | yes |
| Duplication | SR | 2718281828 | 2.164 | 0.0 | 0 | 26 | yes |
| Duplication | SR | 3141592653 | 2.163 | 0.0 | 0 | 35 | yes |
| ACK loss | SW | 1414213562 | 19.870 | 7.6 | 21 | 21 | yes |
| ACK loss | SW | 2718281828 | 17.358 | 5.9 | 16 | 16 | yes |
| ACK loss | SW | 3141592653 | 16.832 | 5.5 | 15 | 15 | yes |
| ACK loss | GBN | 1414213562 | 2.163 | 0.0 | 0 | 17 | yes |
| ACK loss | GBN | 2718281828 | 2.164 | 0.0 | 0 | 16 | yes |
| ACK loss | GBN | 3141592653 | 2.164 | 0.0 | 0 | 15 | yes |
| ACK loss | SR | 1414213562 | 8.896 | 7.6 | 21 | 21 | yes |
| ACK loss | SR | 2718281828 | 3.835 | 5.9 | 16 | 16 | yes |
| ACK loss | SR | 3141592653 | 4.621 | 5.5 | 15 | 15 | yes |

Mean and standard deviation over the three seeds, next to the expected values of section 8.3:

| Impairment | Protocol | Time (s) | Expected (s) | Overhead (%) | Expected (%) | Timeouts | Expected |
|-------------|----------|--------------|----------|------------|----------|------------|----------|
| Corruption | SW | 22.88 ± 1.30 | 21.18 | 10.3 ± 0.5 | 9.8 | 29.3 ± 1.5 | 27.7 |
| Corruption | GBN | 13.48 ± 2.29 | 13.89 | 43.5 ± 2.2 | 45.7 | 13.0 ± 1.0 | 13.5 |
| Corruption | SR | 6.49 ± 1.40 | 6.47 | 10.3 ± 0.5 | 9.8 | 29.3 ± 1.5 | 27.7 |
| Reordering | SW | 21.56 ± 0.64 | 21.18 | 10.7 ± 0.8 | 9.8 | 30.7 ± 2.5 | 27.7 |
| Reordering | GBN | 12.85 ± 3.25 | 13.89 | 45.0 ± 1.5 | 45.7 | 13.7 ± 0.6 | 13.5 |
| Reordering | SR | 2.16 ± 0.00 | 2.16 | 0.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 0.0 |
| Duplication | SW | 12.82 ± 0.01 | 12.39 | 0.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 0.0 |
| Duplication | GBN | 2.16 ± 0.00 | 2.16 | 0.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 0.0 |
| Duplication | SR | 2.16 ± 0.00 | 2.16 | 0.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 0.0 |
| ACK loss | SW | 18.02 ± 1.62 | 16.14 | 6.3 ± 1.1 | 5.0 | 17.3 ± 3.2 | 13.5 |
| ACK loss | GBN | 2.16 ± 0.00 | 2.16 | 0.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 0.0 |
| ACK loss | SR | 5.78 ± 2.72 | 4.26 | 6.3 ± 1.1 | 5.0 | 17.3 ± 3.2 | 13.5 |

![Completion time for each impairment, mean and standard deviation over the seeds.](../runs/exp4/plots/exp4-completion.png)

![Retransmission overhead for each impairment.](../runs/exp4/plots/exp4-overhead.png)

## 8.5 Interpretation

**Integrity.** Every file arrived intact under every impairment: the CRC-32 catches every corrupted
packet, the sequence numbers catch every duplicate and every packet out of order, and the timers
recover everything lost.

**Corruption is a loss.** Stop-and-Wait and Selective Repeat had 29.3 timeouts on average against
27.7 expected, and an overhead of 10.3 % against 9.75 %; both had exactly the same timeouts with the
same seed, since they send the same sequence of datagrams. The completion times, 22.9 s and 6.5 s,
match Experiment 2 at 10 % loss (23.1 s and 7.0 s). Go-Back-N matches its 5 % loss case: 13.0
timeouts against 13.5, an overhead of 43.5 % against 45.7 %, 13.5 s against 13.9 s. In its runs 39 to
48 packets were corrupted but only 12 to 14 timeouts followed: the corrupted ACKs cost nothing.

**Reordering separates the protocols most.** For Stop-and-Wait every held packet cost a timeout:
30.7 timeouts for 30 to 36 reorderings, 21.6 s, nearly as slow as corruption. Go-Back-N paid one
window per held DATA packet: 13.7 timeouts and 45.0 % overhead, again its 5 % loss case, while its
held ACKs cost nothing. Selective Repeat was not slowed at all: 2.164 s, no timeout, no
retransmission, the same as without impairment.

**Duplication is free.** All three protocols took exactly their baseline times (12.82 s and 2.164 s)
and resent nothing, although the emulator duplicated 23 to 35 packets per run.

**ACK loss shows the cumulative ACK.** Go-Back-N lost 15 to 17 ACKs per run and never noticed:
2.164 s, no timeout. Stop-and-Wait and Selective Repeat paid one timeout per lost ACK: 17.3 on
average, more than the expected 13.5 because these three seeds lost 15 to 21 ACKs. Selective Repeat
loses one stall of about 156 ms per lost ACK (section 6.2), Stop-and-Wait one RTO of about 250 ms on
top of its 256 RTTs: 5.8 s against 18.0 s. Selective Repeat varies the most (3.8 to 8.9 s); its slowest
run is the seed with 21 lost ACKs, where the timeout of one packet also doubles the RTO that the
next lost ACK's timer uses (section 2.5).

| Impairment | What it costs SW | What it costs GBN | What it costs SR |
|-------------|-------------------------------------|-----------------------------|-----------------------------------|
| Corruption | a timeout per corrupted DATA or ACK | a window per corrupted DATA | a stall per corrupted DATA or ACK |
| Reordering | a timeout per held DATA or ACK | a window per held DATA | nothing |
| Duplication | nothing | nothing | nothing |
| ACK loss | a timeout per lost ACK | nothing | a stall per lost ACK |
