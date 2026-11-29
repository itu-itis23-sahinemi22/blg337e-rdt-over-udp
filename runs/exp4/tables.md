# Tables of exp4

Written by analysis/analyze.py from metrics.csv. A cell "mean ± std (model)" gives the mean and standard deviation over the seeds and the value of analysis/theory.py.

## Raw data, one row per run, with the emulator's counts of dropped, corrupted, duplicated and reordered packets (both directions)

| Impairment | Protocol | Seed | Completion time | Goodput | Retransmission overhead | Timeouts | Dropped | Corrupted | Duplicated | Reordered | Hashes match |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ACK loss | SW | 1414213562 | 19.87 s | 105.5 kbit/s | 7.6 % | 21 | 21 | 0 | 0 | 0 | yes |
| ACK loss | SW | 2718281828 | 17.36 s | 120.8 kbit/s | 5.9 % | 16 | 16 | 0 | 0 | 0 | yes |
| ACK loss | SW | 3141592653 | 16.83 s | 124.6 kbit/s | 5.5 % | 15 | 15 | 0 | 0 | 0 | yes |
| ACK loss | GBN | 1414213562 | 2.163 s | 969.5 kbit/s | 0.0 % | 0 | 17 | 0 | 0 | 0 | yes |
| ACK loss | GBN | 2718281828 | 2.164 s | 969.1 kbit/s | 0.0 % | 0 | 16 | 0 | 0 | 0 | yes |
| ACK loss | GBN | 3141592653 | 2.164 s | 969.2 kbit/s | 0.0 % | 0 | 15 | 0 | 0 | 0 | yes |
| ACK loss | SR | 1414213562 | 8.896 s | 235.7 kbit/s | 7.6 % | 21 | 21 | 0 | 0 | 0 | yes |
| ACK loss | SR | 2718281828 | 3.835 s | 546.8 kbit/s | 5.9 % | 16 | 16 | 0 | 0 | 0 | yes |
| ACK loss | SR | 3141592653 | 4.621 s | 453.8 kbit/s | 5.5 % | 15 | 15 | 0 | 0 | 0 | yes |
| Corruption | SW | 1414213562 | 23.64 s | 88.7 kbit/s | 10.2 % | 29 | 0 | 29 | 0 | 0 | yes |
| Corruption | SW | 2718281828 | 21.38 s | 98.1 kbit/s | 9.9 % | 28 | 0 | 28 | 0 | 0 | yes |
| Corruption | SW | 3141592653 | 23.63 s | 88.7 kbit/s | 10.8 % | 31 | 0 | 31 | 0 | 0 | yes |
| Corruption | GBN | 1414213562 | 12.93 s | 162.2 kbit/s | 44.1 % | 13 | 0 | 39 | 0 | 0 | yes |
| Corruption | GBN | 2718281828 | 16.00 s | 131.1 kbit/s | 41.0 % | 12 | 0 | 44 | 0 | 0 | yes |
| Corruption | GBN | 3141592653 | 11.52 s | 182.1 kbit/s | 45.3 % | 14 | 0 | 48 | 0 | 0 | yes |
| Corruption | SR | 1414213562 | 7.820 s | 268.2 kbit/s | 10.2 % | 29 | 0 | 29 | 0 | 0 | yes |
| Corruption | SR | 2718281828 | 5.032 s | 416.8 kbit/s | 9.9 % | 28 | 0 | 28 | 0 | 0 | yes |
| Corruption | SR | 3141592653 | 6.624 s | 316.6 kbit/s | 10.8 % | 31 | 0 | 31 | 0 | 0 | yes |
| Duplication | SW | 1414213562 | 12.81 s | 163.7 kbit/s | 0.0 % | 0 | 0 | 0 | 23 | 0 | yes |
| Duplication | SW | 2718281828 | 12.83 s | 163.5 kbit/s | 0.0 % | 0 | 0 | 0 | 26 | 0 | yes |
| Duplication | SW | 3141592653 | 12.82 s | 163.6 kbit/s | 0.0 % | 0 | 0 | 0 | 35 | 0 | yes |
| Duplication | GBN | 1414213562 | 2.164 s | 969.2 kbit/s | 0.0 % | 0 | 0 | 0 | 23 | 0 | yes |
| Duplication | GBN | 2718281828 | 2.164 s | 969.1 kbit/s | 0.0 % | 0 | 0 | 0 | 26 | 0 | yes |
| Duplication | GBN | 3141592653 | 2.164 s | 969.3 kbit/s | 0.0 % | 0 | 0 | 0 | 35 | 0 | yes |
| Duplication | SR | 1414213562 | 2.164 s | 969.3 kbit/s | 0.0 % | 0 | 0 | 0 | 23 | 0 | yes |
| Duplication | SR | 2718281828 | 2.164 s | 969.3 kbit/s | 0.0 % | 0 | 0 | 0 | 26 | 0 | yes |
| Duplication | SR | 3141592653 | 2.163 s | 969.4 kbit/s | 0.0 % | 0 | 0 | 0 | 35 | 0 | yes |
| Reordering | SW | 1414213562 | 21.65 s | 96.9 kbit/s | 10.8 % | 31 | 0 | 0 | 0 | 31 | yes |
| Reordering | SW | 2718281828 | 22.16 s | 94.7 kbit/s | 11.4 % | 33 | 0 | 0 | 0 | 36 | yes |
| Reordering | SW | 3141592653 | 20.88 s | 100.5 kbit/s | 9.9 % | 28 | 0 | 0 | 0 | 30 | yes |
| Reordering | GBN | 1414213562 | 16.50 s | 127.1 kbit/s | 46.7 % | 14 | 0 | 0 | 0 | 47 | yes |
| Reordering | GBN | 2718281828 | 11.80 s | 177.8 kbit/s | 43.6 % | 14 | 0 | 0 | 0 | 61 | yes |
| Reordering | GBN | 3141592653 | 10.26 s | 204.3 kbit/s | 44.8 % | 13 | 0 | 0 | 0 | 47 | yes |
| Reordering | SR | 1414213562 | 2.164 s | 969.3 kbit/s | 0.0 % | 0 | 0 | 0 | 0 | 26 | yes |
| Reordering | SR | 2718281828 | 2.164 s | 969.1 kbit/s | 0.0 % | 0 | 0 | 0 | 0 | 33 | yes |
| Reordering | SR | 3141592653 | 2.163 s | 969.4 kbit/s | 0.0 % | 0 | 0 | 0 | 0 | 28 | yes |

## Mean ± standard deviation over the seeds

| Impairment | Protocol | Completion time | Goodput | Retransmission overhead | Timeouts | Intact |
|---|---|---|---|---|---|---|
| ACK loss | SW | 18.02 ± 1.624 s | 117.0 ± 10.1 kbit/s | 6.3 ± 1.1 % | 17.3 ± 3.2 | yes |
| ACK loss | GBN | 2.164 ± 0.000 s | 969.3 ± 0.2 kbit/s | 0.0 ± 0.0 % | 0.0 ± 0.0 | yes |
| ACK loss | SR | 5.784 ± 2.724 s | 412.1 ± 159.7 kbit/s | 6.3 ± 1.1 % | 17.3 ± 3.2 | yes |
| Corruption | SW | 22.88 ± 1.303 s | 91.8 ± 5.4 kbit/s | 10.3 ± 0.5 % | 29.3 ± 1.5 | yes |
| Corruption | GBN | 13.48 ± 2.294 s | 158.5 ± 25.7 kbit/s | 43.5 ± 2.2 % | 13.0 ± 1.0 | yes |
| Corruption | SR | 6.492 ± 1.399 s | 333.9 ± 75.8 kbit/s | 10.3 ± 0.5 % | 29.3 ± 1.5 | yes |
| Duplication | SW | 12.82 ± 0.011 s | 163.6 ± 0.1 kbit/s | 0.0 ± 0.0 % | 0.0 ± 0.0 | yes |
| Duplication | GBN | 2.164 ± 0.000 s | 969.2 ± 0.1 kbit/s | 0.0 ± 0.0 % | 0.0 ± 0.0 | yes |
| Duplication | SR | 2.164 ± 0.000 s | 969.3 ± 0.1 kbit/s | 0.0 ± 0.0 % | 0.0 ± 0.0 | yes |
| Reordering | SW | 21.56 ± 0.644 s | 97.3 ± 2.9 kbit/s | 10.7 ± 0.8 % | 30.7 ± 2.5 | yes |
| Reordering | GBN | 12.85 ± 3.250 s | 169.7 ± 39.2 kbit/s | 45.0 ± 1.5 % | 13.7 ± 0.6 | yes |
| Reordering | SR | 2.164 ± 0.000 s | 969.3 ± 0.2 kbit/s | 0.0 ± 0.0 % | 0.0 ± 0.0 | yes |
