# 4. Metrics and methodology

Every number in this report is computed from the logs of a run by `analysis/analyze.py`; the
programs only log events. This section describes how a run is made, how the experiments are run and
how each metric is computed from the logs.

## 4.1 Baseline and test file

| Parameter | Baseline value |
|------------------------------------------------------------------|----------------------------------------------------------------------|
| Test file | `data/test.bin`: 262144 random bytes (256 KiB), the same file in every run |
| Maximum payload | 1024 bytes, so the file is $N$ = 256 packets |
| Link rate | 1 Mbit/s in each direction |
| Emulator queue | 128 packets in each direction |
| Propagation delay | 20 ms in each direction |
| Jitter, DATA loss, ACK loss, corruption, duplication, reordering | 0 |
| Sequence-number width $k$ | 7 bits |
| Window $W$ | 16 (Go-Back-N and Selective Repeat) |
| Sender | $\mathit{RTO}_ {\min}$ = 200 ms (`-r`), give up after 10 retransmissions of a packet (`-x`) |
| Receiver | linger time 25 s (`-q`) |

The baseline is `scenarios/baseline.conf`; each experiment changes only the parameters it studies,
and every deviation is stated in its section.

## 4.2 One run

`scripts/run_one.sh` makes one run into a folder `runs/<experiment>/<run>/`:

1. It writes `emulator.conf`, the scenario file with the run's seed, log path and ports filled in,
   and `params.txt` with the protocol, $W$, $k$, the seed and any extra options.
2. It starts the receiver, then the emulator, then the sender, each only once the one before has
   bound its port, so that no first packet is lost to a port that is not open yet. Ports are fixed
   (9001 and 9002), so runs never overlap.
3. It waits for the sender, then for the receiver, which exits after its linger time, and stops the
   emulator with SIGTERM.
4. It compares the SHA-256 hashes of the test file and the received file, and writes `result.txt`:
   both hashes, whether they match, the exit status of each program and whether one of them hit the
   time limit of 600 s.

The folder then holds the three logs, the configuration and the result: everything a metric is
computed from, and everything needed to repeat the run.

## 4.3 Log format

All three programs write the same CSV format, one line per event:

```
ts_us,component,event,type,num,len,flags,info
1546739566,sender,rtt_sample,data,0,1024,0,rtt_us=51611
```

`ts_us` is the time in microseconds on `CLOCK_MONOTONIC`, the same clock in all three programs;
`type`, `num`, `len` and `flags` describe the packet the event concerns; `info` holds `key=value`
pairs. The logs are fully buffered and written at the end, since writing every line at once would
change the times being measured.

| Program | Events |
|----------|----------------------------------------------------------------------|
| sender | `start`, `send`, `retx`, `ack`, `ack_ignored`, `timeout`, `rtt_sample`, `rto_update`, `done`, `give_up`, `drop`, `warn` |
| receiver | `start`, `recv`, `ack`, `deliver`, `buffer`, `discard`, `drop`, `complete`, `exit`, `give_up`, `warn` |
| emulator | `start`, `recv`, `enqueue`, `tx_start`, `tx_end`, `forward`, `drop`, `corrupt`, `duplicate`, `reorder` |

## 4.4 Metrics

`analysis/analyze.py` computes, for every run, the metrics of section 3.3 of the assignment:

| Metric | Computed as |
|-------------------------|----------------------------------------------------------------------|
| Completion time $C$ | From the sender's first `send` event to its last accepted `ack` before `done`: from the moment the first DATA packet is sent until the sender has the acknowledgment of the last one. Empty if the sender gave up. |
| Goodput | File size in bits divided by $C$: $8 \cdot 262144 / C$. |
| Retransmission overhead | Bytes of the sender's `retx` events divided by the bytes of its `send` and `retx` events; each packet counts with its 12-byte header. |
| Link utilization $U$ | The sum of $t_{\text{end}} - t_{\text{start}}$ over the emulator's DATA transmissions without the `RETX` flag, divided by $C$: the share of the transfer during which the DATA link carried new data. The times are the emulator's scheduled transmission times. |
| Integrity | Whether the SHA-256 hashes of the test file and the received file match (`result.txt`). |
| RTT and RTO | The sender's `rtt_sample` events (one per RTT sample, section 2.5) and `rto_update` events (every change of the RTO, with $\mathit{SRTT}$ and $\mathit{RTTVAR}$). |

The `RETX` flag (section 2.2) exists for the utilization: sequence numbers wrap, so the emulator's
log cannot tell a new packet from a retransmission by its number. A retransmission keeps the link
busy but carries nothing new, so it does not count; a duplicate copy takes no link time at all.

The completion time stops at the sender, not at the receiver: the receiver's linger time of 25 s
belongs to the end of every run but to no transfer, and is left out.

`analyze.py` also counts timeouts, retransmissions and the emulator's and receiver's events (drops,
corruptions, duplicates, reorderings, buffered and discarded packets), and writes per experiment:

- `metrics.csv`: one row per run;
- `summary.csv`: per configuration, the mean and the sample standard deviation over the seeds, taken
  over the runs whose sender completed the transfer;
- `tables.md`: the tables of the results sections;
- `plots/`: the plots of Experiments 1 to 4.

## 4.5 Expected values

`analysis/theory.py` holds the derivations of sections 5.2, 6.2 and 7.2 as code. `analyze.py` draws
its values as the dashed "model" lines of the plots, and the tables give them next to the
measurements. Running `python3 analysis/theory.py` prints the expected-value tables of the report.

## 4.6 Experiments, seeds and repetitions

`scripts/run_all.sh` makes every run of Experiments 1 to 5 with one command and checks each run's
outcome against the expected one: an intact file everywhere, except for the windows above the limit
in Experiment 5, which must deliver a corrupted file. All parameters, scenario files and seeds are
fixed in the script.

| Experiment | Runs | Scenario files | Seeds |
|------------|------|--------------------------------------------------------|----------------------------|
| 1 | 13 | `baseline.conf` | 337 |
| 2 | 33 | `baseline.conf`, `exp2-loss5.conf`, `exp2-loss10.conf` | five seeds; one run at 0 % |
| 3 | 36 | `exp3-delay20/50/100/200.conf` | the first three |
| 4 | 36 | `exp4-corruption/reordering/duplication/ackloss.conf` | the first three |
| 5 | 46 | `exp5-gbn-k3.conf`, `exp5-gbn-k4.conf`, `exp5-sr.conf` | 337 |
| Robustness | 54 | `robust-*.conf` | the first three |

The seeds are 3141592653, 2718281828, 1414213562, 1732050807 and 2236067977, the digits of $\pi$,
$e$, $\sqrt 2$, $\sqrt 3$ and $\sqrt 5$. Runs without random impairments use 337; their seed has
no effect, so they run once, except the failing windows of Experiment 5, which run three times to
show that they fail the same way every time.

All runs were made on one machine, under WSL 2 (Ubuntu), from a clone of the repository on the
Linux file system. Writing the logs to the Windows file system made the measured times a few percent
longer (section 10.3). Every run and its logs are in `runs/`, and each results section names the
folder.

To repeat every run and every plot from a fresh clone:

```
make && make test
scripts/run_all.sh              # Experiments 1-5, about two hours
scripts/run_all.sh robust       # the robustness runs
```
