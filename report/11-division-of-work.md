# 11. Division of work

The work was split along the interface between the protocol and the emulator: the packet format
and the log format were fixed first, and the two sides were then built in parallel. Every task was a
GitHub issue with one owner, and every change reached `main` through a pull request that passed the
continuous integration (build with `-Werror`, unit tests, end-to-end smoke test).

| Area | Emir Şahin (150220072) | Yakup Mete Mağden (150240082) |
|------|------------------------|-------------------------------|
| Interfaces | Packet format, ACK rules, termination, sender and receiver command line (`docs/interfaces.md` sections 1–5) | Log format, emulator configuration and scenario format (`docs/interfaces.md` sections 6–7) |
| Protocol | Sender and receiver: Stop-and-Wait, Go-Back-N, Selective Repeat; RTO estimator; CRC-32; command-line parsing; UDP helpers | |
| Emulator | | Relay, link rate, queues and propagation delay; jitter, loss, corruption, duplication and reordering; per-packet scenario actions |
| Common code | Packet, CRC-32, CLI, UDP and log helpers | Pseudo-random number generator; final version and documentation of the log helpers |
| Testing | Unit tests, continuous integration, end-to-end smoke test | Emulator tests with dummy traffic (`tests/dummy_traffic.py`), PRNG tests |
| Specification | Protocol specification (`docs/protocol.md`), state-machine diagrams | |
| Experiments | `run_one.sh`, `run_all.sh`, the scenario files of Experiments 1–5 and the robustness runs; running all experiments | |
| Analysis | `analyze.py`, `theory.py`, `tables.py` | |
| Documentation | README, report | |

In the demo, each of us presents the other's part as well as their own.
