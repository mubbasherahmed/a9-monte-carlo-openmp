"""Benchmark driver. Every timing in the report comes from this script.

For every configuration: 1 warm-up run (recorded with repeat=0, not used) then
REPEATS timed runs. Everything is appended to results/raw_timings.csv, one row
per run. Accuracy experiments go to results/accuracy.csv.

    python scripts/bench.py             # all experiments
    python scripts/bench.py scaling     # one experiment: scaling | shared | schedule | concurrent | accuracy

If the course harness (labs/ch13/benchmark_harness.py) is used instead, point
it at the same commands; the RESULT line format is described in the README.
"""
import csv
import os
import platform
import sys
import time

from common import FIELDS, RESULTS, black_scholes_call, run, run_concurrent

REPEATS = 5
THREADS = [1, 2, 3, 4, 5, 6, 8, 10, 12]

N_T20 = 2_000_000       # ~2.6 s sequential
N_OPTION = 100_000_000  # ~3.5 s sequential
N_SHARED = 200_000      # shared generators are slow: fewer trials

RAW = os.path.join(RESULTS, "raw_timings.csv")
ACC = os.path.join(RESULTS, "accuracy.csv")
RAW_FIELDS = ["experiment", "repeat"] + FIELDS + ["timestamp"]


def record(writer, f, experiment, repeat, r):
    row = {"experiment": experiment, "repeat": repeat, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), **r}
    writer.writerow(row)
    f.flush()


def measure(writer, f, experiment, program, **kw):
    for rep in range(REPEATS + 1):  # rep 0 = warm-up
        r = run(program, **kw)
        record(writer, f, experiment, rep, r)
    print(f"  {experiment:9s} {r['model']:6s} {r['version']:13s} p={r['threads']:2d} "
          f"{r['schedule']:12s} n={r['trials']:>11,d} last={r['time_s']:.3f}s", flush=True)


def exp_scaling(w, f):
    for model, n in (("t20", N_T20), ("option", N_OPTION)):
        measure(w, f, "scaling", "seq", model=model, trials=n)
        for version in ("perthread", "perblock"):
            for p in THREADS:
                measure(w, f, "scaling", "par", model=model, version=version, threads=p, trials=n, schedule="static")


def exp_shared(w, f):
    measure(w, f, "shared", "seq", model="t20", trials=N_SHARED)
    for version in ("perthread", "shared_atomic", "shared_crit", "shared_rand"):
        for p in (1, 2, 4, 6, 8, 12):
            measure(w, f, "shared", "par", model="t20", version=version, threads=p, trials=N_SHARED)


def exp_schedule(w, f):
    for sched in ("static", "static:1", "dynamic:1", "dynamic:64", "dynamic:4096", "guided"):
        for p in (6, 12):
            measure(w, f, "schedule", "par", model="t20", version="perthread", threads=p,
                    trials=N_T20, schedule=sched)


def exp_concurrent(w, f):
    """k independent sequential processes at once: the hardware's own scaling limit.

    Each repeat runs, back to back, (a) one sequential process, (b) k sequential
    processes at once, each doing the FULL problem, and (c) the OpenMP program with
    k threads. Interleaving keeps all three under the same clock/thermal state.
    Throughput of (b) = k * n / max(process time): the best any k-way split could do.
    """
    for model, n in (("t20", N_T20), ("option", N_OPTION)):
        for k in (2, 4, 6, 8, 10, 12):
            for rep in range(REPEATS + 1):
                record(w, f, "concurrent", rep, {**run("seq", model=model, trials=n), "threads": 1})
                for r in run_concurrent(k, model=model, trials=n):
                    record(w, f, "concurrent", rep, {**r, "threads": k, "version": "seq_copies"})
                record(w, f, "concurrent", rep,
                       run("par", model=model, version="perthread", threads=k, trials=n, schedule="static"))
            print(f"  concurrent {model:6s} k={k:2d} done", flush=True)


def exp_accuracy(_w, _f):
    """Error vs number of trials, 20 seeds per N (not a timing experiment)."""
    # Reference for the T20 model: one very long run (its SE is ~ 3e-5).
    ref = run("par", model="t20", version="perblock", threads=12, trials=200_000_000, seed=424242)
    truth = {"t20": ref["estimate"], "option": black_scholes_call()}
    print(f"  T20 reference p = {ref['estimate']:.6f} +- {ref['stderr']:.6f}", flush=True)
    sizes = {"t20": [10**k * m for k in range(3, 7) for m in (1, 3)] + [10**7],
             "option": [10**k * m for k in range(3, 8) for m in (1, 3)] + [10**8]}
    new = not os.path.exists(ACC)
    with open(ACC, "a", newline="") as fa:
        wa = csv.DictWriter(fa, fieldnames=["model", "trials", "seed", "estimate", "stderr", "truth", "truth_se", "time_s"])
        if new:
            wa.writeheader()
        for model in ("t20", "option"):
            for n in sizes[model]:
                for s in range(20):
                    r = run("par", model=model, version="perblock", threads=12, trials=n, seed=5000 + s)
                    wa.writerow({"model": model, "trials": n, "seed": r["seed"], "estimate": r["estimate"],
                                 "stderr": r["stderr"], "truth": truth[model],
                                 "truth_se": ref["stderr"] if model == "t20" else 0.0, "time_s": r["time_s"]})
                fa.flush()
                print(f"  accuracy  {model:6s} n={n:>11,d} done", flush=True)


EXPERIMENTS = {"scaling": exp_scaling, "shared": exp_shared, "schedule": exp_schedule,
               "concurrent": exp_concurrent, "accuracy": exp_accuracy}


def main():
    chosen = sys.argv[1:] or list(EXPERIMENTS)
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "machine.txt"), "w") as m:
        m.write(f"platform: {platform.platform()}\nprocessor: {platform.processor()}\n"
                f"logical cpus: {os.cpu_count()}\npython: {platform.python_version()}\n")
    new = not os.path.exists(RAW)
    with open(RAW, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RAW_FIELDS)
        if new:
            w.writeheader()
        for name in chosen:
            print(f"== {name} ==", flush=True)
            EXPERIMENTS[name](w, f)


if __name__ == "__main__":
    main()
