# 5. Experiment 1: ideal network

This experiment measures how pipelining and the window size $W$ affect the transfer on a network
without impairments. Stop-and-Wait sends one packet per round trip; Go-Back-N and Selective Repeat
send up to $W$. The derivation below predicts that the completion time falls in proportion to $1/W$
until the window holds one round trip of link time, at $W$ = 6, and stays at the time the link needs
to carry the file from there on. The measurements follow it: 12.85 s for Stop-and-Wait, 2.163 s for
every window from 8 on.

## 5.1 Parameters and methodology

All parameters keep their baseline values (section 4.1): no loss or other impairment, 20 ms of
propagation delay, 1 Mbit/s, $k = 7$. The runs are Stop-and-Wait, and Go-Back-N and Selective Repeat
with $W$ = 1, 2, 4, 8, 16 and 32: 13 runs. Nothing in a run is random, so each runs once, with seed
337; `scripts/run_all.sh exp1` writes them to `runs/exp1/`.

## 5.2 Derivation

| Symbol | Meaning | Value |
|-------------------------------------|----------------------------------------------------|-----------|
| $N$ | packets in the file, 262144 / 1024 | 256 |
| $T$ | link time of a DATA packet: 1036 bytes at 1 Mbit/s | 8.288 ms |
| $T_a$ | link time of an ACK: 12 bytes | 0.096 ms |
| $\tau$ | propagation delay, each way | 20 ms |
| $\mathit{RTT}_ 0 = T + 2\tau + T_a$ | RTT of a packet that finds the queue empty | 48.384 ms |

The sender keeps at most $W$ packets outstanding. When packet $m$ starts on the link, its ACK arrives
$\mathit{RTT}_ 0$ later if it did not wait in the queue, and releases packet $m + W$. Two cases follow:

- **The RTT limits the transfer ($W T < \mathit{RTT}_ 0$).** The link sends the whole window in
  $W T$ and is then idle until the first ACK arrives. The packets go out in groups of $W$, one group
  per $\mathit{RTT}_ 0$, and the link is busy for only $W T / \mathit{RTT}_ 0$ of each round.
- **The link limits the transfer ($W T \ge \mathit{RTT}_ 0$).** The first ACK arrives while the link
  is still sending the window, so the link never idles; the packets that cannot be sent yet wait in
  the emulator's queue.

The smallest window that keeps the link busy is

$$
W_ {\min} = \left\lceil \frac{\mathit{RTT}_ 0}{T} \right\rceil = \lceil 5.84 \rceil = 6 .
$$

In both cases the $N / W$ groups start $\max(W T, \mathit{RTT}_ 0)$ apart, the last packet starts
$(W - 1) T$ after its group, and its ACK arrives $\mathit{RTT}_ 0$ after that:

$$
C = \left(\frac{N}{W} - 1\right) \max(W T,\ \mathit{RTT}_ 0) + (W - 1)\,T + \mathit{RTT}_ 0 .
$$

For Stop-and-Wait, $W = 1$, this is $C = N \cdot \mathit{RTT}_ 0$ = 12.386 s; for every
$W \ge W_ {\min}$ it is $N T + 2\tau + T_a$ = 2.162 s, the time the link needs to carry the file plus
the final ACK's way back. The goodput is $8 S / C$ with $S$ = 262144 bytes, and since nothing is
lost, the link utilization is $U = N T / C$. It stays at 98.1 % even with a large window, because
the link idles for the last $2\tau + T_a$, while the last ACK travels back.

A larger window does not make the transfer faster, but it changes the RTT. With $W \ge W_ {\min}$
the sender always has $W$ packets outstanding and the link sends one every $T$, so by Little's law
each packet spends $W T$ between being sent and being acknowledged: 66.3, 132.6 and 265.2 ms for
$W$ = 8, 16 and 32. The difference to $\mathit{RTT}_ 0$ is time spent in the emulator's queue. The
RTO follows it at $\mathit{SRTT} + \mathit{RTO}_ {\min}$ (section 2.5).

Without loss Go-Back-N and Selective Repeat behave identically: every packet arrives in order, the
receiver acknowledges each one at once, and the cumulative ACK of Go-Back-N releases the same packet
at the same time as the individual ACK of Selective Repeat. Stop-and-Wait is the case $W = 1$.

## 5.3 Expected outcome

| $W$ | Limited by | Completion time (s) | Goodput (kbit/s) | Utilization (%) | RTT (ms) |
|-----|---------|------------|----------|-------------|-------|
| 1   | RTT        | 12.386              | 169.3            | 17.1            | 48.4     |
| 2   | RTT        | 6.201               | 338.2            | 34.2            | 48.4     |
| 4   | RTT        | 3.121               | 671.9            | 68.0            | 48.4     |
| 8   | link       | 2.162               | 970.1            | 98.1            | 66.3     |
| 16  | link       | 2.162               | 970.1            | 98.1            | 132.6    |
| 32  | link       | 2.162               | 970.1            | 98.1            | 265.2    |

The same values hold for Go-Back-N and Selective Repeat, and the first row for Stop-and-Wait.

## 5.4 Results

All 13 runs delivered the file intact, without a single retransmission or timeout. The table is
computed from `runs/exp1/metrics.csv`; the plots are in `runs/exp1/plots/`. The mean RTT is the
mean of all RTT samples of the run, and the final RTO its value at the end of the transfer.

| Protocol | $W$ | Time (s) | Expected (s) | Difference | Goodput (kbit/s) | Utilization (%) | Expected (%) | Mean RTT (ms) | Final RTO (ms) |
|----------|-----|--------|----------|------------|----------|-------------|----------|-------|-------|
| SW | 1 | 12.846 | 12.386 | +3.7 % | 163.3 | 16.5 | 17.1 | 50.2 | 250.1 |
| GBN | 1 | 12.837 | 12.386 | +3.6 % | 163.4 | 16.5 | 17.1 | 50.1 | 250.0 |
| GBN | 2 | 6.405 | 6.201 | +3.3 % | 327.4 | 33.1 | 34.2 | 50.0 | 250.3 |
| GBN | 4 | 3.229 | 3.121 | +3.4 % | 649.5 | 65.7 | 68.0 | 50.2 | 250.1 |
| GBN | 8 | 2.164 | 2.162 | +0.1 % | 969.3 | 98.1 | 98.1 | 66.7 | 266.2 |
| GBN | 16 | 2.163 | 2.162 | +0.1 % | 969.4 | 98.1 | 98.1 | 131.3 | 332.5 |
| GBN | 32 | 2.163 | 2.162 | +0.1 % | 969.5 | 98.1 | 98.1 | 254.3 | 465.1 |
| SR | 1 | 12.849 | 12.386 | +3.7 % | 163.2 | 16.5 | 17.1 | 50.2 | 250.3 |
| SR | 2 | 6.410 | 6.201 | +3.4 % | 327.2 | 33.1 | 34.2 | 50.0 | 249.9 |
| SR | 4 | 3.232 | 3.121 | +3.5 % | 648.9 | 65.6 | 68.0 | 50.2 | 250.2 |
| SR | 8 | 2.163 | 2.162 | +0.1 % | 969.4 | 98.1 | 98.1 | 66.7 | 266.4 |
| SR | 16 | 2.163 | 2.162 | 0.0 % | 969.6 | 98.1 | 98.1 | 131.3 | 332.7 |
| SR | 32 | 2.163 | 2.162 | +0.1 % | 969.4 | 98.1 | 98.1 | 254.3 | 465.1 |

![Completion time against the window size, Go-Back-N and Selective Repeat, with Stop-and-Wait at
$W$ = 1 and the model of section 5.2 (dashed).](../runs/exp1/plots/exp1-completion.png)

![Link utilization against the window size.](../runs/exp1/plots/exp1-utilization.png)

## 5.5 Interpretation

**Pipelining.** The completion time halves with every doubling of the window up to $W$ = 4: 12.85,
6.41, 3.23 s. With $W$ = 8, above $W_ {\min}$ = 6, it reaches the 2.163 s the link needs to carry the
file and stays there for 16 and 32. Goodput and utilization rise in the same proportion, from
163 kbit/s and 16.5 % to 969 kbit/s and 98.1 %. Stop-and-Wait and both protocols with $W$ = 1 give
the same time: one packet per round trip.

**Model.** In the link-limited runs the measured time is within 0.1 % of the model, because the
emulator schedules each transmission from the end of the previous one. In the RTT-limited runs it is
3.3 to 3.7 % longer. The mean RTT shows why: 50.0 to 50.2 ms against $\mathit{RTT}_ 0$ = 48.4 ms. The
emulator forwards each packet a little after its scheduled arrival, about 1.7 ms per round trip in
all (section 10.3), and a transfer of 256 round trips adds it 256 times. The utilization is lower by
the same proportion.

**The cost of a large window.** Beyond $W_ {\min}$ a larger window only fills the emulator's queue:
the mean RTT grows from 50 ms to 66.7, 131.3 and 254.3 ms for $W$ = 8, 16 and 32 (for $W$ = 32 the
steady 265 ms is reached only after the first window), close to $W T$ as derived, and the RTO grows
with it to 266, 333 and 465 ms. A lost packet is then detected later; Experiment 2 shows the price.

**Go-Back-N and Selective Repeat** agree to within 3 ms at every window, as expected without loss:
they send the same packets at the same times.
