"""Correctness checks. Writes results/correctness.txt and exits non-zero on failure.

1. Bit-exact: version=perblock must equal the sequential block-seeded reference
   exactly, for every thread count and schedule (both models).
2. Statistical: every parallel version must agree with the sequential baseline
   within 3 combined standard errors: |a - b| < 3 * sqrt(se_a^2 + se_b^2).
3. Analytic: the option price must be within 3 standard errors of Black-Scholes.
4. Stream independence: across 30 seeds, the spread of the estimates must match
   the reported standard error (ratio near 1). A ratio far below 1 means the
   threads are NOT drawing independent random numbers.
"""
import os
import statistics
import sys

from common import RESULTS, black_scholes_call, run

lines, failures = [], 0


def report(ok, msg):
    global failures
    if not ok:
        failures += 1
    lines.append(("PASS " if ok else "FAIL ") + msg)
    print(lines[-1], flush=True)


def note(msg):
    lines.append("     " + msg)
    print(lines[-1], flush=True)


# ---- 1. bit-exact per-block ---------------------------------------------------
lines.append("== 1. Per-block version is bit-identical to the sequential reference ==")
for model, n in (("t20", 400000), ("option", 4000000)):
    ref = run("seq", model=model, trials=n, blockseed=1)
    for p in (1, 2, 4, 6, 8, 12):
        for sched in ("static", "dynamic", "guided:4"):
            r = run("par", model=model, version="perblock", threads=p, trials=n, schedule=sched)
            report(r["estimate"] == ref["estimate"],
                   f"{model:6s} p={p:2d} {sched:9s} {r['estimate']:.12f} vs seq {ref['estimate']:.12f}")

# ---- 2. statistical agreement ---------------------------------------------------
lines.append("")
lines.append("== 2. Every version agrees with the sequential baseline within 3 standard errors ==")
for model, n_fast, n_shared in (("t20", 2000000, 200000), ("option", 20000000, 2000000)):
    for version in ("perthread", "perblock", "shared_atomic", "shared_crit", "shared_rand"):
        n = n_shared if version.startswith("shared") else n_fast
        ref = run("seq", model=model, trials=n, seed=7)
        for p in (2, 12):
            r = run("par", model=model, version=version, threads=p, trials=n, seed=11)
            tol = 3 * (r["stderr"] ** 2 + ref["stderr"] ** 2) ** 0.5
            diff = abs(r["estimate"] - ref["estimate"])
            msg = f"{model:6s} {version:13s} p={p:2d} |diff|={diff:.6f}  3SE={tol:.6f}"
            if version == "shared_rand":  # known-bad on the Windows C runtime: shown, not counted
                lines.append(("ok   " if diff < tol else "BAD  ") + msg + "  (demonstration, not counted)")
                print(lines[-1], flush=True)
            else:
                report(diff < tol, msg)

# ---- 3. option vs Black-Scholes ---------------------------------------------------
lines.append("")
bs = black_scholes_call()
lines.append(f"== 3. Option price vs exact Black-Scholes value {bs:.6f} ==")
for prog, kw in (("seq", {}), ("par", {"version": "perthread", "threads": 12}),
                 ("par", {"version": "perblock", "threads": 12})):
    r = run(prog, model="option", trials=100000000, **kw)
    z = (r["estimate"] - bs) / r["stderr"]
    report(abs(z) < 3, f"{r['version']:10s} {r['estimate']:.6f} +- {r['stderr']:.6f}  (z = {z:+.2f})")

# ---- 4. independence of the random streams ------------------------------------
lines.append("")
lines.append("== 4. Spread over 30 seeds vs reported standard error (t20, p=12, 200k trials) ==")
for version in ("perthread", "perblock", "shared_atomic", "shared_crit", "shared_rand"):
    ests, ses = [], []
    for s in range(1, 31):
        r = run("par", model="t20", version=version, threads=12, trials=200000, seed=1000 + s)
        ests.append(r["estimate"])
        ses.append(r["stderr"])
    ratio = statistics.stdev(ests) / statistics.mean(ses)
    # With 30 samples the ratio of a correct generator lies in ~[0.7, 1.3].
    ok = 0.7 < ratio < 1.3
    if version == "shared_rand":  # known-bad on the Windows C runtime: shown, not counted
        lines.append(("ok   " if ok else "BAD  ") + f"{version:13s} stdev/SE = {ratio:.2f}  (demonstration, not counted)")
        print(lines[-1], flush=True)
    else:
        report(ok, f"{version:13s} stdev/SE = {ratio:.2f}")

# shared_rand: are the threads' streams identical? Thread t > 0 never sees srand().
lines.append("")
lines.append("== 4b. shared_rand: does the seed change the answer? ==")
a = run("par", model="t20", version="shared_rand", threads=12, trials=120000, seed=1)
b = run("par", model="t20", version="shared_rand", threads=12, trials=120000, seed=999)
note(f"seed=1 -> {a['estimate']:.6f}   seed=999 -> {b['estimate']:.6f}   (perthread differs by ~1 SE = {a['stderr']:.6f})")

os.makedirs(RESULTS, exist_ok=True)
with open(os.path.join(RESULTS, "correctness.txt"), "w") as f:
    f.write("\n".join(lines) + f"\n\nfailures: {failures}\n")
print(f"\nfailures: {failures}")
sys.exit(1 if failures else 0)
