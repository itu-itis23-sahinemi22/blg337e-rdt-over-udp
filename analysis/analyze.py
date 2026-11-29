#!/usr/bin/env python3
"""Metrics and plots of one experiment, computed from the logs of its runs (issue #18).

    python3 analysis/analyze.py runs/<experiment>

Reads every run folder that scripts/run_one.sh (#10) wrote under runs/<experiment>/ and writes:

    runs/<experiment>/metrics.csv   one row per run
    runs/<experiment>/summary.csv   mean and standard deviation over the seeds of each configuration
    runs/<experiment>/tables.md     the result tables of the report in Markdown (analysis/tables.py)
    runs/<experiment>/plots/*.png   the plots of exp1 to exp4 (exp5 and robust: tables only)

The metrics, as defined in docs/interfaces.md section 6.4 and section 3.3 of the assignment:

    completion time   from the sender's first `send` event to its last accepted `ack` (the one
                      that completes the transfer); empty if the sender gave up
    goodput           file size in bits / completion time
    retransmission    bytes of the sender's `retx` events / bytes of its `send` and `retx`
    overhead          events, each packet counted with its 12-byte header
    link utilization  sum of tx_end_us - tx_start_us over the emulator's DATA transmissions
                      without the RETX flag (new data only) / completion time
    integrity         hash_match of result.txt (SHA-256 of the input and the received file)
    RTT and RTO       the sender's rtt_sample and rto_update events

The "model" lines of the plots come from analysis/theory.py. Only the standard library, numpy and
matplotlib are used (apt install python3-matplotlib python3-numpy).
"""

import csv
import os
import statistics
import sys

import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables  # noqa: E402
import theory  # noqa: E402

HEADER_BYTES = 12
FLAG_RETX = 0x01
FIRST_SEED = "3141592653"  # the first seed of scripts/run_all.sh: the run shown in RTT/RTO plots

PROTOCOLS = ("sw", "gbn", "sr")
NAMES = {"sw": "Stop-and-Wait", "gbn": "Go-Back-N", "sr": "Selective Repeat"}
# categorical slots 1-3 of the dataviz reference palette, validated as a set (colour-blind safe);
# a protocol keeps its colour in every plot
COLORS = {"sw": "#257de0", "gbn": "#f47230", "sr": "#00b894"}
MARKERS = {"sw": "o", "gbn": "s", "sr": "^"}
# Experiment 3 compares configurations, not protocols: SW, SR W = 16, SR W = 64
EXP3_CONFIGS = (("sw", 1), ("sr", 16), ("sr", 64))
EXP3_COLORS = {("sw", 1): "#257de0", ("sr", 16): "#00b894", ("sr", 64): "#f2a600"}
EXP3_MARKERS = {("sw", 1): "o", ("sr", 16): "^", ("sr", 64): "D"}
EXP4_IMPAIRMENTS = ("corruption", "reordering", "duplication", "ackloss")
EXP4_NAMES = {"corruption": "Corruption", "reordering": "Reordering",
              "duplication": "Duplication", "ackloss": "ACK loss"}

INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"

# the columns of metrics.csv, in order
COLUMNS = [
    "run", "protocol", "w", "k", "seed", "scenario", "sender_args", "receiver_args",
    "data_delay_ms", "data_jitter_ms", "data_loss", "ack_loss", "data_corruption",
    "ack_corruption", "data_duplication", "ack_duplication", "data_reordering", "ack_reordering",
    "hash_match", "sender_status", "receiver_status", "emulator_status", "timeout",
    "file_bytes", "received_bytes", "completion_s", "goodput_kbps", "retx_overhead",
    "link_utilization", "new_packets", "retransmissions", "timeouts", "gave_up",
    "rtt_samples", "rtt_mean_ms", "rtt_std_ms", "srtt_final_ms", "rto_final_ms", "rto_max_ms",
    "emu_data_recv", "emu_data_drop", "emu_ack_recv", "emu_ack_drop", "emu_queue_full",
    "emu_corrupt", "emu_duplicate", "emu_reorder",
    "rcv_delivered", "rcv_buffered", "rcv_discarded", "rcv_dropped",
]
SCENARIO_KEYS = COLUMNS[COLUMNS.index("data_delay_ms"):COLUMNS.index("ack_reordering") + 1]
# the metrics averaged in summary.csv
SUMMARY_METRICS = ["completion_s", "goodput_kbps", "retx_overhead", "link_utilization",
                   "retransmissions", "timeouts", "rtt_mean_ms", "rto_final_ms"]


# ---------------------------------------------------------------------------------------------
# reading a run

def read_kv(path):
    """key=value lines of params.txt, result.txt or emulator.conf; {} if the file is missing."""
    values = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return values


def parse_info(text):
    """the space-separated key=value pairs of a log line's info field"""
    return dict(item.split("=", 1) for item in text.split() if "=" in item)


def read_log(path):
    """the events of a log (section 6) as dicts; [] if the log is missing"""
    events = []
    try:
        with open(path, newline="") as f:
            reader = csv.reader(f)
            next(reader, None)  # header
            for row in reader:
                if len(row) < 8:
                    continue  # a line cut off when a program was killed
                events.append({
                    "ts": int(row[0]), "event": row[2], "type": row[3], "num": row[4],
                    "len": int(row[5]) if row[5] else 0, "flags": int(row[6]) if row[6] else 0,
                    "info": parse_info(row[7]),
                })
    except FileNotFoundError:
        pass
    return events


def count(events, name, direction=None):
    return sum(1 for e in events
               if e["event"] == name and (direction is None or e["info"].get("dir") == direction))


def sender_metrics(events):
    m = {}
    start = next((e for e in events if e["event"] == "start"), None)
    m["file_bytes"] = int(start["info"]["bytes"]) if start and "bytes" in start["info"] else None
    first_send = next((e["ts"] for e in events if e["event"] == "send"), None)
    end = None
    for e in events:
        if e["event"] == "ack":
            end = e["ts"]  # the last accepted ACK before `done`
        elif e["event"] == "done":
            break
    else:
        end = None  # no `done`: the sender gave up or was stopped
    m["completion_s"] = (end - first_send) / 1e6 if end is not None and first_send is not None \
        else None

    new = [e["len"] + HEADER_BYTES for e in events if e["event"] == "send"]
    retx = [e["len"] + HEADER_BYTES for e in events if e["event"] == "retx"]
    m["new_packets"] = len(new)
    m["retransmissions"] = len(retx)
    m["retx_overhead"] = sum(retx) / (sum(new) + sum(retx)) if new or retx else None
    m["timeouts"] = count(events, "timeout")
    m["gave_up"] = "yes" if count(events, "give_up") else "no"
    if m["completion_s"] and m["file_bytes"] is not None:
        m["goodput_kbps"] = m["file_bytes"] * 8 / m["completion_s"] / 1000
    else:
        m["goodput_kbps"] = None

    rtts = [int(e["info"]["rtt_us"]) / 1000 for e in events if e["event"] == "rtt_sample"]
    m["rtt_samples"] = len(rtts)
    m["rtt_mean_ms"] = statistics.fmean(rtts) if rtts else None
    m["rtt_std_ms"] = statistics.stdev(rtts) if len(rtts) > 1 else None
    rtos = [e["info"] for e in events if e["event"] == "rto_update"]
    m["srtt_final_ms"] = int(rtos[-1]["srtt_us"]) / 1000 if rtos else None
    m["rto_final_ms"] = int(rtos[-1]["rto_us"]) / 1000 if rtos else None
    # the largest RTO the transfer itself reached: the initial 1 s (reason=init) is left out
    reached = [int(r["rto_us"]) for r in rtos if r.get("reason") != "init"]
    m["rto_max_ms"] = max(reached) / 1000 if reached else None
    return m, first_send


def emulator_metrics(events):
    m = {
        "emu_data_recv": count(events, "recv", "data"), "emu_data_drop": count(events, "drop", "data"),
        "emu_ack_recv": count(events, "recv", "ack"), "emu_ack_drop": count(events, "drop", "ack"),
        "emu_queue_full": sum(1 for e in events
                              if e["event"] == "drop" and e["info"].get("reason") == "queue_full"),
        "emu_corrupt": count(events, "corrupt"), "emu_duplicate": count(events, "duplicate"),
        "emu_reorder": count(events, "reorder"),
    }
    # link time of new DATA packets, from the scheduled times of each transmission (section 6.4)
    new_us = sum(int(e["info"]["tx_end_us"]) - int(e["info"]["tx_start_us"]) for e in events
                 if e["event"] == "tx_end" and e["info"].get("dir") == "data"
                 and not e["flags"] & FLAG_RETX)
    return m, new_us


def receiver_metrics(events):
    complete = next((e for e in events if e["event"] == "complete"), None)
    return {
        "received_bytes": int(complete["info"]["bytes"]) if complete else None,
        "rcv_delivered": count(events, "deliver"), "rcv_buffered": count(events, "buffer"),
        "rcv_discarded": count(events, "discard"), "rcv_dropped": count(events, "drop"),
    }


def analyze_run(path):
    """the row of metrics.csv for one run folder, and its RTT/RTO series for the plots"""
    params = read_kv(os.path.join(path, "params.txt"))
    result = read_kv(os.path.join(path, "result.txt"))
    conf = read_kv(os.path.join(path, "emulator.conf"))
    sender = read_log(os.path.join(path, "sender.log"))
    row = {"run": os.path.basename(path)}
    for key in ("protocol", "w", "k", "seed", "scenario", "sender_args", "receiver_args"):
        row[key] = params.get(key)
    for key in SCENARIO_KEYS:
        row[key] = conf.get(key)
    for key in ("hash_match", "sender_status", "receiver_status", "emulator_status", "timeout"):
        row[key] = result.get(key)

    s, first_send = sender_metrics(sender)
    row.update(s)
    e, new_us = emulator_metrics(read_log(os.path.join(path, "emulator.log")))
    row.update(e)
    row["link_utilization"] = new_us / 1e6 / row["completion_s"] if row["completion_s"] else None
    row.update(receiver_metrics(read_log(os.path.join(path, "receiver.log"))))
    if row["received_bytes"] is None:
        received = os.path.join(path, "received.bin")  # kept only when the hashes differ
        if os.path.exists(received):
            row["received_bytes"] = os.path.getsize(received)

    t0 = first_send or 0
    series = {
        "rtt": [((ev["ts"] - t0) / 1e6, int(ev["info"]["rtt_us"]) / 1000)
                for ev in sender if ev["event"] == "rtt_sample"],
        "rto": [((ev["ts"] - t0) / 1e6, int(ev["info"]["rto_us"]) / 1000,
                 int(ev["info"]["srtt_us"]) / 1000)
                for ev in sender if ev["event"] == "rto_update" and ev["ts"] >= t0],
    }
    return row, series


# ---------------------------------------------------------------------------------------------
# tables

def as_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def sort_key(row):
    """runs in the order of the experiment's variable: delay, loss, scenario, then protocol and
    window, then seed"""
    proto = PROTOCOLS.index(row["protocol"]) if row["protocol"] in PROTOCOLS else 9
    return (as_number(row["data_delay_ms"]) or 0, as_number(row["data_loss"]) or 0,
            row["scenario"] or "", proto, as_number(row["w"]) or 0, as_number(row["k"]) or 0,
            row["sender_args"] or "", row["seed"] or "", row["run"])


def cell(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def write_csv(path, columns, rows):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([cell(row.get(c)) for c in columns])


def config_key(row):
    """the runs of one configuration differ only in the seed"""
    return (row["protocol"], row["w"], row["k"], row["scenario"], row["sender_args"],
            row["receiver_args"])


def completed(runs):
    """the runs whose sender got every packet acknowledged: summary.csv and the plots average
    only these, since a transfer that was given up has no completion time to compare"""
    return [r for r in runs if r["completion_s"] is not None]


def mean_std(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None
    return statistics.fmean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault(config_key(row), []).append(row)
    summary = []
    for runs in groups.values():
        first = runs[0]
        s = {key: first[key] for key in ("protocol", "w", "k", "scenario", "sender_args",
                                         "receiver_args")}
        s.update({key: first[key] for key in SCENARIO_KEYS})
        s["runs"] = len(runs)
        s["intact"] = sum(1 for r in runs if r["hash_match"] == "yes")
        done = completed(runs)
        s["completed"] = len(done)
        for metric in SUMMARY_METRICS:
            s[metric + "_mean"], s[metric + "_std"] = mean_std([r[metric] for r in done])
        summary.append(s)
    columns = (["protocol", "w", "k", "scenario", "sender_args", "receiver_args"] + SCENARIO_KEYS
               + ["runs", "completed", "intact"]
               + [m + suffix for m in SUMMARY_METRICS for suffix in ("_mean", "_std")])
    return summary, columns


# ---------------------------------------------------------------------------------------------
# plots

def style():
    plt.rcParams.update({
        "figure.figsize": (6.0, 3.6), "figure.dpi": 100, "savefig.dpi": 200,
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
        "text.color": INK, "axes.labelcolor": INK_2, "axes.edgecolor": AXIS,
        "xtick.color": INK_2, "ytick.color": INK_2, "axes.titlecolor": INK,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "grid.linestyle": "-",
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 1.6, "lines.markersize": 6, "legend.frameon": False,
        "legend.fontsize": 8,
    })


def save(fig, plots, name):
    fig.tight_layout()
    path = os.path.join(plots, name)
    fig.savefig(path)
    plt.close(fig)
    return path


def model_handle(label="model"):
    """one legend entry for the dashed model lines of all series"""
    return Line2D([], [], color=INK_2, linestyle="--", linewidth=1.2, label=label)


def errorbar(ax, xs, groups, metric, scale, color, marker, label):
    """mean and standard deviation over the seeds of each x, as markers joined by a line"""
    points = []
    for x, runs in zip(xs, groups):
        mean, std = mean_std([r[metric] for r in completed(runs)])
        if mean is not None:
            points.append((x, mean * scale, std * scale))
    if not points:
        return None
    px, py, pe = zip(*points)
    ax.errorbar(px, py, yerr=pe, color=color, marker=marker, markeredgecolor="white",
                markeredgewidth=0.8, capsize=3, elinewidth=1, label=label, zorder=3)
    return points[-1]


def place_labels(ax, labels, gap_px=12):
    """direct labels beside the last point of each series, pushed apart vertically so that
    labels of series ending at nearly the same value do not overlap. call after the limits."""
    if not labels:
        return
    fig = ax.figure
    fig.canvas.draw()
    points = sorted((ax.transData.transform((x, y))[1], x, y, text) for x, y, text in labels)
    last = None
    for py, x, y, text in points:
        target = py if last is None else max(py, last + gap_px)
        last = target
        ax.annotate(text, (x, y), xytext=(7, (target - py) * 72 / fig.dpi),
                    textcoords="offset points", va="center", fontsize=8, color=INK)


def by(rows, **match):
    return [r for r in rows if all(str(r[k]) == str(v) for k, v in match.items())]


METRIC_AXES = {
    "completion_s": ("Completion time (s)", 1),
    "goodput_kbps": ("Goodput (kbit/s)", 1),
    "link_utilization": ("Link utilization (%)", 100),
    "retx_overhead": ("Retransmission overhead (%)", 100),
}
FILE_NAMES = {"completion_s": "completion", "goodput_kbps": "goodput",
              "link_utilization": "utilization", "retx_overhead": "overhead"}
MODEL_KEYS = {"completion_s": ("completion_s", 1), "goodput_kbps": ("goodput_bps", 1e-3),
              "link_utilization": ("utilization", 100), "retx_overhead": ("overhead", 100)}


def plot_exp1(rows, plots):
    windows = sorted({int(r["w"]) for r in rows if r["protocol"] in ("gbn", "sr")})
    written = []
    for metric in ("completion_s", "goodput_kbps", "link_utilization"):
        label, scale = METRIC_AXES[metric]
        model_key, model_scale = MODEL_KEYS[metric]
        fig, ax = plt.subplots()
        ax.plot(windows, [theory.ideal(w)[model_key] * model_scale for w in windows],
                color=INK_2, linestyle="--", linewidth=1.2, zorder=2)
        # Go-Back-N and Selective Repeat give the same values without loss: larger squares
        # under smaller triangles keep both visible
        for proto, size in (("gbn", 8), ("sr", 5)):
            mean = [mean_std([r[metric] for r in completed(by(rows, protocol=proto, w=w))])[0] for w in windows]
            pts = [(w, m * scale) for w, m in zip(windows, mean) if m is not None]
            if pts:
                ax.plot(*zip(*pts), color=COLORS[proto], marker=MARKERS[proto], markersize=size,
                        markeredgecolor="white", markeredgewidth=0.8, label=NAMES[proto], zorder=3)
        sw = mean_std([r[metric] for r in completed(by(rows, protocol="sw"))])[0]
        if sw is not None:
            ax.plot([1], [sw * scale], linestyle="none", color=COLORS["sw"], marker=MARKERS["sw"],
                    markersize=8, markeredgecolor="white", markeredgewidth=0.8,
                    label=NAMES["sw"], zorder=4)
        ax.set_xscale("log", base=2)
        ax.set_xticks(windows, [str(w) for w in windows])
        ax.minorticks_off()
        ax.set_xlabel("Window size W (packets)")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        handles, _ = ax.get_legend_handles_labels()
        ax.legend(handles=handles + [model_handle()])
        ax.set_title(f"Experiment 1: {label.split(' (')[0].lower()} against the window size")
        written.append(save(fig, plots, f"exp1-{FILE_NAMES[metric]}.png"))
    return written


def plot_exp2(rows, plots):
    losses = sorted({as_number(r["data_loss"]) for r in rows if as_number(r["data_loss"]) is not None})
    xs = [100 * p for p in losses]
    written = []
    for metric in ("goodput_kbps", "retx_overhead", "completion_s", "link_utilization"):
        label, scale = METRIC_AXES[metric]
        model_key, model_scale = MODEL_KEYS[metric]
        fig, ax = plt.subplots()
        labels = []
        for proto in PROTOCOLS:
            groups = [[r for r in by(rows, protocol=proto) if as_number(r["data_loss"]) == p]
                      for p in losses]
            ax.plot(xs, [theory.loss(proto, p)[model_key] * model_scale for p in losses],
                    color=COLORS[proto], linestyle="--", linewidth=1.2, zorder=2)
            last = errorbar(ax, xs, groups, metric, scale, COLORS[proto], MARKERS[proto],
                            NAMES[proto])
            if last:
                labels.append((last[0], last[1], NAMES[proto]))
        ax.set_xticks(xs, [f"{x:g} %" for x in xs])
        ax.set_xlim(min(xs) - 1, max(xs) + 3.5)  # room for the direct labels
        ax.set_xlabel("DATA packet loss probability p")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        handles, _ = ax.get_legend_handles_labels()
        ax.legend(handles=handles + [model_handle()], loc="best")
        place_labels(ax, labels)
        ax.set_title(f"Experiment 2: {label.split(' (')[0].lower()} against the loss probability")
        written.append(save(fig, plots, f"exp2-{FILE_NAMES[metric]}.png"))
    return written


def plot_exp3(rows, series, plots):
    delays = sorted({int(as_number(r["data_delay_ms"])) for r in rows
                     if as_number(r["data_delay_ms"]) is not None})
    written = []
    for metric, logy in (("link_utilization", False), ("completion_s", True)):
        label, scale = METRIC_AXES[metric]
        model_key, model_scale = MODEL_KEYS[metric]
        fig, ax = plt.subplots()
        labels = []
        for proto, w in EXP3_CONFIGS:
            name = NAMES[proto] if proto == "sw" else f"{NAMES[proto]}, W = {w}"
            groups = [[r for r in by(rows, protocol=proto, w=w)
                       if as_number(r["data_delay_ms"]) == d] for d in delays]
            ax.plot(delays, [theory.ideal(w, d / 1000)[model_key] * model_scale for d in delays],
                    color=EXP3_COLORS[(proto, w)], linestyle="--", linewidth=1.2, zorder=2)
            last = errorbar(ax, delays, groups, metric, scale, EXP3_COLORS[(proto, w)],
                            EXP3_MARKERS[(proto, w)], name)
            if last:
                labels.append((last[0], last[1], "SW" if proto == "sw" else f"SR, W = {w}"))
        ax.set_xticks(delays, [str(d) for d in delays])
        ax.set_xlim(0, max(delays) * 1.18)
        ax.set_xlabel("Propagation delay each way (ms), jitter 10 % of it")
        ax.set_ylabel(label)
        if logy:
            ax.set_yscale("log")
        else:
            ax.set_ylim(0, 105)
        handles, _ = ax.get_legend_handles_labels()
        ax.legend(handles=handles + [model_handle()], loc="best")
        place_labels(ax, labels)
        ax.set_title(f"Experiment 3: {label.split(' (')[0].lower()} against the delay")
        written.append(save(fig, plots, f"exp3-{FILE_NAMES[metric]}.png"))

    # RTT samples, SRTT and RTO over one transfer of each delay, for the first seed
    for proto, w in EXP3_CONFIGS:
        fig, axes = plt.subplots(2, 2, figsize=(7.0, 5.0), sharex=False)
        drawn = False
        for ax, d in zip(axes.flat, delays):
            runs = [r for r in by(rows, protocol=proto, w=w) if as_number(r["data_delay_ms"]) == d]
            run = next((r for r in runs if r["seed"] == FIRST_SEED), runs[0] if runs else None)
            if run is None:
                ax.set_visible(False)
                continue
            s = series[run["run"]]
            if s["rtt"]:
                ax.plot(*zip(*s["rtt"]), linestyle="none", marker="o", markersize=2.5,
                        color=COLORS["sw"], label="RTT sample")
            if s["rto"]:
                t, rto, srtt = zip(*s["rto"])
                ax.step(t, srtt, where="post", color=COLORS["sr"], linewidth=1.4, label="SRTT")
                ax.step(t, rto, where="post", color=COLORS["gbn"], linewidth=1.4, label="RTO")
            ax.set_title(f"delay {d} ms, jitter {d // 10} ms", fontsize=9)
            ax.set_xlabel("Time since the first packet (s)")
            ax.set_ylabel("ms")
            ax.set_ylim(bottom=0)
            drawn = True
        if not drawn:
            plt.close(fig)
            continue
        handles, labels = axes.flat[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", ncol=3, markerscale=2.5)
        name = NAMES[proto] if proto == "sw" else f"{NAMES[proto]}, W = {w}"
        fig.suptitle(f"Experiment 3: RTT and RTO over the transfer, {name}", fontsize=10,
                     color=INK)
        fig.tight_layout(rect=(0, 0.05, 1, 0.97))
        path = os.path.join(plots, f"exp3-rto-{proto}-w{w}.png" if proto != "sw" else "exp3-rto-sw.png")
        fig.savefig(path)
        plt.close(fig)
        written.append(path)
    return written


def impairment(row):
    name = os.path.basename(row["scenario"] or "")
    return name[len("exp4-"):-len(".conf")] if name.startswith("exp4-") else None


def plot_exp4(rows, plots):
    imps = [i for i in EXP4_IMPAIRMENTS if any(impairment(r) == i for r in rows)]
    written = []
    width = 0.26
    for metric in ("completion_s", "retx_overhead"):
        label, scale = METRIC_AXES[metric]
        fig, ax = plt.subplots()
        for j, proto in enumerate(PROTOCOLS):
            xs, means, stds = [], [], []
            for i, imp in enumerate(imps):
                mean, std = mean_std([r[metric] for r in completed(by(rows, protocol=proto))
                                      if impairment(r) == imp])
                if mean is not None:
                    xs.append(i + (j - 1) * width)
                    means.append(mean * scale)
                    stds.append(std * scale)
            # a white edge leaves a thin surface gap between neighbouring bars
            ax.bar(xs, means, width, yerr=stds, color=COLORS[proto], edgecolor="white",
                   linewidth=1, label=NAMES[proto], error_kw={"elinewidth": 1, "capsize": 2,
                                                             "ecolor": INK_2})
        ax.set_xticks(range(len(imps)), [EXP4_NAMES[i] + " 5 %" for i in imps])
        ax.set_ylabel(label)
        ax.grid(axis="x", visible=False)
        ax.legend()
        ax.set_title(f"Experiment 4: {label.split(' (')[0].lower()} for each impairment")
        written.append(save(fig, plots, f"exp4-{FILE_NAMES[metric]}.png"))
    return written


# ---------------------------------------------------------------------------------------------

def main(argv):
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print("usage: python3 analysis/analyze.py runs/<experiment>", file=sys.stderr)
        return 2
    exp_dir = argv[1].rstrip("/")
    exp = os.path.basename(exp_dir)
    run_dirs = sorted(os.path.join(exp_dir, d) for d in os.listdir(exp_dir)
                      if os.path.isfile(os.path.join(exp_dir, d, "params.txt")))
    if not run_dirs:
        print(f"analyze: no run folders (with params.txt) under {exp_dir}", file=sys.stderr)
        return 1

    rows, series = [], {}
    for path in run_dirs:
        row, s = analyze_run(path)
        rows.append(row)
        series[row["run"]] = s
    rows.sort(key=sort_key)
    write_csv(os.path.join(exp_dir, "metrics.csv"), COLUMNS, rows)
    summary, columns = summarize(rows)
    summary.sort(key=lambda s: sort_key({**s, "seed": "", "run": ""}))
    write_csv(os.path.join(exp_dir, "summary.csv"), columns, summary)
    has_tables = tables.write_tables(exp, rows, os.path.join(exp_dir, "tables.md"))

    plotters = {"exp1": plot_exp1, "exp2": plot_exp2, "exp4": plot_exp4,
                "exp3": lambda r, p: plot_exp3(r, series, p)}
    written = []
    if exp in plotters:
        plots = os.path.join(exp_dir, "plots")
        os.makedirs(plots, exist_ok=True)
        style()
        written = plotters[exp](rows, plots)

    intact = sum(1 for r in rows if r["hash_match"] == "yes")
    print(f"analyze: {exp_dir}: {len(rows)} runs, {intact} intact; metrics.csv, summary.csv"
          + (", tables.md" if has_tables else "")
          + (f", {len(written)} plots in plots/" if written else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
