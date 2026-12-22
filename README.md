# A9 — Monte Carlo Simulator: T20 chase and option price (OpenMP)

CSC-407 Parallel & Distributed Computing · Fall 2026 · Track A (shared memory, OpenMP) · Starter

Two Monte Carlo experiments that run millions of independent random trials:

* **T20 chase** — a side needs 166 to win off 120 balls. Every chase is simulated
  ball by ball (dot, 1, 2, 3, 4, 6, wicket, wide) with probabilities that depend on
  the phase of the innings and on wickets lost. Output: win probability.
* **European call option** — 100 M simulated final stock prices under geometric
  Brownian motion. Output: option price, checked against the exact Black–Scholes value.

The parallel question is **where each thread gets its random numbers from**. The
program has five versions:

| version | random numbers come from | expected behaviour |
|---|---|---|
| `perthread` | one xoshiro256** generator per thread (thread *t* = seed stream jumped *t*·2¹²⁸) | near-linear speedup |
| `perblock` | one generator per block of 8192 trials, seeded from (seed, block) | same speed, **bit-identical answer for any thread count** |
| `shared_crit` | one global generator inside `#pragma omp critical` | slows down as threads are added |
| `shared_atomic` | one global atomic counter hashed by SplitMix64 (lock-free) | no lock, but the shared cache line still serialises |
| `shared_rand` | C library `rand()` | on Windows (UCRT) each thread has its *own* hidden state, so threads 1…p−1 replay the same stream: fast but statistically wrong |

## Requirements

* g++ with OpenMP (tested: MSYS2 UCRT64 g++ 13.2.0 on Windows 11; any Linux g++ works)
* Python 3.10+ with `matplotlib` and `numpy` (for the scripts and charts)

## Build

```sh
make                 # Linux / MSYS2 shell
mingw32-make         # Windows PowerShell with C:\msys64\ucrt64\bin on PATH
```

This builds two programs:

* `bin/mc_seq` — the **best sequential baseline**, compiled *without* `-fopenmp`.
  All speedups are measured against this program, never against `mc_par` at p = 1.
* `bin/mc_par` — the OpenMP program (`g++ -O2 -fopenmp`).

Exact compile lines:

```sh
g++ -O2 -std=c++17 -Wall -Wextra          -o bin/mc_seq src/mc_seq.cpp
g++ -O2 -std=c++17 -Wall -Wextra -fopenmp -o bin/mc_par src/mc_par.cpp
```

## Run

Arguments are `key=value`:

```sh
bin/mc_seq model=t20    trials=2e6
bin/mc_seq model=t20    trials=2e6 blockseed=1      # reference for version=perblock
bin/mc_par model=t20    version=perthread threads=12 trials=2e6 schedule=static
bin/mc_par model=option version=perblock  threads=8  trials=1e8 schedule=dynamic:64
```

| key | values | default |
|---|---|---|
| `model` | `t20`, `option` | `t20` |
| `version` | `perthread`, `perblock`, `shared_crit`, `shared_atomic`, `shared_rand` | `perthread` |
| `threads` | 1 … | all cores |
| `trials` | number, `1e7` style allowed | `1e7` |
| `schedule` | `static`, `dynamic`, `guided`, optional `:chunk` | `static` |
| `seed` | integer | `2026` |

Each run prints one line:

```
RESULT,model,version,threads,schedule,trials,seed,estimate,stderr,time_s,imbalance
```

`time_s` covers only the simulation loop (the OpenMP thread pool is started
before the timer). `imbalance` is max ÷ min of the per-thread busy times.

## Reproduce everything

```sh
python scripts/check.py     # correctness  -> results/correctness.txt
python scripts/bench.py     # timings      -> results/raw_timings.csv, results/accuracy.csv  (~25 min)
python scripts/analyze.py   # tables/plots -> results/summary.csv, concurrent_summary.csv, accuracy_summary.csv, figures/*.png
bin/mc_seq stats 2000000    # work per T20 chase (deliveries): mean / sd / min / max
```

`bench.py` does one warm-up run (stored with `repeat=0`, ignored) and **5 timed
repeats** per configuration; `analyze.py` reports the minimum, median, max and
spread, then speedup, efficiency and the Karp–Flatt serial fraction.

Experiments in `bench.py`: `scaling` (p = 1…12, both models), `shared` (the four
random-number sources), `schedule` (six loop schedules), `concurrent` (k copies of
the sequential program at once, interleaved with the OpenMP run: the hardware's own
limit), and `accuracy` (error vs number of trials, 20 seeds each). Close other
programs and keep the laptop on mains power while benchmarking.

> The catalogue asks for numbers to come from `labs/ch13/benchmark_harness.py`.
> That file was not available when this was built, so `scripts/bench.py`
> follows the same rules (warm-up, ≥5 repeats, raw CSV). To use the course harness
> instead, give it the commands above; it only needs the `RESULT` line.

## Correctness checks (`scripts/check.py`)

1. **Bit-exact** — `perblock` equals `mc_seq blockseed=1` exactly, for p = 1, 2, 4, 6, 8, 12 and
   static / dynamic / guided schedules, both models.
2. **Statistical** — every version agrees with the sequential run within 3 combined standard errors.
3. **Analytic** — the option price is within 3 standard errors of Black–Scholes (8.021352).
4. **Stream independence** — over 30 seeds, the spread of the estimates divided by the
   reported standard error must be ≈ 1. `shared_rand` gives 0.29 ≈ 1/√12 on Windows:
   only thread 0 is seeded, the other 11 threads replay the same default stream.

## Layout

```
src/rng.hpp        xoshiro256** (with jump) and SplitMix64
src/models.hpp     T20 chase and option models, Black–Scholes reference
src/common.hpp     argument parsing, result line
src/mc_seq.cpp     sequential baseline (no OpenMP)
src/mc_par.cpp     the five OpenMP versions
scripts/           check.py, bench.py, analyze.py, common.py
results/           raw_timings.csv, summary.csv, accuracy*.csv, correctness.txt, machine.txt
figures/           charts used in the report and slides
report/            report.docx / report.pdf, built from report.md by scripts/md_to_docx.py
slides/            presentation (pptx) and build_slides.js (pptxgenjs) that generates it from results/
```

## Test machine

AMD Ryzen 5 7535HS, 6 cores / 12 hardware threads (SMT), Windows 11, MSYS2 UCRT64 g++ 13.2.0.
