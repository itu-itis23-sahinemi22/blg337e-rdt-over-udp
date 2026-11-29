# Tables of robust

Written by analysis/analyze.py from metrics.csv. A cell "mean ± std (model)" gives the mean and standard deviation over the seeds and the value of analysis/theory.py.

## Every impairment with every protocol

| Scenario | Protocol | Runs | Intact | Completion time | Retransmission overhead | Timeouts | Sender / receiver status |
|---|---|---|---|---|---|---|---|
| ackloss | SW | 3 | yes | 22.52 ± 2.979 s | 10.2 ± 1.1 % | 29.0 ± 3.6 | 0 / 0 |
| ackloss | GBN | 3 | yes | 2.164 ± 0.001 s | 0.0 ± 0.0 % | 0.0 ± 0.0 | 0 / 0 |
| ackloss | SR | 3 | yes | 7.753 ± 2.374 s | 10.2 ± 1.1 % | 29.0 ± 3.6 | 0 / 0 |
| all | SW | 3 | yes | 34.15 ± 3.864 s | 17.2 ± 0.6 % | 53.3 ± 2.1 | 0 / 0 |
| all | GBN | 3 | yes | 34.09 ± 10.20 s | 59.1 ± 4.5 % | 24.3 ± 4.0 | 0 / 0 |
| all | SR | 3 | yes | 10.16 ± 2.823 s | 12.1 ± 0.7 % | 35.3 ± 2.3 | 0 / 0 |
| corruption | SW | 3 | yes | 37.82 ± 3.495 s | 19.3 ± 0.4 % | 61.3 ± 1.5 | 0 / 0 |
| corruption | GBN | 3 | yes | 40.86 ± 7.478 s | 62.9 ± 2.5 % | 28.3 ± 3.8 | 0 / 0 |
| corruption | SR | 3 | yes | 15.55 ± 2.236 s | 19.3 ± 0.4 % | 61.3 ± 1.5 | 0 / 0 |
| dataloss | SW | 3 | yes | 22.87 ± 1.564 s | 10.1 ± 1.1 % | 28.7 ± 3.5 | 0 / 0 |
| dataloss | GBN | 3 | yes | 31.32 ± 10.61 s | 57.8 ± 4.4 % | 22.7 ± 4.0 | 0 / 0 |
| dataloss | SR | 3 | yes | 5.884 ± 0.663 s | 10.1 ± 1.1 % | 28.7 ± 3.5 | 0 / 0 |
| duplication | SW | 3 | yes | 12.84 ± 0.004 s | 0.0 ± 0.0 % | 0.0 ± 0.0 | 0 / 0 |
| duplication | GBN | 3 | yes | 2.163 ± 0.001 s | 0.0 ± 0.0 % | 0.0 ± 0.0 | 0 / 0 |
| duplication | SR | 3 | yes | 2.164 ± 0.001 s | 0.0 ± 0.0 % | 0.0 ± 0.0 | 0 / 0 |
| reordering | SW | 3 | yes | 31.34 ± 1.228 s | 17.2 ± 0.6 % | 53.3 ± 2.1 | 0 / 0 |
| reordering | GBN | 3 | yes | 47.80 ± 1.081 s | 64.9 ± 0.5 % | 30.7 ± 0.6 | 0 / 0 |
| reordering | SR | 3 | yes | 2.164 ± 0.001 s | 0.0 ± 0.0 % | 0.0 ± 0.0 | 0 / 0 |
