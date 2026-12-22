# A9 — Parallel Monte Carlo Simulation: T20 Chase and Option Pricing with OpenMP

**CSC-407 Parallel & Distributed Computing · Fall 2026 · Beaconhouse National University**

**Track A (Shared memory, OpenMP) · Level: Starter**

| Team member | Roll no. | Main responsibility |
|---|---|---|
| *Member 1* | *—* | Models (T20, option), sequential baseline, correctness checks |
| *Member 2* | *—* | OpenMP versions, random-number generators, schedules |
| *Member 3* | *—* | Benchmark scripts, measurement, charts, analysis |

## 1. Problem

A Monte Carlo method estimates a quantity by running many random experiments and averaging the results. The error falls as 1/√N, so a result that is 10 times more accurate needs 100 times more trials, which is why these programs are a natural target for parallel computing.

We built two Monte Carlo models:

- **T20 chase.** The chasing side needs **166 runs off 120 balls with 10 wickets**. Each chase is simulated ball by ball. A delivery is a dot, 1, 2, 3, 4, 6, a wicket or a wide (one run, ball bowled again). Outcome probabilities depend on the phase of the innings (powerplay overs 1–6, middle overs 7–15, death overs 16–20) and on wickets lost (a weaker "tail" table from 7 wickets down). These figures are in the range of men's T20 averages, about 7–9 runs per over. The output is the **probability that the chasing side wins**.
- **European call option.** The final stock price is simulated as S_T = S₀·exp((r − σ²/2)T + σ√T·Z) with Z ~ N(0,1), using S₀ = 100, K = 105, r = 5 %, σ = 20 %, T = 1 year. The price is the discounted average payoff e^(−rT)·E[max(S_T − K, 0)]. Its exact value from the Black–Scholes formula is **8.021352**, which gives an analytic correctness check.

Every trial is independent of every other trial, so the work divides perfectly. The real parallel question, and the one the catalogue asks us to measure, is **where each thread gets its random numbers from**. A random number generator holds *state*: every call reads and updates it. If threads share one generator, they share that state.

**Results in one paragraph.** With a separate generator per thread, the simulator reaches a speedup of **7.9× on 12 threads** (T20) and 7.4× (option) against the best sequential program. With one shared generator protected by `omp critical`, the program becomes **4.6× slower than sequential** on 12 threads. The C library `rand()` looks fast on Windows but gives statistically wrong answers. We show that the gap between our speedup and the ideal 12× is caused by the hardware, not by OpenMP: 12 completely independent processes reach only 7.8× throughput.

## 2. Sequential baseline

`mc_seq` is a separate program compiled **without** `-fopenmp` (`g++ -O2`). It uses one xoshiro256\*\* generator and a plain loop over trials. All speedups are measured against the **minimum of its 5 timed runs**, never against the parallel program at p = 1. In our runs the OpenMP program at p = 1 differs from `mc_seq` by 2–4 % in either direction (Table 2), so the choice of baseline changes the reported speedups by that much.

**Generator choice.** We use **xoshiro256\*\*** (Blackman & Vigna). It is about 1 ns per number, has a 256-bit state and a period of 2²⁵⁶ − 1, and passes standard statistical test suites. It also has a `jump()` function that moves the state forward by 2¹²⁸ steps. This gives non-overlapping sub-streams for threads, which `std::mt19937` cannot do cheaply. Using the fastest sensible generator in the baseline also matters: a slow sequential baseline makes speedups look better than they are.

**Problem sizes** (chosen so the sequential version runs for a few seconds, as the catalogue requires):

| Model | Trials | Random numbers | Sequential time (min of 5) |
|---|---|---|---|
| T20 chase | 2,000,000 | 2.38 × 10⁸ (119.06 deliveries per chase on average) | 2.91 s |
| Option | 100,000,000 | 2.0 × 10⁸ (2 per trial, Box–Muller) | 4.15 s |

A T20 chase costs about 1.46 µs, or about 12 ns per delivery. The work per chase varies: a chase lasts 119.1 deliveries on average (s.d. 7.3, min 28, max 135), because it ends early when the target is reached or the side is bowled out.

## 3. Design

### 3.1 Decomposition and task graph

The task graph is N independent trial tasks feeding one reduction (sum of results and sum of squares, for the estimate and its standard error).

- T₁ (total work) = N × t_trial ≈ 2 × 10⁶ × 1.46 µs ≈ 2.9 s for T20.
- T∞ (critical path) = one trial + a reduction of depth ⌈log₂ p⌉ ≈ 1.5 µs + a few µs.
- **T₁/T∞ ≈ 10⁶**, far above 12, so the algorithm itself does not limit speedup. Any loss we measure has to come from the implementation or the hardware.

The only serial work is the merge of p partial sums (p critical sections, a few µs) and, for one version, adding about 245 block results in order. This is less than 10⁻⁵ of the run time, so **Amdahl's law predicts a speedup of about 12 on 12 threads**. Section 7 explains why we measure less.

### 3.2 Five ways to supply random numbers

| Version | Where random numbers come from | What we expect |
|---|---|---|
| `perthread` | One xoshiro256\*\* per thread. Thread t's generator is the seed stream jumped t × 2¹²⁸ steps. | Near-linear speedup; answer changes slightly with p (different streams). |
| `perblock` | Trials are grouped into blocks of 8192. Block b uses its own generator, seeded with SplitMix64(seed, b), and block results are added in block order. | Same speed, and **bit-identical results for every p and every schedule**. |
| `shared_crit` | One global generator; every call is inside `#pragma omp critical`. | Correct but serialised: every number needs the lock. |
| `shared_atomic` | One global counter. Each call does an atomic `fetch_add` and hashes the counter with SplitMix64. Lock-free. | No lock, but every call still writes the same cache line. |
| `shared_rand` | C library `rand()`, seeded once with `srand(seed)` in the main thread. | Depends on the C library (see 3.3). |

**Granularity.** In `perthread`, the loop over trials is split by `schedule(runtime)`, so the schedule is chosen on the command line. In `perblock` the unit of work is one block of 8192 trials (about 12 ms for T20). That makes 245 blocks for 2 M chases, or about 20 per thread at p = 12: enough to balance load while keeping the cost of reseeding a generator (about 10 ns per block) negligible.

**Why bother with `perblock`?** With a generator per thread, the answer depends on how many threads ran, so you can only check it statistically. Giving the random stream to the *work* (the block) rather than the *worker* (the thread) makes the parallel answer exactly equal to the sequential `blockseed=1` answer. This is a much stronger correctness test, and it is free: `perblock` is as fast as `perthread` (Figure 1).

### 3.3 The rand() trap

The C standard does not require `rand()` to be thread-safe.

- On Linux, glibc protects one shared `rand()` state with a lock, so it behaves like `shared_crit`.
- On Windows, the Universal C Runtime (UCRT, used by MSYS2's UCRT64 g++) keeps a **separate `rand()` state for each thread**. Each new thread starts from the default seed 1, and `srand()` only seeds the thread that calls it.

So on our machine, threads 1…11 all produce the **same** random sequence and simulate the same chases. The program is fast, but it has far fewer independent trials than it reports. We measure this in Section 5. `RAND_MAX` is also only 32767 on Windows, which gives just 15 bits of randomness per call.

## 4. Implementation

The code is C++17, built with `g++ -O2 -fopenmp` (MSYS2 UCRT64 g++ 13.2.0).

- `src/rng.hpp` — xoshiro256\*\* with `jump()`, and SplitMix64.
- `src/models.hpp` — both models are **templates on the generator type**. The trial code is identical in every version; only the generator changes, so the comparison between versions is fair.
- `src/mc_seq.cpp` — sequential baseline (no OpenMP).
- `src/mc_par.cpp` — the five parallel versions.

The core of the `perthread` version:

```
#pragma omp parallel num_threads(p)
{
    Xoshiro256ss g(seed);                         // private generator
    for (int j = 0; j < omp_get_thread_num(); ++j) g.jump();
    Acc local;                                    // private partial sums
    #pragma omp for schedule(runtime) nowait
    for (long long i = 0; i < n; ++i) {
        double x = t20_trial(g, params);          // 1 = win, 0 = loss
        local.sum += x;  local.sumsq += x * x;
    }
    #pragma omp critical(merge)                   // p merges in total
    { total.sum += local.sum;  total.sumsq += local.sumsq; }
}
```

Implementation choices that matter for correct measurement:

- **No data races.** All per-trial state is private. The only shared writes are the p merges, which are inside a critical section, and one busy-time entry per thread in an array padded to 64 bytes (`alignas(64)`) to avoid false sharing.
- **Thread-pool start-up is not timed.** An empty `parallel` region runs before the timer, because the sequential program has no such cost.
- **Timer.** We use `std::chrono::steady_clock` (QueryPerformanceCounter). `omp_get_wtime()` in MinGW has only millisecond resolution, which we noticed in our first runs (times such as 0.066000 s).
- **Load-imbalance metric.** Each thread records its own busy time, and the program prints max ÷ min.
- **A bug we found and fixed.** Our first output put the schedule (for example `guided,4`) inside a comma-separated line, which shifted the columns. The correctness checker caught it immediately, because the parsed "estimate" was 2026, the seed. Schedules are now written as `guided:4`.

**Measurement procedure** (`scripts/bench.py`): one warm-up run, which is recorded but not used, then **5 timed runs** for every configuration. All runs are written to `results/raw_timings.csv`, and we report the **minimum** time plus the spread (max − min)/min. Thread counts were p = 1, 2, 3, 4, 5, 6, 8, 10, 12. The machine was an AMD Ryzen 5 7535HS (6 cores, 12 hardware threads with SMT) on Windows 11, running on mains power, with no other heavy programs open.

## 5. Correctness

`scripts/check.py` runs four groups of checks, and **all 59 counted checks pass** (`results/correctness.txt`).

1. **Bit-exact (36 checks).** `perblock` gives exactly the same 12-digit estimate as `mc_seq blockseed=1` for p ∈ {1, 2, 4, 6, 8, 12} × {static, dynamic, guided:4} × {T20, option}.
2. **Statistical (16 checks).** Every version agrees with an independent sequential run within 3 combined standard errors: |a − b| < 3·√(SE_a² + SE_b²).
3. **Analytic (3 checks).** With 10⁸ trials, the option price is within 3 SE of Black–Scholes: sequential 8.02263 (z = +0.97), perthread 8.01925 (z = −1.59), perblock 8.02161 (z = +0.20). The SE is 0.00132 and the exact value is 8.02135.
4. **Independence of the random streams (4 checks + 1 demonstration).** We ran T20 with 12 threads and 200 k chases for 30 different seeds, then divided the standard deviation of the 30 estimates by the reported standard error. If the trials are truly independent, this ratio is about 1.

| Version | stdev of 30 estimates ÷ reported SE | Verdict |
|---|---|---|
| perthread | 0.91 | correct |
| perblock | 1.08 | correct |
| shared_atomic | 0.89 | correct |
| shared_crit | 1.10 | correct |
| **shared_rand** | **0.29** | **wrong** |

For `shared_rand`, 0.29 ≈ 1/√12 is exactly what the UCRT explanation predicts. Only thread 0 is seeded, so only 1/12 of the trials change when the seed changes. Changing the seed from 1 to 999 moved the 12-thread estimate by only 0.00014, a tenth of one standard error. The `rand()` version passes the simple "close to the sequential answer" check at p = 2 but **fails it at p = 12** for the option model (difference 0.043 > 3 SE = 0.040). **A plain comparison with the sequential result is not enough to catch a broken generator; you have to check the spread across seeds.**

The T20 answer itself, from 2 × 10⁸ chases: **P(win) = 0.36185 ± 0.00003**. With our ball-by-ball model, a side chasing 166 wins about 36 % of the time.

## 6. Results

### 6.1 Speedup with a private generator

![Figure 1 — Speedup against the best sequential program. Points are the minimum of 5 runs.](../figures/speedup.png)

| p | T20 perthread S | T20 E | T20 Karp–Flatt e | Option perthread S | Option E | Option e |
|---|---|---|---|---|---|---|
| 1 | 0.98 | 0.98 | — | 1.03 | 1.03 | — |
| 2 | 1.75 | 0.88 | 0.141 | 1.78 | 0.89 | 0.126 |
| 4 | 3.26 | 0.82 | 0.075 | 3.26 | 0.81 | 0.076 |
| 6 | 4.85 | 0.81 | 0.047 | 4.75 | 0.79 | 0.052 |
| 8 | 6.48 | 0.81 | 0.034 | 6.40 | 0.80 | 0.036 |
| 10 | 7.40 | 0.74 | 0.039 | 7.56 | 0.76 | 0.036 |
| 12 | **7.89** | 0.66 | 0.047 | **7.36** | 0.61 | 0.057 |

*Table 2. S = speedup, E = efficiency S/p, e = Karp–Flatt serial fraction (1/S − 1/p)/(1 − 1/p). The spread between the 5 repeats was 1–10 % for most points and up to 15 % at p = 12. perblock is within a few percent of perthread everywhere: 7.75× (T20) and 7.49× (option) at p = 12.*

![Figure 2 — Efficiency (left) and Karp–Flatt serial fraction (right).](../figures/efficiency_karpflatt.png)

### 6.2 Cost of a shared generator

![Figure 3 — Time for 200 k T20 chases (2.38 × 10⁷ random numbers), log scale. Dashed line: sequential program.](../figures/shared_generators.png)

| Version | p = 1 | p = 2 | p = 6 | p = 12 | Speedup at 12 | Time per random number at 12 |
|---|---|---|---|---|---|---|
| sequential | 0.279 s | | | | 1.00 | 11.7 ns |
| perthread | 0.284 s | 0.160 s | 0.062 s | 0.041 s | **6.74×** | 1.7 ns |
| shared_atomic | 0.468 s | 0.390 s | 0.436 s | 0.390 s | 0.72× | 16.4 ns |
| shared_crit | 0.403 s | 0.908 s | 1.146 s | 1.297 s | **0.22×** | 54.5 ns |
| shared_rand | 0.527 s | 0.326 s | 0.118 s | 0.078 s | 3.60× (wrong answers) | 3.3 ns |

### 6.3 Loop schedules

![Figure 4 — T20, perthread, 2 M chases, for six loop schedules at 6 and 12 threads (minimum of 5 runs).](../figures/schedules.png)

### 6.4 Accuracy against number of trials

![Figure 5 — RMS error over 20 seeds against N (log–log). Dashed line: the standard error the program reports.](../figures/accuracy.png)

The fitted slopes are **−0.506 (T20)** and **−0.491 (option)**; the theory says −0.5. The error the program reports matches the error actually measured: 85–100 % of the runs at each N fall within 2 SE of the reference, against 95 % expected.

### 6.5 What the hardware allows

To separate OpenMP costs from hardware limits, we ran **k copies of the sequential program at the same time**. Each copy does the full problem and shares nothing with the others. The total throughput k·t_seq/max(t_copy) is the best any k-way split of the work could reach on this machine. Each repeat ran the single sequential program, the k copies, and the OpenMP program with k threads back to back, so all three saw the same machine state.

![Figure 6 — OpenMP speedup against the throughput of k independent processes.](../figures/concurrent.png)

| k | T20: slowdown of each copy | T20: processes | T20: OpenMP | Option: slowdown of each copy | Option: processes | Option: OpenMP |
|---|---|---|---|---|---|---|
| 2 | 1.06 | 1.89 | 1.85 | 1.10 | 1.81 | 1.81 |
| 4 | 1.08 | 3.70 | 3.63 | 1.16 | 3.44 | 3.41 |
| 6 | 1.14 | 5.24 | 5.16 | 1.24 | 4.81 | 4.87 |
| 8 | 1.19 | 6.70 | 6.53 | 1.29 | 6.17 | 6.07 |
| 10 | 1.26 | 7.85 | 7.64 | 1.43 | 6.97 | 6.79 |
| 12 | 1.42 | 7.82 | 7.28 | 1.62 | 6.85 | 6.51 |

## 7. Analysis

### 7.1 Why speedup is 7.9 and not 12

Amdahl's law with a serial fraction below 10⁻⁵ predicts about 12×, but we measure 7.9×. Karp–Flatt gives an apparent serial fraction of 0.03–0.14 (Figure 2), thousands of times larger than the real serial work. So the Karp–Flatt value is not measuring serial code. It is absorbing *some other* loss that grows with p. The independent-process experiment (Section 6.5) shows what that loss is.

**1. The clock slows as more cores work.** Two independent copies of the sequential program each already run 6–10 % slower than one, and six copies run 14–24 % slower, even though they share nothing. A laptop processor runs one busy core at a high boost clock (up to 4.55 GHz in AMD's specification for this chip) and lowers the clock as more cores become active, to stay within its power and heat limits. This is why efficiency drops to 0.88 already at p = 2 and why Karp–Flatt is highest at p = 2: the second core costs the largest share of boost. Our code is not at fault here: OpenMP gets **97–101 %** of the independent-process throughput for every k ≤ 10 (the OpenMP-to-process ratio, 0.97–1.01).

**2. Six cores, twelve hardware threads.** Above p = 6, two threads share one physical core (SMT). They share its arithmetic units, so a second thread on a core adds much less than a full core. The two models gain differently from SMT: going from 6 to 12 independent processes adds 49 % throughput for T20 but only 42 % for the option model. The T20 loop is branchy (a table search and the loop exit depend on random numbers), so the core often stalls on mispredicted branches, and the sibling thread can use those idle cycles. The option model spends its time in `log`, `exp`, `cos` and `sqrt`, which keep the floating-point units busy, so there are fewer idle cycles to share.

**3. At p = 12 the OS needs a core too.** At p = 12, OpenMP falls further behind the independent processes (0.93–0.95), and load imbalance rises from about 1.02 to 1.2 (max ÷ min busy time). With all 12 hardware threads busy, any background Windows activity has to take time from one of our threads. Independent processes don't wait for each other, but OpenMP waits for the slowest thread at the end of the loop. This is also why p = 10 is as fast as or faster than p = 12 in Table 2 and Figure 1.

In short, the measured gap is explained by (1) about 20 % clock loss at full load, (2) SMT giving well under 2× beyond 6 cores, and (3) a small loss at p = 12 from synchronising with the slowest thread. Memory is not a factor: each thread's working set is a 32-byte generator and a few cached tables, all inside L1.

### 7.2 Why a shared generator destroys speedup

Every random number from a shared generator requires *exclusive* access to its state. Whatever the trial does in parallel, the generator calls form a serial chain. This puts a hard ceiling on speedup, and moving the state's cache line between cores makes each step of the chain slower.

- **`shared_crit`** costs 5 ns per call with one thread (lock and unlock without contention). With two or more threads, the lock and the generator state have to move between cores on every call, so one number takes about **54 ns at p = 12**: 4.6× slower than the whole sequential trial loop. Adding threads makes the program *slower*: Karp–Flatt gives e ≈ 4–5, a value above 1 that means "parallel overhead larger than the work".
- **`shared_atomic`** removes the lock, but `fetch_add` still needs exclusive ownership of one cache line. Its time stays flat at about 16 ns per number for any p: the atomic operations serialise in the hardware instead of in a lock. **Lock-free is not the same as contention-free.**
- **`perthread`** has no shared state, so it costs 1.7 ns per number at p = 12, **31× better than `shared_crit`**.

The lesson goes beyond Monte Carlo: any hidden shared state on the hot path (a generator, a counter, a memory allocator) sets an upper bound on speedup. The only real fix is to give each thread its own copy.

### 7.3 Load balancing: why static wins here

The work per trial varies, but over thousands of chases per thread these differences average out. A thread doing 166 k chases varies in total work by about 7.3/(119·√166 000) ≈ 0.015 %. So the load is balanced before any scheduling, and the cheapest schedule wins:

- `static` (0.611 s / 0.367 s at 6 / 12 threads) is the fastest or within noise of the fastest.
- `dynamic:1` hands out one chase at a time. That is 2 million atomic updates of a shared loop counter, the same contention seen in 7.2, and it is **17 % slower at 6 threads and 51 % slower at 12**.
- Chunks of 64 or 4096 bring dynamic scheduling back level with `static`, because the overhead is spread over many trials.
- `guided` was 19 % slower at 12 threads, but its repeat spread (26 %) is large enough that we do not treat this as a real difference.

A schedule only needs to fix imbalance that exists; when there is none, the plainest schedule is best.

### 7.4 What parallelism buys in accuracy

Monte Carlo error is ∝ 1/√N (Figure 5). In a fixed time budget, 12 threads run 7.9× more chases, so the error shrinks by √7.9 ≈ **2.8×**. Equivalently, the sequential program would need 7.9× longer to match it. This is Gustafson's view of the same speedup: grow the problem to use the extra threads instead of finishing the same problem sooner. For Monte Carlo, the extra trials translate directly into accuracy.

## 8. Limitations

- **One machine, and its speed varies over time.** The same sequential run took 2.91 s during the scaling experiment and 2.55 s an hour later (option: 4.15 s and 3.54 s), probably because of heat and power-management state. We handled this by giving every experiment its own sequential baseline and by interleaving runs in the hardware-limit experiment, but absolute speedups shift by about ±8 % between sessions (for example 4.85× vs 5.16× at p = 6). We could not fix the clock speed or pin threads to cores on Windows.
- **Windows only.** We had no Linux/WSL distribution to measure glibc's locked `rand()`. Our `shared_crit` version shows the same behaviour in a portable way.
- **The T20 model is a teaching model.** Its ball probabilities are typical averages, not fitted to real match data. The model has no batter or bowler identities and no reaction to the required run rate. The parallel design does not depend on any of this.
- The option model has an exact formula and does not need Monte Carlo; we use it because it gives an exact reference.

## 9. How to reproduce

```
mingw32-make                      # builds bin/mc_seq and bin/mc_par
python scripts/check.py           # correctness  -> results/correctness.txt
python scripts/bench.py           # timings      -> results/raw_timings.csv  (~25 min)
python scripts/analyze.py         # tables, Karp-Flatt, figures
```

All raw timings, including warm-up runs (repeat = 0), are in `results/raw_timings.csv`. An earlier version of the hardware-limit experiment, which did not interleave its runs and so suffered from the clock changes described above, is kept in `results/discarded_concurrent_v1.csv` for transparency.
