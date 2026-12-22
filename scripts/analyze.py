"""Turn results/raw_timings.csv and results/accuracy.csv into tables and figures.

Outputs:
  results/summary.csv          min / median / max / spread, speedup, efficiency, Karp-Flatt
  results/accuracy_summary.csv RMS error vs number of trials, fitted slope
  figures/*.png                charts used in the report and slides

Speedup is always measured against the MINIMUM time of the separate sequential
program (mc_seq), never against the parallel program at p = 1.
"""
import csv
import math
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from common import RESULTS, ROOT

FIG = os.path.join(ROOT, "figures")
PHYS_CORES = 6

# Palette (categorical slots in fixed order) and text inks.
C = {"blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "yellow": "#f2a600",
     "magenta": "#ee7fac", "green": "#008a17", "violet": "#6a4ce2", "red": "#ec4647"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 200, "font.size": 9.5, "axes.edgecolor": INK2,
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "lines.linewidth": 2, "lines.markersize": 5,
})


def load_raw():
    with open(os.path.join(RESULTS, "raw_timings.csv")) as f:
        rows = [r for r in csv.DictReader(f) if r["repeat"] != "0"]  # drop warm-up runs
    for r in rows:
        r["threads"] = int(r["threads"]); r["trials"] = int(r["trials"])
        r["time_s"] = float(r["time_s"]); r["imbalance"] = float(r["imbalance"])
    return rows


def summarise(rows):
    groups = defaultdict(list)
    for r in rows:
        if r["experiment"] == "concurrent":  # handled by concurrent()
            continue
        key = (r["experiment"], r["model"], r["version"], r["threads"], r["schedule"], r["trials"])
        groups[key].append(r)
    out = []
    # sequential baseline per (experiment, model, trials)
    seq = {(k[0], k[1], k[5]): min(x["time_s"] for x in v) for k, v in groups.items() if k[2] == "seq"}
    for key, v in sorted(groups.items()):
        exp, model, version, p, sched, n = key
        t = sorted(x["time_s"] for x in v)
        tmin, tmed, tmax = t[0], statistics.median(t), t[-1]
        base = seq.get((exp, model, n))
        S = base / tmin if base else float("nan")
        E = S / p
        kf = ((1 / S - 1 / p) / (1 - 1 / p)) if p > 1 and base else float("nan")
        out.append({"experiment": exp, "model": model, "version": version, "threads": p, "schedule": sched,
                    "trials": n, "runs": len(t), "t_min": tmin, "t_median": tmed, "t_max": tmax,
                    "spread_pct": 100 * (tmax - tmin) / tmin, "speedup": S, "efficiency": E,
                    "karp_flatt": kf, "imbalance_median": statistics.median(x["imbalance"] for x in v),
                    "ns_per_trial": 1e9 * tmin / n})
    with open(os.path.join(RESULTS, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        for o in out:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in o.items()})
    return out


def pick(summary, **kw):
    return sorted([s for s in summary if all(s[k] == v for k, v in kw.items())], key=lambda s: s["threads"])


def label_end(ax, x, y, text, color, dy=0):
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points", va="center", color=INK, fontsize=8.5)


def cores_line(ax):
    ax.axvline(PHYS_CORES, color=INK2, lw=1, ls=":")
    ax.text(PHYS_CORES + 0.15, ax.get_ylim()[1] * 0.97, "6 physical cores", color=INK2, fontsize=8, va="top")


def fig_speedup(summary):
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
    for ax, model, title in zip(axes, ("t20", "option"), ("T20 chase (2 M trials)", "Option price (100 M trials)")):
        ps = np.arange(1, 13)
        ax.plot(ps, ps, color=INK2, lw=1, ls="--")
        ax.text(10.3, 11.4, "ideal", color=INK2, fontsize=8)
        for version, col, name in (("perthread", C["blue"], "generator per thread"),
                                   ("perblock", C["orange"], "generator per block")):
            s = pick(summary, experiment="scaling", model=model, version=version)
            ax.plot([x["threads"] for x in s], [x["speedup"] for x in s], "o-", color=col, label=name,
                    markeredgecolor="white", markeredgewidth=1)
            label_end(ax, s[-1]["threads"], s[-1]["speedup"], f"{s[-1]['speedup']:.1f}x", col,
                      dy=7 if version == "perthread" else -7)
        ax.set_title(title, color=INK, fontsize=10, loc="left")
        ax.set_xlabel("threads p")
        ax.set_xticks([1, 2, 3, 4, 5, 6, 8, 10, 12])
        ax.set_xlim(0.5, 13.3); ax.set_ylim(0, 12.5)
        cores_line(ax)
    axes[0].set_ylabel("speedup vs best sequential")
    axes[0].legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "speedup.png"))
    plt.close(fig)


def fig_efficiency(summary):
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.4))
    series = (("t20", "perthread", C["blue"], "T20, per thread"), ("t20", "perblock", C["orange"], "T20, per block"),
              ("option", "perthread", C["aqua"], "option, per thread"), ("option", "perblock", C["violet"], "option, per block"))
    for model, version, col, name in series:
        s = pick(summary, experiment="scaling", model=model, version=version)
        axes[0].plot([x["threads"] for x in s], [x["efficiency"] for x in s], "o-", color=col, label=name,
                     markeredgecolor="white", markeredgewidth=1)
        s2 = [x for x in s if x["threads"] > 1]
        axes[1].plot([x["threads"] for x in s2], [x["karp_flatt"] for x in s2], "o-", color=col, label=name,
                     markeredgecolor="white", markeredgewidth=1)
    axes[0].set_ylabel("efficiency  S / p"); axes[0].set_ylim(0, 1.15)
    axes[1].set_ylabel("Karp–Flatt serial fraction e")
    for ax in axes:
        ax.set_xlabel("threads p"); ax.set_xticks([1, 2, 3, 4, 5, 6, 8, 10, 12]); cores_line(ax)
    axes[0].legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "efficiency_karpflatt.png"))
    plt.close(fig)


def fig_shared(summary):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    seq = pick(summary, experiment="shared", model="t20", version="seq")[0]
    series = (("perthread", C["blue"], "generator per thread"), ("shared_atomic", C["orange"], "shared, atomic counter"),
              ("shared_crit", C["red"], "shared, omp critical"), ("shared_rand", C["violet"], "C library rand()"))
    for version, col, name in series:
        s = pick(summary, experiment="shared", model="t20", version=version)
        y = [x["t_min"] for x in s]
        ax.plot([x["threads"] for x in s], y, "o-", color=col, markeredgecolor="white", markeredgewidth=1)
        label_end(ax, s[-1]["threads"], y[-1], name, col)
    ax.axhline(seq["t_min"], color=INK2, lw=1, ls="--")
    ax.text(9, seq["t_min"] * 1.07, f"sequential {seq['t_min']:.2f} s", color=INK2, fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("threads p"); ax.set_ylabel("time for 200 k chases (s, log scale)")
    ax.set_xticks([1, 2, 4, 6, 8, 12]); ax.set_xlim(0.5, 17.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "shared_generators.png"))
    plt.close(fig)


def fig_schedule(summary):
    s = [x for x in summary if x["experiment"] == "schedule"]
    scheds = ["static", "static:1", "dynamic:1", "dynamic:64", "dynamic:4096", "guided"]
    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    w = 0.38
    for i, (p, col) in enumerate(((6, C["blue"]), (12, C["orange"]))):
        vals = [next(x["t_min"] for x in s if x["schedule"] == sc and x["threads"] == p) for sc in scheds]
        xs = np.arange(len(scheds)) + (i - 0.5) * (w + 0.02)
        ax.bar(xs, vals, width=w, color=col, label=f"{p} threads", zorder=3)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.01, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(np.arange(len(scheds))); ax.set_xticklabels(scheds)
    ax.set_ylabel("time (s), 2 M chases"); ax.grid(axis="x", visible=False)
    ax.set_ylim(0, max(x["t_min"] for x in s) * 1.3)
    ax.legend(loc="upper right", ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "schedules.png"))
    plt.close(fig)


def concurrent(rows):
    """Compare OpenMP speedup with what k independent processes achieve, per repeat."""
    # bench.py writes, for each (model, k, repeat): one seq row, k copy rows, one par row.
    table = []
    ordered = [r for r in rows if r["experiment"] == "concurrent"]
    i = 0
    groups = defaultdict(list)
    while i < len(ordered):
        s = ordered[i]; assert s["version"] == "seq"
        j = i + 1
        copies = []
        while ordered[j]["version"] == "seq_copies":
            copies.append(ordered[j]["time_s"]); j += 1
        par = ordered[j]
        k = par["threads"]
        groups[(par["model"], k)].append({"seq": s["time_s"], "copy_mean": statistics.mean(copies),
                                          "copy_max": max(copies), "par": par["time_s"], "imb": par["imbalance"]})
        i = j + 1
    for (model, k), v in sorted(groups.items()):
        hw = statistics.median(k * x["seq"] / x["copy_max"] for x in v)
        hw_mean = statistics.median(k * x["seq"] / x["copy_mean"] for x in v)
        omp = statistics.median(x["seq"] / x["par"] for x in v)
        table.append({"model": model, "k": k, "repeats": len(v), "seq_median_s": statistics.median(x["seq"] for x in v),
                      "copy_slowdown": statistics.median(x["copy_mean"] / x["seq"] for x in v),
                      "hw_speedup_max": hw, "hw_speedup_mean": hw_mean, "omp_speedup": omp,
                      "omp_over_hw": omp / hw, "omp_imbalance": statistics.median(x["imb"] for x in v)})
    if not table:
        return
    with open(os.path.join(RESULTS, "concurrent_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        w.writeheader()
        for t in table:
            w.writerow({kk: (f"{vv:.4g}" if isinstance(vv, float) else vv) for kk, vv in t.items()})

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
    for ax, model, title in zip(axes, ("t20", "option"), ("T20 chase", "Option price")):
        t = [x for x in table if x["model"] == model]
        ks = [x["k"] for x in t]
        ax.plot([1, 12], [1, 12], color=INK2, lw=1, ls="--")
        ax.text(10.3, 11.4, "ideal", color=INK2, fontsize=8)
        for key, col, name in (("hw_speedup_max", C["green"], "k independent processes"),
                               ("omp_speedup", C["blue"], "OpenMP, k threads")):
            y = [x[key] for x in t]
            ax.plot(ks, y, "o-", color=col, label=name, markeredgecolor="white", markeredgewidth=1)
            label_end(ax, ks[-1], y[-1], f"{y[-1]:.1f}x", col, dy=7 if key == "hw_speedup_max" else -7)
        ax.set_title(title, color=INK, fontsize=10, loc="left")
        ax.set_xlabel("k (processes or threads)"); ax.set_xticks([1, 2, 4, 6, 8, 10, 12])
        ax.set_xlim(0.5, 13.3); ax.set_ylim(0, 12.5)
        cores_line(ax)
    axes[0].set_ylabel("speedup / throughput vs 1 process")
    axes[0].legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "concurrent.png"))
    plt.close(fig)


def accuracy():
    path = os.path.join(RESULTS, "accuracy.csv")
    if not os.path.exists(path):
        return
    with open(path) as f:
        rows = list(csv.DictReader(f))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["model"], int(r["trials"]))].append(r)
    table = []
    for (model, n), v in sorted(groups.items()):
        errs = [float(r["estimate"]) - float(r["truth"]) for r in v]
        rms = math.sqrt(sum(e * e for e in errs) / len(errs))
        mean_se = statistics.mean(float(r["stderr"]) for r in v)
        inside = sum(abs(e) < 2 * float(r["stderr"]) for e, r in zip(errs, v)) / len(v)
        table.append({"model": model, "trials": n, "seeds": len(v), "rms_error": rms, "mean_reported_se": mean_se,
                      "frac_within_2se": inside, "mean_time_s": statistics.mean(float(r["time_s"]) for r in v)})
    with open(os.path.join(RESULTS, "accuracy_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        w.writeheader()
        for t in table:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in t.items()})

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6))
    slopes = {}
    for ax, model, col, title in ((axes[0], "t20", C["blue"], "T20 win probability"),
                                  (axes[1], "option", C["aqua"], "Option price")):
        t = [x for x in table if x["model"] == model]
        n = np.array([x["trials"] for x in t], float)
        e = np.array([x["rms_error"] for x in t])
        se = np.array([x["mean_reported_se"] for x in t])
        slope = np.polyfit(np.log10(n), np.log10(e), 1)[0]
        slopes[model] = slope
        ax.loglog(n, se, color=INK2, lw=1, ls="--")
        ax.loglog(n, e, "o-", color=col, markeredgecolor="white", markeredgewidth=1)
        ax.annotate("reported standard error", (n[1], se[1]), xytext=(4, 10), textcoords="offset points",
                    color=INK2, fontsize=8)
        ax.text(0.97, 0.97, f"RMS error over 20 seeds (line)\nfitted slope {slope:.2f}, theory −0.5", transform=ax.transAxes,
                color=INK, fontsize=8, ha="right", va="top")
        ax.set_title(title, color=INK, fontsize=10, loc="left")
        ax.set_xlabel("number of trials N")
    axes[0].set_ylabel("error vs reference")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "accuracy.png"))
    plt.close(fig)
    with open(os.path.join(RESULTS, "accuracy_summary.csv"), "a") as f:
        f.write(f"# fitted log-log slope: t20 {slopes['t20']:.3f}, option {slopes['option']:.3f}\n")


def main():
    os.makedirs(FIG, exist_ok=True)
    rows = load_raw()
    summary = summarise(rows)
    concurrent(rows)
    exps = {s["experiment"] for s in summary}
    if "scaling" in exps:
        fig_speedup(summary); fig_efficiency(summary)
    if "shared" in exps:
        fig_shared(summary)
    if "schedule" in exps:
        fig_schedule(summary)
    accuracy()
    print("wrote results/summary.csv and figures/")


if __name__ == "__main__":
    main()
