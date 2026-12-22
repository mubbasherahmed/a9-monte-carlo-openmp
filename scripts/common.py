"""Helpers shared by the check / benchmark / analysis scripts."""
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = ".exe" if os.name == "nt" else ""
SEQ = os.path.join(ROOT, "bin", "mc_seq" + EXE)
PAR = os.path.join(ROOT, "bin", "mc_par" + EXE)
RESULTS = os.path.join(ROOT, "results")

FIELDS = ["model", "version", "threads", "schedule", "trials", "seed",
          "estimate", "stderr", "time_s", "imbalance"]

# Option parameters (must match src/models.hpp)
S0, K, R, SIGMA, T = 100.0, 105.0, 0.05, 0.20, 1.0


def black_scholes_call(S0=S0, K=K, r=R, sigma=SIGMA, T=T):
    sq = sigma * math.sqrt(T)
    d1 = (math.log(S0 / K) + (r + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    N = lambda x: 0.5 * math.erfc(-x / math.sqrt(2.0))
    return S0 * N(d1) - K * math.exp(-r * T) * N(d2)


def run(program, **kw):
    """Run one program, return the parsed RESULT line as a dict."""
    exe = SEQ if program == "seq" else PAR
    args = [exe] + [f"{k}={v}" for k, v in kw.items()]
    env = dict(os.environ)
    if os.name == "nt":  # make sure the MSYS2 runtime DLLs (libgomp etc.) are found
        env["PATH"] = r"C:\msys64\ucrt64\bin;" + env.get("PATH", "")
    out = subprocess.run(args, capture_output=True, text=True, env=env)
    if out.returncode != 0:
        sys.exit(f"command failed: {' '.join(args)}\n{out.stderr}")
    return parse(out.stdout)


def run_concurrent(k, **kw):
    """Start k copies of the SEQUENTIAL program at once; return k parsed results.
    Nothing is shared between the processes, so any slowdown is the hardware's
    (SMT siblings, lower all-core clock, shared L3 / memory), not OpenMP's."""
    args = [SEQ] + [f"{a}={v}" for a, v in kw.items()]
    env = dict(os.environ)
    if os.name == "nt":
        env["PATH"] = r"C:\msys64\ucrt64\bin;" + env.get("PATH", "")
    procs = [subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
             for _ in range(k)]
    return [parse(p.communicate()[0]) for p in procs]


def parse(stdout):
    line = [l for l in stdout.splitlines() if l.startswith("RESULT,")][-1]
    vals = line.split(",")[1:]
    d = dict(zip(FIELDS, vals))
    for k in ("threads", "trials", "seed"):
        d[k] = int(d[k])
    for k in ("estimate", "stderr", "time_s", "imbalance"):
        d[k] = float(d[k])
    return d
