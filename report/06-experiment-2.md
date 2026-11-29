# 6. Experiment 2: packet loss

This experiment loses DATA packets with probability $p$ = 0, 5 and 10 % and measures how the
completion time, goodput, retransmission overhead and link utilization of the three protocols
change. Section 6.2 derives each of them from the rules of the protocols and the baseline
parameters, and section 6.5 compares the derivation with the measurements.

## 6.1 Parameters and methodology

Only the DATA loss probability changes. Every other parameter keeps its baseline value: the
256 KiB test file, a maximum payload of 1024 bytes, 1 Mbit/s and a queue of 128 packets per
direction, 20 ms propagation delay, $k = 7$, and $W = 16$ for Go-Back-N and Selective Repeat. ACKs
are not lost.

| $p$  | Scenario file                 | Seeds                                                       | Runs per protocol |
|------|------------------------------|------------------------------------------------------------|----------|
| 0    | `scenarios/baseline.conf`     | 337                                                         | 1                 |
| 5 %  | `scenarios/exp2-loss5.conf`   | 3141592653, 2718281828, 1414213562, 1732050807, 2236067977 | 5                 |
| 10 % | `scenarios/exp2-loss10.conf`  | the same five                                               | 5                 |

At $p = 0$ nothing in a run is random, so five seeds would give five identical runs; it runs once.
This gives 33 runs, which `scripts/run_all.sh exp2` writes to `runs/exp2/`.

The metrics are those of section 4, computed from the logs by the analysis scripts; for each
protocol and $p$ we give the mean and the standard deviation over the five seeds. The number of
losses in a run is itself random: the 256 packets of the file lose 13.5 transmissions on average at
$p$ = 5 %, but one seed may lose 10 and another 18. Each run is therefore compared with the
derivation twice: with the expected value for its $p$, and with the value the same formulas give
for the number of timeouts and transmissions the run actually had. The second comparison tests the
model without the sampling noise.

## 6.2 Derivation

### Quantities and assumptions

| Symbol | Meaning | Value |
|-------------------------------------|----------------------------------------------------------------------|-----------|
| $N$ | packets in the file, 262144 / 1024 | 256 |
| $T$ | link time of a DATA packet: 1036 bytes (12-byte header and 1024-byte payload) at 1 Mbit/s | 8.288 ms |
| $T_a$ | link time of an ACK, 12 bytes | 0.096 ms |
| $\tau$ | propagation delay, each way | 20 ms |
| $\mathit{RTT}_ 0 = T + 2\tau + T_a$ | RTT of a packet that finds the queue empty | 48.384 ms |
| $W$ | window of Go-Back-N and Selective Repeat | 16 |

The derivation assumes that:

1. every DATA transmission, a first one or a retransmission, is lost independently with
   probability $p$; a packet therefore needs $1/(1-p)$ transmissions on average, $p/(1-p)$ of them
   lost;
2. the emulator decides the loss when the packet arrives, before its queue (section 3), so a lost
   packet takes no link time;
3. the link time covers our header and the payload but not the UDP and IP headers, and the three
   programs take no time to process a packet.

### The RTO at the baseline

Stop-and-Wait has one packet in flight, so every RTT sample is $\mathit{RTT}_ 0$. The first sample
sets $\mathit{RTTVAR} = \mathit{RTT}_ 0 / 2$, and $4 \cdot \mathit{RTTVAR}$ = 96.8 ms is already
below $\mathit{RTO}_ {\min}$ = 200 ms; every later sample equals $\mathit{SRTT}$, so
$\mathit{RTTVAR}$ only shrinks. By section 2.5 the RTO is

$$
R_{\mathrm{SW}} = \mathit{RTT}_ 0 + \mathit{RTO}_ {\min} = 248.4\ \text{ms} .
$$

A window of 16 packets holds $W T$ = 132.6 ms of link time, more than $\mathit{RTT}_ 0$, so the
link is the bottleneck: the sender always has $W$ packets outstanding, and the link sends one every
$T$. By Little's law each packet's RTT is then $W T$; the 84 ms above $\mathit{RTT}_ 0$ are spent
in the emulator's queue. All samples are again equal, and

$$
R_W = W T + \mathit{RTO}_ {\min} = 332.6\ \text{ms} .
$$

### Backoff

Every timeout doubles the RTO, up to $\mathit{RTO}_ {\max}$ = 2 s, and only the next RTT sample
undoes it; under Karn's rule only a packet sent once gives a sample. Let $c$ be the probability
that, after a timeout, the next timeout comes before the next sample. Timeouts then come in chains,
and the $j$-th timeout of a chain waits $\min(2^{j-1} R, \mathit{RTO}_ {\max})$. A fraction
$(1-c)\,c^{j-1}$ of all timeouts is the $j$-th of its chain, so the mean RTO at a timeout is

$$
\bar R = \sum_{j \ge 1} (1-c)\, c^{j-1} \min\bigl(2^{j-1} R,\ \mathit{RTO}_ {\max}\bigr) .
$$

$c$ depends on the protocol, and it is the main reason why the three protocols pay so differently
for the same losses.

### Stop-and-Wait

Each packet takes one $\mathit{RTT}_ 0$ to be acknowledged, plus one RTO for each of its lost
transmissions. After a timeout the RTO stays doubled until a packet gets through on its first
transmission. The chain therefore goes on if the retransmission is lost, or if it arrives and the
next packet's first transmission is lost: $c_{\mathrm{SW}} = p + (1-p)\,p = 1 - (1-p)^2$, which
gives $\bar R_{\mathrm{SW}}$ = 278.2 ms at $p$ = 5 % and 320.3 ms at 10 %. The completion time is

$$
C_{\mathrm{SW}} = N \Bigl( \mathit{RTT}_ 0 + \frac{p}{1-p}\, \bar R_{\mathrm{SW}} \Bigr) .
$$

Every lost transmission is retransmitted once: per packet, $p/(1-p)$ retransmissions out of
$1/(1-p)$ transmissions, so the retransmission overhead is exactly $p$.

### Selective Repeat

Without loss the link never idles. The last packet leaves the link after $N T$ and its ACK arrives
$2\tau + T_a$ later, so $C_0 = N T + 2\tau + T_a$ = 2161.8 ms.

A lost packet $i$, sent at time $s$, holds the window. The ACKs of the packets before it keep
arriving, so the sender still sends $i+1, \ldots, i+W-1$, the last one at $s + (W-1)T$, and then
waits. Each of these packets is acknowledged $W T$ after it was sent, and the last $2\tau + T_a$ of
that is propagation and the ACK, so the link finishes them at $s + (2W-1)T - 2\tau - T_a$. It is
then idle until packet $i$'s timer expires at $s + R_W$. The retransmission takes $T$, and the
window moves only when its ACK arrives, $\mathit{RTT}_ 0$ after it was sent, so the link is idle for
another $2\tau + T_a$. Each loss therefore adds

$$
\Delta_{\mathrm{SR}} = R_W - (2W-1)\,T + 2\,(2\tau + T_a) = 155.9\ \text{ms}
$$

to the completion time, while the link time stays $N T$: the lost transmission took none, and the
retransmission takes its place. The backoff hardly matters here, because the packets after $i$ were
sent once and their individual ACKs keep giving samples; we take $c_{\mathrm{SR}} = 0$. Hence

$$
C_{\mathrm{SR}} = N T + 2\tau + T_a + N \frac{p}{1-p}\, \Delta_{\mathrm{SR}} ,
$$

and since only the lost packets are resent, the retransmission overhead is $p$, as in
Stop-and-Wait.

This treats every loss on its own. With $W p$ = 0.8 and 1.6 losses per window at 5 and 10 %, two
losses often fall into the same window. They then share one idle period, which makes the transfer
faster than the model; but the first timeout also doubles the RTO that the second packet's timer
uses (section 2.5), which makes it slower.

### Go-Back-N

A lost packet makes the receiver discard the $W - 1$ packets sent after it, and the timeout resends
all $W$. Let $n$ be the expected number of transmissions spent on the oldest unacknowledged packet,
counting the packets resent with it. Its transmission either arrives, with probability $1 - p$, or
is lost and wastes $W$ transmissions before the same situation repeats, so $n = (1-p) + p\,(W + n)$:

$$
n_{\mathrm{GBN}} = \frac{1 - p + W p}{1 - p} ,
\qquad
\text{overhead} = \frac{n_{\mathrm{GBN}} - 1}{n_{\mathrm{GBN}}} = \frac{W p}{1 - p + W p} ,
$$

45.7 % at $p$ = 5 % and 64.0 % at 10 %. Each lost transmission of the oldest packet causes one
timeout, $N p / (1-p)$ in all, as in the other two protocols.

The timer of packet $i$ only starts when $i$ becomes the oldest unacknowledged packet, that is when
the ACK of packet $i - 1$ arrives at $s + (W-1)T$, so it expires $(W-1)T$ later than in Selective
Repeat. The link finishes the packets after $i$ at the same moment as above, and is idle for
$\bar R_{\mathrm{GBN}} - W T + 2\tau + T_a$ per timeout. The $W$ resent packets then keep the link
busy for $W T > \mathit{RTT}_ 0$, long enough for their ACKs to bring new packets, so there is no
second idle period. The link carries every transmission that is not lost, $N(1 - p + W p)$ of them,
so

$$
C_{\mathrm{GBN}} = N (1 - p + W p)\, T + N \frac{p}{1-p} \bigl( \bar R_{\mathrm{GBN}} - W T + 2\tau + T_a \bigr) + 2\tau + T_a .
$$

The backoff decides the result. After a timeout every outstanding packet has been resent, so the
next sample can only come from a packet sent for the first time after it, and that packet is
acknowledged only if all $W$ resent packets arrive. If any of them is lost, the next timeout waits
the doubled RTO:

$$
c_{\mathrm{GBN}} = 1 - (1-p)^W ,
$$

56.0 % at $p$ = 5 % and 81.5 % at 10 %. Long chains are then common: $\bar R_{\mathrm{GBN}}$ is
844.9 ms at 5 % and 1407.2 ms at 10 %, against an undoubled $R_W$ of 332.6 ms.

### Goodput and link utilization

The goodput is $G = 8 S / C$ with $S$ = 262144 bytes. The link utilization counts only new data:
the first transmissions that are not lost, $N (1-p)$ of them, each on the link for $T$, so
$U = N (1-p)\, T / C$. In Go-Back-N this includes the new packets that the receiver discards after a
loss, since they cross the link for the first time.

## 6.3 Expected outcome

| Protocol | $p$  | Completion time | Goodput      | Retransmission overhead | Link utilization | Timeouts |
|----------|------|------------|--------------|----------------|-------------|----------|
| SW       | 0    | 12.39 s         | 169.3 kbit/s | 0                       | 17.1 %           | 0        |
| SW       | 5 %  | 16.14 s         | 130.0 kbit/s | 5.0 %                   | 12.5 %           | 13.5     |
| SW       | 10 % | 21.50 s         | 97.5 kbit/s  | 10.0 %                  | 8.9 %            | 28.4     |
| GBN      | 0    | 2.16 s          | 970.1 kbit/s | 0                       | 98.1 %           | 0        |
| GBN      | 5 %  | 13.89 s         | 151.0 kbit/s | 45.7 %                  | 14.5 %           | 13.5     |
| GBN      | 10 % | 42.74 s         | 49.1 kbit/s  | 64.0 %                  | 4.5 %            | 28.4     |
| SR       | 0    | 2.16 s          | 970.1 kbit/s | 0                       | 98.1 %           | 0        |
| SR       | 5 %  | 4.26 s          | 492.1 kbit/s | 5.0 %                   | 47.3 %           | 13.5     |
| SR       | 10 % | 6.60 s          | 318.0 kbit/s | 10.0 %                  | 29.0 %           | 28.4     |

All three protocols see the same number of timeouts on average; what differs is what each timeout
costs.

- **Selective Repeat** stays the fastest. A loss costs one stall of about 156 ms, and only the lost
  packet is resent, so its overhead equals $p$.
- **Stop-and-Wait** pays one RTO of about 250 to 320 ms per loss on top of its 256 RTTs, which makes
  it 30 % slower at 5 % and 74 % slower at 10 %. Its overhead also equals $p$.
- **Go-Back-N** pays the most. It resends about $W$ packets per loss, so its overhead is 9 times $p$
  at 5 % and 6 times $p$ at 10 %, and every resent window that loses a packet doubles the RTO again.
  At 10 % it is expected to be slower than Stop-and-Wait: pipelining no longer helps once most of the
  time is spent waiting for timeouts of up to 2 s. For the same reason its completion time should
  vary the most between seeds, since a few long chains of timeouts dominate it.

## 6.4 Results

All 33 runs delivered the file intact, and `scripts/run_all.sh exp2` ended with every run as
expected. The tables below are `runs/exp2/tables.md`, written by `analysis/analyze.py` from the
logs in `runs/exp2/`; the plots are in `runs/exp2/plots/`.

Raw data, one row per run. "Model, own timeouts" is the completion time that the formulas of
section 6.2 give for the number of timeouts the run actually had (and, for Go-Back-N, its own number
of transmissions on the link), instead of the expected number. Every run delivered the file intact.

| Protocol | $p$ | Seed | Time (s) | Model, own timeouts (s) | Overhead (%) | Utilization (%) | Timeouts |
|----------|------|------------|-------|----------|----------|-------------|----------|
| SW | 0 % | 337 | 12.82 | 12.39 | 0.0 | 16.6 | 0 |
| GBN | 0 % | 337 | 2.16 | 2.16 | 0.0 | 98.1 | 0 |
| SR | 0 % | 337 | 2.17 | 2.16 | 0.0 | 98.0 | 0 |
| SW | 5 % | 1414213562 | 17.86 | 16.56 | 5.5 | 11.3 | 15 |
| SW | 5 % | 1732050807 | 17.11 | 16.84 | 5.9 | 11.6 | 16 |
| SW | 5 % | 2236067977 | 19.58 | 17.95 | 7.2 | 10.0 | 20 |
| SW | 5 % | 2718281828 | 16.08 | 15.45 | 4.1 | 12.7 | 11 |
| SW | 5 % | 3141592653 | 16.10 | 14.61 | 3.0 | 12.8 | 8 |
| GBN | 5 % | 1414213562 | 10.31 | 12.52 | 41.6 | 19.4 | 12 |
| GBN | 5 % | 1732050807 | 12.71 | 13.45 | 44.8 | 15.6 | 13 |
| GBN | 5 % | 2236067977 | 13.33 | 13.24 | 42.1 | 14.9 | 13 |
| GBN | 5 % | 2718281828 | 10.49 | 13.48 | 44.1 | 19.6 | 13 |
| GBN | 5 % | 3141592653 | 4.73 | 7.38 | 27.3 | 43.2 | 6 |
| SR | 5 % | 1414213562 | 3.89 | 4.50 | 5.5 | 51.4 | 15 |
| SR | 5 % | 1732050807 | 4.12 | 4.66 | 5.9 | 48.5 | 16 |
| SR | 5 % | 2236067977 | 5.33 | 5.28 | 7.2 | 36.9 | 20 |
| SR | 5 % | 2718281828 | 3.84 | 3.88 | 4.1 | 52.8 | 11 |
| SR | 5 % | 3141592653 | 2.88 | 3.41 | 3.0 | 71.4 | 8 |
| SW | 10 % | 1414213562 | 21.08 | 20.39 | 8.9 | 9.3 | 25 |
| SW | 10 % | 1732050807 | 21.61 | 22.64 | 11.1 | 8.7 | 32 |
| SW | 10 % | 2236067977 | 25.12 | 23.92 | 12.3 | 7.5 | 36 |
| SW | 10 % | 2718281828 | 23.35 | 22.64 | 11.1 | 8.0 | 32 |
| SW | 10 % | 3141592653 | 24.13 | 21.68 | 10.2 | 8.0 | 29 |
| GBN | 10 % | 1414213562 | 25.88 | 29.20 | 53.9 | 7.3 | 19 |
| GBN | 10 % | 1732050807 | 31.80 | 34.94 | 59.0 | 6.0 | 23 |
| GBN | 10 % | 2236067977 | 35.04 | 38.90 | 59.7 | 5.4 | 26 |
| GBN | 10 % | 2718281828 | 24.55 | 33.48 | 57.0 | 7.8 | 22 |
| GBN | 10 % | 3141592653 | 43.55 | 40.69 | 62.5 | 4.4 | 27 |
| SR | 10 % | 1414213562 | 5.12 | 6.06 | 8.9 | 37.5 | 25 |
| SR | 10 % | 1732050807 | 8.03 | 7.15 | 11.1 | 23.4 | 32 |
| SR | 10 % | 2236067977 | 9.47 | 7.77 | 12.3 | 19.7 | 36 |
| SR | 10 % | 2718281828 | 6.39 | 7.15 | 11.1 | 29.6 | 32 |
| SR | 10 % | 3141592653 | 6.15 | 6.68 | 10.2 | 31.1 | 29 |

Mean and standard deviation over the five seeds, next to the expected values of section 6.3:

| Protocol | $p$ | Time (s) | Expected (s) | Model, own timeouts (s) | Overhead (%) | Expected (%) | Timeouts | Expected |
|----------|------|--------------|----------|----------|------------|----------|------------|----------|
| SW | 0 % | 12.82 | 12.39 | 12.39 | 0.0 | 0.0 | 0.0 | 0.0 |
| SW | 5 % | 17.35 ± 1.46 | 16.14 | 16.28 | 5.2 ± 1.6 | 5.0 | 14.0 ± 4.6 | 13.5 |
| SW | 10 % | 23.06 ± 1.70 | 21.50 | 22.25 | 10.7 ± 1.3 | 10.0 | 30.8 ± 4.1 | 28.4 |
| GBN | 0 % | 2.16 | 2.16 | 2.16 | 0.0 | 0.0 | 0.0 | 0.0 |
| GBN | 5 % | 10.31 ± 3.39 | 13.89 | 12.01 | 40.0 ± 7.2 | 45.7 | 11.4 ± 3.0 | 13.5 |
| GBN | 10 % | 32.17 ± 7.67 | 42.74 | 35.44 | 58.4 ± 3.2 | 64.0 | 23.4 ± 3.2 | 28.4 |
| SR | 0 % | 2.17 | 2.16 | 2.16 | 0.0 | 0.0 | 0.0 | 0.0 |
| SR | 5 % | 4.01 ± 0.88 | 4.26 | 4.34 | 5.2 ± 1.6 | 5.0 | 14.0 ± 4.6 | 13.5 |
| SR | 10 % | 7.03 ± 1.72 | 6.60 | 6.96 | 10.7 ± 1.3 | 10.0 | 30.8 ± 4.1 | 28.4 |

| Protocol | $p$ | Goodput (kbit/s) | Expected (kbit/s) | Utilization (%) | Expected (%) |
|----------|------|---------------|----------|-------------|----------|
| SW | 0 % | 163.6 | 169.3 | 16.6 | 17.1 |
| SW | 5 % | 121.6 ± 9.8 | 130.0 | 11.7 ± 1.1 | 12.5 |
| SW | 10 % | 91.3 ± 6.8 | 97.5 | 8.3 ± 0.7 | 8.9 |
| GBN | 0 % | 969.3 | 970.1 | 98.1 | 98.1 |
| GBN | 5 % | 233.7 ± 118.7 | 151.0 | 22.5 ± 11.8 | 14.5 |
| GBN | 10 % | 68.1 ± 15.3 | 49.1 | 6.2 ± 1.4 | 4.5 |
| SR | 0 % | 968.2 | 970.1 | 98.0 | 98.1 |
| SR | 5 % | 543.3 ± 120.3 | 492.1 | 52.2 ± 12.4 | 47.3 |
| SR | 10 % | 312.2 ± 73.1 | 318.0 | 28.3 ± 6.9 | 29.0 |

![Completion time against the DATA loss probability: mean and standard deviation over the seeds
(solid), and the model of section 6.2 (dashed).](../runs/exp2/plots/exp2-completion.png)

![Goodput against the DATA loss probability.](../runs/exp2/plots/exp2-goodput.png)

![Retransmission overhead against the DATA loss probability. Stop-and-Wait and Selective Repeat
coincide.](../runs/exp2/plots/exp2-overhead.png)

The RTO in force when a timer expired, from the `rto_update` and `timeout` events of the sender
logs, next to the mean RTO at a timeout that the backoff model of section 6.2 gives
($\bar R$):

| Protocol | $p$ | Timeouts (all seeds) | Mean RTO at a timeout | $\bar R$ (model) | Timeouts at the 2 s maximum | Time spent in timeouts, per run |
|----------|------|----------|---------|---------|----------|-----------|
| SW       | 5 %  | 70  | 321 ms  | 278 ms  | 0 %  | 4.5 s  |
| SW       | 10 % | 154 | 331 ms  | 320 ms  | 1 %  | 10.2 s |
| GBN      | 5 %  | 57  | 673 ms  | 845 ms  | 7 %  | 7.7 s  |
| GBN      | 10 % | 117 | 1242 ms | 1407 ms | 44 % | 29.1 s |
| SR       | 5 %  | 70  | 352 ms  | 333 ms  | 1 %  | 4.9 s  |
| SR       | 10 % | 154 | 375 ms  | 333 ms  | 1 %  | 11.6 s |

For Selective Repeat the timers of several packets run at the same time, so the time in timeouts
adds up to more than the completion time.

## 6.5 Interpretation

**Integrity.** Every file arrived intact at both loss rates. Stop-and-Wait and Selective Repeat lost
exactly the same transmissions with the same seed: the emulator draws its decisions per datagram,
and both protocols send the same sequence of datagrams, each lost packet once more. Their timeouts
and overheads are therefore equal seed by seed, and the difference in their completion times is
entirely the cost of a timeout in each protocol.

**The ranking holds.** Selective Repeat is the fastest at both loss rates, and Go-Back-N, faster
than Stop-and-Wait at 5 %, is slower than it at 10 %: 32.2 s against 23.1 s, as section 6.3
predicted (42.7 s against 21.5 s).

**Stop-and-Wait** takes 7 % longer than the expected value at both loss rates, and 4 to 7 % longer
than the model with each run's own timeouts. About 0.44 s of this is the emulator's delay of about
1.7 ms per round trip (section 10.3), which adds to every one of the 256 RTTs. The overhead equals
$p$ to within the sampling noise (5.2 % and 10.7 %); these seeds lost slightly more than the
average (14.0 and 30.8 timeouts against 13.5 and 28.4). The mean RTO at a timeout, 321 and 331 ms,
is close to the model's 278 and 320 ms.

**Selective Repeat** is within 6 % of the expected value (4.01 s against 4.26 s at 5 %, 7.03 s
against 6.60 s at 10 %) and within 8 % of the model with its own timeouts. Its overhead equals $p$,
because only lost packets are resent. Its RTO stays near the undoubled 333 ms, as the model assumes
($c_ {\mathrm{SR}} \approx 0$): the packets after a lost one keep giving RTT samples, which undo the
backoff at once.

**Go-Back-N** behaves as the model describes, but less extremely:

- The backoff chains are there. At 10 % the mean RTO at a timeout is 1.24 s (model 1.41 s), 44 % of
  the timeouts wait the full 2 s, and 29.1 s of the 32.2 s are spent waiting for timers to expire:
  pipelining no longer helps.
- It had fewer timeouts than expected, 11.4 and 23.4 against 13.5 and 28.4. The model counts one
  timeout for every lost transmission of the oldest packet, but when two packets of one window are
  lost, the single timeout of the first resends the second too, so their losses share one timeout.
  With fewer timeouts the completion time (10.3 s and 32.2 s) and the overhead (40.0 % and 58.4 %)
  stay below the expected values (13.9 s and 42.7 s, 45.7 % and 64.0 %); the model with each run's
  own counts is closer (12.0 s and 35.4 s).
- The completion time varies the most between seeds, from 4.7 s to 13.3 s at 5 % and from 24.6 s to
  43.6 s at 10 %, because a few long chains of timeouts dominate it. The seed with the fastest run at
  5 % (3141592653) had only 6 timeouts.

**Link utilization** follows from the completion times: the link carries the same 256 new packets
in every run, so the utilization falls as the transfer grows longer, to 8 % for Stop-and-Wait, 28 %
for Selective Repeat and 6 % for Go-Back-N at 10 % loss.

In short: all three protocols pay one timeout per loss (fewer for Go-Back-N), and what differs is
the cost of a timeout. Selective Repeat pays a short stall, Stop-and-Wait one RTO, and Go-Back-N a
whole window of retransmissions and, above all, an RTO that its retransmissions keep doubled.
