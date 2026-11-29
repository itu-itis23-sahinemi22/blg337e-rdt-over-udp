"""The result tables of the report, in Markdown, from the rows of metrics.csv (issue #18).

analyze.py calls write_tables() for each experiment and writes runs/<experiment>/tables.md: the
raw data (one row per run) and the means over the seeds, in the columns of the report's results
sections, ready to paste. A cell "mean ± std (model)" gives the mean and the standard deviation
over the seeds and, in brackets, the value of analysis/theory.py. Means are taken over the runs
whose sender completed the transfer.
"""

import os
import statistics

import theory

PROTOCOLS = ("sw", "gbn", "sr")
SHORT = {"sw": "SW", "gbn": "GBN", "sr": "SR"}
EXP4_NAMES = {"corruption": "Corruption", "reordering": "Reordering",
              "duplication": "Duplication", "ackloss": "ACK loss"}


# ---------------------------------------------------------------------------------------------
# helpers

def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def done(runs):
    return [r for r in runs if r["completion_s"] is not None]


def mean_std(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None
    return statistics.fmean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def group(rows, key):
    groups = {}
    for row in rows:
        groups.setdefault(key(row), []).append(row)
    return groups


def fmt(value, unit, digits=2, scale=1.0):
    return "–" if value is None else f"{value * scale:.{digits}f}{unit}"


def seconds(v):
    return fmt(v, " s", 3 if v is not None and v < 10 else 2)


def kbps(v):
    return fmt(v, " kbit/s", 1)


def pct(v):
    return fmt(v, " %", 1, 100)


def ms(v):
    return fmt(v, " ms", 1)


def stat(runs, metric, show, model=None):
    """mean ± std over the completed runs, with the model value in brackets"""
    mean, std = mean_std([r[metric] for r in done(runs)])
    if mean is None:
        return "–"
    text = show(mean)
    if len(done(runs)) > 1:  # "16.5 %" and "0.3 %" become "16.5 ± 0.3 %"
        value, _, unit = text.partition(" ")
        text = f"{value} ± {show(std).partition(' ')[0]}" + (f" {unit}" if unit else "")
    return text if model is None else f"{text} ({show(model)})"


def intact(runs):
    good = sum(1 for r in runs if r["hash_match"] == "yes")
    return "yes" if good == len(runs) else f"{good} of {len(runs)}"


def statuses(runs):
    return ", ".join(sorted({f"{r['sender_status']} / {r['receiver_status']}" for r in runs}))


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def proto_key(row):
    return PROTOCOLS.index(row["protocol"]) if row["protocol"] in PROTOCOLS else 9


def impairment(row):
    name = os.path.basename(row["scenario"] or "")
    return name[len("exp4-"):-len(".conf")] if name.startswith("exp4-") else name


# ---------------------------------------------------------------------------------------------
# one function per experiment: a list of (title, table)

def exp1(rows):
    out = []
    for r in sorted(rows, key=lambda r: (proto_key(r), num(r["w"]))):
        w = int(num(r["w"]))
        model = theory.ideal(w)
        diff = 100 * (r["completion_s"] / model["completion_s"] - 1) if r["completion_s"] else None
        out.append([SHORT[r["protocol"]], w, seconds(r["completion_s"]),
                    seconds(model["completion_s"]), fmt(diff, " %", 1),
                    kbps(r["goodput_kbps"]), pct(r["link_utilization"]),
                    r["retransmissions"], r["hash_match"]])
    return [("One row per run, next to the model of section 7.2",
             table(["Protocol", "W", "Completion time", "Model", "Difference", "Goodput",
                    "Link utilization", "Retransmissions", "Hashes match"], out))]


def exp2(rows):
    def own_model(r):
        p = num(r["data_loss"])
        if r["completion_s"] is None:
            return None
        link = r["new_packets"] + r["retransmissions"] - r["emu_data_drop"]
        return theory.loss_given_counts(r["protocol"], p, r["timeouts"], link,
                                        int(num(r["w"])) if r["protocol"] != "sw" else 1)

    key = lambda r: (num(r["data_loss"]), proto_key(r), r["seed"])  # noqa: E731
    raw = [[SHORT[r["protocol"]], pct(num(r["data_loss"])), r["seed"], seconds(r["completion_s"]),
            seconds(own_model(r)), kbps(r["goodput_kbps"]), pct(r["retx_overhead"]),
            pct(r["link_utilization"]), r["timeouts"], r["hash_match"]]
           for r in sorted(rows, key=key)]
    mean = []
    groups = group(rows, lambda r: (proto_key(r), num(r["data_loss"])))
    for (_, p), runs in sorted(groups.items()):
        proto = runs[0]["protocol"]
        w = int(num(runs[0]["w"])) if proto != "sw" else 1
        m = theory.loss(proto, p, w)
        own = mean_std([own_model(r) for r in runs])[0]
        mean.append([SHORT[proto], pct(p), stat(runs, "completion_s", seconds, m["completion_s"]),
                     seconds(own), stat(runs, "goodput_kbps", kbps, m["goodput_bps"] / 1000),
                     stat(runs, "retx_overhead", pct, m["overhead"]),
                     stat(runs, "link_utilization", pct, m["utilization"]),
                     stat(runs, "timeouts", lambda v: f"{v:.1f}", m["timeouts"]), intact(runs)])
    return [
        ("Raw data, one row per run; \"Model, own timeouts\" is the completion time the model of "
         "section 6.2 gives for the run's own number of timeouts",
         table(["Protocol", "p", "Seed", "Completion time", "Model, own timeouts", "Goodput",
                "Retransmission overhead", "Link utilization", "Timeouts", "Hashes match"], raw)),
        ("Mean ± standard deviation over the seeds (expected value of section 6.3)",
         table(["Protocol", "p", "Completion time", "Model, own timeouts", "Goodput",
                "Retransmission overhead", "Link utilization", "Timeouts", "Intact"], mean)),
    ]


def exp3(rows):
    config = lambda r: (num(r["data_delay_ms"]), proto_key(r), num(r["w"]))  # noqa: E731
    raw = [[fmt(num(r["data_delay_ms"]), " ms", 0), SHORT[r["protocol"]], r["w"], r["seed"],
            seconds(r["completion_s"]), kbps(r["goodput_kbps"]), pct(r["link_utilization"]),
            r["retransmissions"], ms(r["rtt_mean_ms"]), r["hash_match"]]
           for r in sorted(rows, key=lambda r: (config(r), r["seed"]))]
    mean, rto = [], []
    for (delay, _, w), runs in sorted(group(rows, config).items()):
        tau = delay / 1000
        m = theory.ideal(int(w), tau)
        name = SHORT[runs[0]["protocol"]]
        mean.append([fmt(delay, " ms", 0), name, int(w),
                     stat(runs, "completion_s", seconds, m["completion_s"]),
                     stat(runs, "goodput_kbps", kbps, m["goodput_bps"] / 1000),
                     stat(runs, "link_utilization", pct, m["utilization"]), intact(runs)])
        rtt = theory.steady_rtt(int(w), tau) * 1000
        rto.append([fmt(delay, " ms", 0), name, int(w), stat(runs, "rtt_mean_ms", ms),
                    stat(runs, "srtt_final_ms", ms, rtt),
                    stat(runs, "rto_final_ms", ms, rtt + theory.RTO_MIN * 1000),
                    stat(runs, "rto_max_ms", ms), stat(runs, "retransmissions", lambda v: f"{v:.1f}")])
    return [
        ("Raw data, one row per run",
         table(["τ", "Protocol", "W", "Seed", "Completion time", "Goodput", "Link utilization",
                "Retransmissions", "Mean RTT", "Hashes match"], raw)),
        ("Mean ± standard deviation over the seeds (expected value of section 7.4)",
         table(["τ", "Protocol", "W", "Completion time", "Goodput", "Link utilization", "Intact"],
               mean)),
        ("RTT and RTO: mean of all samples, SRTT and RTO at the end of the transfer (steady state "
         "of section 7.4), largest RTO after the first sample",
         table(["τ", "Protocol", "W", "Mean RTT", "Final SRTT", "Final RTO", "Largest RTO",
                "Retransmissions"], rto)),
    ]


def exp4(rows, names=EXP4_NAMES):
    key = lambda r: (impairment(r), proto_key(r))  # noqa: E731
    raw = [[names.get(impairment(r), impairment(r)), SHORT[r["protocol"]], r["seed"],
            seconds(r["completion_s"]), kbps(r["goodput_kbps"]), pct(r["retx_overhead"]),
            r["timeouts"], r["emu_data_drop"] + r["emu_ack_drop"], r["emu_corrupt"],
            r["emu_duplicate"], r["emu_reorder"], r["hash_match"]]
           for r in sorted(rows, key=lambda r: (key(r), r["seed"]))]
    mean = []
    for (imp, _), runs in sorted(group(rows, key).items()):
        mean.append([names.get(imp, imp), SHORT[runs[0]["protocol"]],
                     stat(runs, "completion_s", seconds), stat(runs, "goodput_kbps", kbps),
                     stat(runs, "retx_overhead", pct),
                     stat(runs, "timeouts", lambda v: f"{v:.1f}"), intact(runs)])
    return [
        ("Raw data, one row per run, with the emulator's counts of dropped, corrupted, duplicated "
         "and reordered packets (both directions)",
         table(["Impairment", "Protocol", "Seed", "Completion time", "Goodput",
                "Retransmission overhead", "Timeouts", "Dropped", "Corrupted", "Duplicated",
                "Reordered", "Hashes match"], raw)),
        ("Mean ± standard deviation over the seeds",
         table(["Impairment", "Protocol", "Completion time", "Goodput", "Retransmission overhead",
                "Timeouts", "Intact"], mean)),
    ]


def exp5(rows):
    key = lambda r: (r["scenario"] or "", proto_key(r), num(r["k"]), num(r["w"]))  # noqa: E731
    out = []
    for (_, _, k, w), runs in sorted(group(rows, key).items()):
        sizes = ", ".join(sorted({str(r["received_bytes"]) for r in runs}))
        matches = ", ".join(r["hash_match"] for r in runs)
        out.append([SHORT[runs[0]["protocol"]], int(k), int(w), matches, sizes, statuses(runs)])
    return [("One row per window; the windows above the limit ran three times",
             table(["Protocol", "k", "W", "Hashes match", "Received size (bytes)",
                    "Sender / receiver status"], out))]


def robust(rows):
    names = {os.path.basename(r["scenario"] or ""): os.path.basename(r["scenario"] or "")
             .removeprefix("robust-").removesuffix(".conf") for r in rows}
    key = lambda r: (names[os.path.basename(r["scenario"] or "")], proto_key(r))  # noqa: E731
    out = []
    for (imp, _), runs in sorted(group(rows, key).items()):
        out.append([imp, SHORT[runs[0]["protocol"]], len(runs), intact(runs),
                    stat(runs, "completion_s", seconds), stat(runs, "retx_overhead", pct),
                    stat(runs, "timeouts", lambda v: f"{v:.1f}"), statuses(runs)])
    return [("Every impairment with every protocol",
             table(["Scenario", "Protocol", "Runs", "Intact", "Completion time",
                    "Retransmission overhead", "Timeouts", "Sender / receiver status"], out))]


TABLES = {"exp1": exp1, "exp2": exp2, "exp3": exp3, "exp4": exp4, "exp5": exp5, "robust": robust}


def write_tables(exp, rows, path):
    """writes tables.md for the experiment; returns False for an unknown experiment name"""
    if exp not in TABLES:
        return False
    parts = [f"# Tables of {exp}", "",
             "Written by analysis/analyze.py from metrics.csv. A cell \"mean ± std (model)\" "
             "gives the mean and standard deviation over the seeds and the value of "
             "analysis/theory.py."]
    for title, text in TABLES[exp](rows):
        parts += ["", f"## {title}", "", text]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts) + "\n")
    return True
