# Reliable data transfer over UDP

BLG 337E Project 1: a reliable file transfer protocol on top of UDP, with Stop-and-Wait, Go-Back-N
and Selective Repeat, a CRC-32 on every packet and an adaptive retransmission timeout (RFC 6298 with
Karn's rule), tested through an impairment emulator. Three separate C programs talk over UDP on
`127.0.0.1`: the **sender** sends a file to the **emulator**, which delays, drops, corrupts,
duplicates or reorders packets and forwards them to the **receiver**; ACKs take the same path back.

| Document | Content |
|---|---|
| [docs/interfaces.md](docs/interfaces.md) | Packet format, ACK rules, termination, command lines, log format, emulator configuration |
| [docs/protocol.md](docs/protocol.md) | Protocol specification: the reasons for each rule, the RTO estimator, the state-machine diagrams |
| [report/](report/) | Technical report, one Markdown file per section |
| [BLG337E_Project_1.pdf](BLG337E_Project_1.pdf) | The assignment |

## 1. Build

On Ubuntu (or WSL Ubuntu on Windows):

```sh
sudo apt update
sudo apt install -y build-essential python3 python3-matplotlib python3-numpy
make            # builds bin/sender, bin/receiver, bin/emulator
make test       # unit tests, tests/test_*.c
make smoke      # end-to-end: sender and receiver over loopback, every protocol
```

The programs use only the C standard library and the POSIX API. `iproute2` (`ss`) and `coreutils`
(`timeout`, `sha256sum`), which the run scripts use, are part of every Ubuntu installation.

On WSL, clone the repository inside the Linux file system (for example `~/`), not under
`/mnt/c/...`: logs written to the Windows file system are slower and make the measured times a few
percent longer.

## 2. Run one transfer by hand

Start the receiver, then the emulator, then the sender, each in its own terminal, from the
repository root:

```sh
mkdir -p runs/scratch
./bin/receiver -p gbn -P 9002 -f runs/scratch/received.bin -L runs/scratch/receiver.log
./bin/emulator scenarios/baseline.conf
./bin/sender   -p gbn -P 9001 -f data/test.bin -L runs/scratch/sender.log
```

The sender exits when the whole file is acknowledged; the receiver exits 25 s later (`-q`). Then
stop the emulator with Ctrl-C, which writes its log, and compare the files:

```sh
sha256sum data/test.bin runs/scratch/received.bin
```

`scripts/run_one.sh` (section 4) does all of this in one command.

## 3. Parameters

Every parameter is set at run time; nothing needs recompiling. The defaults are the baseline of the
assignment.

### 3.1 Sender and receiver

| Option | Sender | Receiver | Default | Allowed values |
|---|---|---|---|---|
| `-p` | protocol: `sw`, `gbn`, `sr` | the same | required | |
| `-f` | file to send | file to write | required | |
| `-P` | emulator port to send to | port to listen on | required | 1 … 65535 |
| `-L` | log file | log file | required | |
| `-w` | window size `W` | the same | 16 | 1 … 2^k; ignored with `sw` |
| `-k` | sequence-number width in bits | the same | 7 | 3 … 8 |
| `-m` | max payload in bytes | — | 1024 | 1 … 65495 |
| `-r` | minimum RTO in ms, also its least margin above the smoothed RTT | — | 200 | 1 … 1999 |
| `-x` | retransmissions of one packet before giving up | — | 10 | 1 … 4294967295 |
| `-q` | — | linger time: ms without any datagram before exiting | 25000 | 1 … 2147483647 |
| `-h` | print the usage | the same | | |

`-p`, `-w` and `-k` must be the same on both sides. A window above the safe limit (`2^k − 1` for
Go-Back-N, `2^(k−1)` for Selective Repeat) prints a warning and still runs: Experiment 5 needs it.
A run with a larger `-x` needs a larger `-q` (docs/interfaces.md 4.2): `-q` must exceed
`x × 2 s + 2 s`.

Exit status: 0 success, 1 the transfer failed (the sender gave up, or the receiver's file is
incomplete), 2 invalid arguments or a system error.

### 3.2 Emulator

```sh
./bin/emulator <configuration file>
```

The configuration file holds one `key=value` per line; `#` starts a comment line. Every key is
required, unknown and repeated keys are rejected. The baseline is
[scenarios/baseline.conf](scenarios/baseline.conf).

| Key | Meaning | Baseline | Allowed values |
|---|---|---|---|
| `listen_port` | port the sender sends to | 9001 | 1 … 65535 |
| `receiver_port` | port of the receiver | 9002 | 1 … 65535, not `listen_port` |
| `log_path` | log file | `runs/scratch/emulator.log` | a writable path |
| `seed` | seed of the random generator: the same scenario and seed give the same run | 337 | 0 … 4294967295 |
| `data_rate_bps`, `ack_rate_bps` | link rate in bit/s | 1000000 | > 0 |
| `data_queue`, `ack_queue` | queue capacity in packets | 128 | > 0 |
| `data_delay_ms`, `ack_delay_ms` | propagation delay | 20 | ≥ 0 |
| `data_jitter_ms`, `ack_jitter_ms` | jitter `j`: a uniform offset in [−j, +j], order kept | 0 | 0 … the delay |
| `data_loss`, `ack_loss` | probability of dropping a packet | 0 | 0 … 1 |
| `data_corruption`, `ack_corruption` | probability of flipping one random bit | 0 | 0 … 1 |
| `data_duplication`, `ack_duplication` | probability of delivering a packet twice | 0 | 0 … 1 |
| `data_reordering`, `ack_reordering` | probability of holding a packet back behind the next one | 0 | 0 … 1 |

Lines without `=` are actions on single packets. The index counts the datagrams of one direction
from 1, retransmissions included:

| Action | Effect |
|---|---|
| `drop <data\|ack> <index>` | drop that packet |
| `corrupt <data\|ack> <index>` | flip one random bit of it |
| `duplicate <data\|ack> <index>` | deliver it twice |
| `reorder <data\|ack> <index>` | deliver it after the packet that follows it |
| `delay <data\|ack> <index> <ms>` | delay it by that many extra milliseconds |

Ctrl-C or SIGTERM stops the emulator; it writes its log and exits with 0. Exit status 2 means an
invalid configuration (the line number is printed) or a system error.

## 4. Run scripts

Run them from the repository root after `make`.

### One run

```sh
scripts/run_one.sh -o runs/<folder> -c <scenario> -s <seed> -p <sw|gbn|sr> [-w W] [-k k] \
                   [-S "<sender options>"] [-R "<receiver options>"]
```

It starts the receiver, the emulator and the sender in that order, transfers
[data/test.bin](data/test.bin) (262144 random bytes, used in every run), stops the emulator and
compares the SHA-256 hashes. The run folder, which must be under `runs/`, gets:

| File | Content |
|---|---|
| `emulator.conf` | the scenario with `seed`, `log_path` and the ports filled in |
| `params.txt` | protocol, `w`, `k`, seed, scenario, extra sender and receiver options |
| `sender.log`, `receiver.log`, `emulator.log` | the three logs (docs/interfaces.md 6) |
| `result.txt` | both hashes, `hash_match`, the exit status of each program, `timeout` |
| `received.bin` | kept only when the hashes differ |

Example, Selective Repeat with `W = 8` at 5 % DATA loss:

```sh
scripts/run_one.sh -o runs/scratch/sr-loss5 -c scenarios/exp2-loss5.conf -s 2718281828 -p sr -w 8
```

Exit status 0 when all three programs exit with 0 and the hashes match, 1 otherwise, 2 for a usage
error.

### All experiments

```sh
scripts/run_all.sh                 # Experiments 1-5, then the analysis
scripts/run_all.sh exp2 exp3       # only these
scripts/run_all.sh robust          # every impairment with every protocol (not run by default)
scripts/run_all.sh --dry-run exp1  # print the run_one.sh commands without running them
```

Each experiment starts from an empty `runs/<experiment>/` and puts each run in
`runs/<experiment>/<run id>/`. The scenarios, seeds and parameters of every run are fixed in
[scripts/run_all.sh](scripts/run_all.sh):

| Experiment | Runs | Scenario files | Seeds |
|---|---|---|---|
| `exp1` ideal network | SW; GBN and SR with W = 1, 2, 4, 8, 16, 32 | `baseline.conf` | 337 |
| `exp2` DATA loss 0, 5, 10 % | SW, GBN, SR | `baseline.conf`, `exp2-loss*.conf` | 5 seeds |
| `exp3` delay 20, 50, 100, 200 ms, jitter 10 % | SW, SR W = 16, SR W = 64 | `exp3-delay*.conf` | 3 seeds |
| `exp4` corruption, reordering, duplication, ACK loss at 5 % | SW, GBN, SR | `exp4-*.conf` | 3 seeds |
| `exp5` sequence-number limits, k = 3 and 4 | GBN and SR, every W up to one above the limit | `exp5-*.conf` | 337, `-x 20 -q 45000` |
| `robust` each impairment at 10 %, and all at 3 % | SW, GBN, SR | `robust-*.conf` | 3 seeds |

The seeds are 3141592653, 2718281828, 1414213562, 1732050807 and 2236067977. Most of a run's time
is the receiver's 25 s linger, so the five experiments take about two hours. The script prints
each run's outcome, and at the end lists every run that did not end as expected (in Experiment 5
the windows above the limit are expected to deliver a corrupted file); its exit status is then 1.

## 5. Analysis

```sh
python3 analysis/analyze.py runs/<experiment>    # run_all.sh calls it after each experiment
python3 analysis/theory.py                       # the expected values of Experiments 1-3
```

`analyze.py` reads the logs of every run in the folder and writes:

| File | Content |
|---|---|
| `runs/<experiment>/metrics.csv` | one row per run: parameters, completion time, goodput, retransmission overhead, link utilization, timeouts, RTT and RTO, emulator and receiver counters, hash result |
| `runs/<experiment>/summary.csv` | mean and standard deviation over the seeds of each configuration |
| `runs/<experiment>/plots/*.png` | the plots of the experiment, measured against the model of `theory.py` |

The metrics are defined at the top of [analysis/analyze.py](analysis/analyze.py) and in
docs/interfaces.md 6.4.

## 6. Emulator tests

The dummy traffic generator [tests/dummy_traffic.py](tests/dummy_traffic.py) tests the emulator
without the real sender and receiver: it sends its own DATA and ACK packets, with a correct CRC-32,
through the emulator and checks what comes out.

| Test function | Scenario | Checks |
|---|---|---|
| `test_relay()` | `baseline.conf` | one DATA packet and one ACK are relayed, and the RTT |
| `test_fifo()` | `baseline.conf` | 10 DATA packets arrive in order |
| `test_ack_fifo()` | `baseline.conf` | 10 ACKs arrive in order |
| `test_queue()` | `queue_test.conf` | a DATA queue of 3 at 10 kbit/s: packets 0-3 arrive, the other 6 are dropped as `queue_full` |
| `test_ack_queue()` | `ack_queue_test.conf` | the same in the ACK direction |
| `test_loss()` | `loss_test.conf` | 100% DATA packet loss |
| `test_corruption()` | `corruption_test.conf` | exactly one bit flipped per packet |
| `test_fifo()` | `jitter_test.conf` | propagation delay bounds and FIFO preservation, checked using logs |
| `test_duplication()` | `duplication_test.conf` | each packet is delivered twice consecutively |
| `test_reordering()` | `reordering_test.conf` | pairwise packet reordering |
| `test_determinism()` | `determinism_test.conf` | reproducible packet contents, delivery order and impairment events with the same
seed |
| `test_probability()` | `probability_test.conf` | observed packet loss rate with 1000 DATA packets |
Start a fresh emulator with the test's scenario, then run the test in a second terminal:
| `test_actions()` | `actions_test.conf` | scripted DATA loss, corruption, duplication, reordering and extra delay |
| `test_ack_actions()` | `ack_actions_test.conf` | scripted ACK loss and duplication |
```sh
make
mkdir -p runs/scratch
./bin/emulator scenarios/baseline.conf
python3 tests/dummy_traffic.py
```

`python3 tests/dummy_traffic.py` runs the test named in its main block; to run another one without
editing the file, call it from `tests/`, e.g. `python3 -c "import dummy_traffic as d; d.test_queue()"`.
Restart the emulator before each test, and stop it with Ctrl-C so that its log is written.

The probability test produced 197 lost packets out of 1000
with a configured DATA loss probability of 20%.
No queue overflow occurred.

Individual impairment tests were performed in the DATA direction.
Both directions share the same impairment implementation
but use independent configurations and PRNG states.

Scripted action tests verified packet-specific impairments,
including a 50 ms extra delay without delaying subsequent packets.

Eight invalid action configurations were rejected with
the correct line number and exit status 2.

The baseline FIFO regression test also passed.

## 7. Repository layout

| Path | Content |
|---|---|
| `src/sender.c`, `src/receiver.c`, `src/emulator.c` | the three programs |
| `src/common/` | packet format, CRC-32, RTO estimator, CLI, UDP, log and PRNG helpers |
| `tests/` | unit tests (`make test`), the smoke test (`make smoke`), the emulator tests (`dummy_traffic.py`) |
| `scenarios/` | emulator configuration of every experiment, and of the emulator tests |
| `scripts/` | `run_one.sh`, `run_all.sh` |
| `analysis/` | `analyze.py`, `theory.py` |
| `data/test.bin` | the test file |
| `runs/` | the logs, metrics and plots of every run |
| `docs/`, `report/` | specification and report |
