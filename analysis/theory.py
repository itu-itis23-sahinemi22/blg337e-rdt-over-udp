"""Expected values of Experiments 1-3, from the derivations in the report (issue #18).

Experiments 1 and 3 use the completion-time formula of section 7.2, Experiment 2 the loss model
of section 6.2. analyze.py draws these values as the "model" lines of its plots.

    python3 analysis/theory.py

prints the tables of sections 6.3 and 7.4, to check them against the report.
"""

N = 256  # packets in the test file: 262144 bytes / 1024
FILE_BYTES = 262144
RATE_BPS = 1_000_000  # link rate, each direction
T = 1036 * 8 / RATE_BPS  # link time of a DATA packet: 12-byte header + 1024-byte payload
TA = 12 * 8 / RATE_BPS  # link time of an ACK
RTO_MIN = 0.200  # -r, s
RTO_MAX = 2.0  # s
BASE_TAU = 0.020  # baseline propagation delay, s


def rtt0(tau=BASE_TAU):
    """RTT of a packet that finds the queue empty."""
    return T + 2 * tau + TA


def completion(w, tau=BASE_TAU):
    """Completion time without loss (section 7.2): N / W groups, max(W T, RTT0) apart."""
    return (N / w - 1) * max(w * T, rtt0(tau)) + (w - 1) * T + rtt0(tau)


def goodput_bps(c):
    return FILE_BYTES * 8 / c


def ideal(w, tau=BASE_TAU):
    """Experiments 1 and 3: completion time, goodput and link utilization without loss."""
    c = completion(w, tau)
    return {"completion_s": c, "goodput_bps": goodput_bps(c), "overhead": 0.0,
            "utilization": N * T / c, "timeouts": 0.0}


def mean_rto(c, r):
    """Mean RTO at a timeout when a timeout continues the chain with probability c (6.2)."""
    return sum((1 - c) * c ** (j - 1) * min(2 ** (j - 1) * r, RTO_MAX) for j in range(1, 200))


def loss(protocol, p, w=16, tau=BASE_TAU):
    """Experiment 2: the loss model of section 6.2, DATA loss probability p."""
    if p == 0:
        return ideal(1 if protocol == "sw" else w, tau)
    prop = 2 * tau + TA  # propagation there and back, plus the ACK's link time
    lost = N * p / (1 - p)  # lost transmissions = timeouts
    if protocol == "sw":
        rbar = mean_rto(1 - (1 - p) ** 2, rtt0(tau) + RTO_MIN)
        c = N * (rtt0(tau) + p / (1 - p) * rbar)
        overhead = p
    elif protocol == "sr":
        stall = w * T + RTO_MIN - (2 * w - 1) * T + 2 * prop
        c = N * T + prop + lost * stall
        overhead = p
    elif protocol == "gbn":
        rbar = mean_rto(1 - (1 - p) ** w, w * T + RTO_MIN)
        c = N * (1 - p + w * p) * T + lost * (rbar - w * T + prop) + prop
        overhead = w * p / (1 - p + w * p)
    else:
        raise ValueError(protocol)
    return {"completion_s": c, "goodput_bps": goodput_bps(c), "overhead": overhead,
            "utilization": N * (1 - p) * T / c, "timeouts": lost}


def loss_given_counts(protocol, p, timeouts, link_packets, w=16, tau=BASE_TAU):
    """Experiment 2: the completion time the loss model gives for the timeouts a run actually had,
    instead of the expected N p / (1 - p). For Go-Back-N the link time is that of the DATA
    transmissions that reached the link (sent minus dropped), instead of N (1 - p + W p)."""
    prop = 2 * tau + TA
    if protocol == "sw":
        return N * rtt0(tau) + timeouts * mean_rto(1 - (1 - p) ** 2, rtt0(tau) + RTO_MIN)
    if protocol == "sr":
        return N * T + prop + timeouts * (w * T + RTO_MIN - (2 * w - 1) * T + 2 * prop)
    if protocol == "gbn":
        rbar = mean_rto(1 - (1 - p) ** w, w * T + RTO_MIN)
        return link_packets * T + timeouts * (rbar - w * T + prop) + prop
    raise ValueError(protocol)


def steady_rtt(w, tau=BASE_TAU):
    """Experiment 3: the RTT once the window is open, without jitter (section 7.2): RTT0, or
    W T when the window holds more than one RTT of link time; the RTO is 200 ms above it."""
    return max(w * T, rtt0(tau))


def _row(cells):
    print("  ".join(f"{c:>12}" for c in cells))


def main():
    print("Experiment 1")
    _row(["protocol", "W", "completion", "goodput", "utilization"])
    for proto, w in [("sw", 1)] + [(p, w) for p in ("gbn", "sr") for w in (1, 2, 4, 8, 16, 32)]:
        e = ideal(w)
        _row([proto, w, f"{e['completion_s']:.3f} s", f"{e['goodput_bps'] / 1000:.1f} kbit/s",
              f"{100 * e['utilization']:.1f} %"])
    print("\nExperiment 2 (section 6.3)")
    _row(["protocol", "p", "completion", "goodput", "overhead", "utilization", "timeouts"])
    for proto in ("sw", "gbn", "sr"):
        for p in (0, 0.05, 0.10):
            e = loss(proto, p)
            _row([proto, f"{100 * p:.0f} %", f"{e['completion_s']:.2f} s",
                  f"{e['goodput_bps'] / 1000:.1f} kbit/s", f"{100 * e['overhead']:.1f} %",
                  f"{100 * e['utilization']:.1f} %", f"{e['timeouts']:.1f}"])
    print("\nExperiment 3 (section 7.4)")
    _row(["tau", "protocol", "W", "completion", "goodput", "utilization"])
    for tau_ms in (20, 50, 100, 200):
        for proto, w in (("sw", 1), ("sr", 16), ("sr", 64)):
            e = ideal(w, tau_ms / 1000)
            _row([f"{tau_ms} ms", proto, w, f"{e['completion_s']:.2f} s",
                  f"{e['goodput_bps'] / 1000:.1f} kbit/s", f"{100 * e['utilization']:.1f} %"])


if __name__ == "__main__":
    main()
