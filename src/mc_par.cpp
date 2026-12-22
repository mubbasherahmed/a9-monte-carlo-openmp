// mc_par.cpp - OpenMP versions of the Monte Carlo simulator.
//
//   mc_par model=t20 version=perthread threads=8 trials=1e7 schedule=static
//
// version (how threads get their random numbers):
//   shared_crit   one global xoshiro generator, every call inside `omp critical`
//   shared_atomic one global counter (atomic fetch_add) hashed by SplitMix64:
//                 lock-free, but every call still writes the same cache line
//   shared_rand   the C library rand(), seeded once with srand() in main
//   perthread     one xoshiro generator per thread; thread t's stream is the
//                 seed stream jumped t * 2^128 steps (streams never overlap)
//   perblock      trials split into blocks of 8192; block b has its own generator
//                 seeded from (seed, b), so the answer is identical for any
//                 number of threads and any schedule
//
// schedule: static | dynamic | guided, optionally ":chunk" (e.g. dynamic:1000; "," also works).
#include <omp.h>

#include <atomic>
#include <chrono>
#include <cstdlib>
#include <string>
#include <vector>

#include "common.hpp"
#include "rng.hpp"

// ----- generator wrappers: each provides double uniform() ------------------
struct SharedCrit {
    Xoshiro256ss *g;
    inline double uniform() {
        double u;
#pragma omp critical(shared_rng)
        u = g->uniform();
        return u;
    }
};

struct SharedAtomic {
    std::atomic<uint64_t> *counter;
    uint64_t seed;
    inline double uniform() {
        const uint64_t k = counter->fetch_add(1, std::memory_order_relaxed);
        return u64_to_unit(splitmix64_at(seed, k));
    }
};

struct CrtRand {
    inline double uniform() { return std::rand() / (RAND_MAX + 1.0); }
};

// ----- helpers ---------------------------------------------------------------
// steady_clock (QueryPerformanceCounter on Windows): omp_get_wtime in MinGW has
// only millisecond resolution.
static inline double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static void set_schedule(const std::string &s) {
    omp_sched_t kind = omp_sched_static;
    int chunk = 0;  // 0 = implementation default
    std::string name = s;
    const size_t comma = s.find_first_of(",:");
    if (comma != std::string::npos) { name = s.substr(0, comma); chunk = std::atoi(s.c_str() + comma + 1); }
    if (name == "static") kind = omp_sched_static;
    else if (name == "dynamic") kind = omp_sched_dynamic;
    else if (name == "guided") kind = omp_sched_guided;
    else { std::fprintf(stderr, "unknown schedule '%s'\n", s.c_str()); std::exit(2); }
    omp_set_schedule(kind, chunk);
}

struct alignas(64) PaddedDouble { double v = 0.0; };  // one per thread, no false sharing

static double imbalance_of(const std::vector<PaddedDouble> &busy, int p) {
    double mx = 0.0, mn = 1e300;
    for (int t = 0; t < p; ++t) { mx = busy[t].v > mx ? busy[t].v : mx; mn = busy[t].v < mn ? busy[t].v : mn; }
    return mn > 0 ? mx / mn : 0.0;
}

// Loop over all trials; each thread obtains its generator from make_gen(tid).
template <class MakeGen, class TrialFn>
static Acc run_trials(long long n, int p, MakeGen make_gen, TrialFn trial, std::vector<PaddedDouble> &busy) {
    Acc total;
#pragma omp parallel num_threads(p)
    {
        const int tid = omp_get_thread_num();
        auto g = make_gen(tid);
        Acc local;
        const double t0 = now_s();
#pragma omp for schedule(runtime) nowait
        for (long long i = 0; i < n; ++i) {
            const double x = trial(g);
            local.sum += x;
            local.sumsq += x * x;
        }
        busy[tid].v = now_s() - t0;
#pragma omp critical(merge)
        {
            total.sum += local.sum;
            total.sumsq += local.sumsq;
        }
    }
    return total;
}

// Loop over blocks; block b gets a fresh generator. Block results are stored and
// added in block order afterwards, so floating-point sums are bit-identical too.
template <class TrialFn>
static Acc run_blocks(long long n, int p, uint64_t seed, TrialFn trial, std::vector<PaddedDouble> &busy) {
    const long long nblocks = (n + BLOCK - 1) / BLOCK;
    std::vector<Acc> blocks(nblocks);
#pragma omp parallel num_threads(p)
    {
        const int tid = omp_get_thread_num();
        const double t0 = now_s();
#pragma omp for schedule(runtime) nowait
        for (long long b = 0; b < nblocks; ++b) {
            Xoshiro256ss g(splitmix64_at(seed, (uint64_t)b));
            const long long lo = b * BLOCK, hi = (lo + BLOCK < n) ? lo + BLOCK : n;
            Acc blk;
            for (long long i = lo; i < hi; ++i) {
                const double x = trial(g);
                blk.sum += x;
                blk.sumsq += x * x;
            }
            blocks[b] = blk;
        }
        busy[tid].v = now_s() - t0;
    }
    Acc total;
    for (const Acc &b : blocks) { total.sum += b.sum; total.sumsq += b.sumsq; }
    return total;
}

template <class TrialOf>
static Acc dispatch(const Args &a, int p, TrialOf trial_of, std::vector<PaddedDouble> &busy) {
    const long long n = a.trials;
    const uint64_t seed = a.seed;
    const std::string &v = a.version;

    if (v == "perthread") {
        auto make = [&](int tid) {
            Xoshiro256ss g(seed);
            for (int j = 0; j < tid; ++j) g.jump();
            return g;
        };
        return run_trials(n, p, make, trial_of(Xoshiro256ss{}), busy);
    }
    if (v == "perblock") return run_blocks(n, p, seed, trial_of(Xoshiro256ss{}), busy);
    if (v == "shared_crit") {
        static Xoshiro256ss global(1);
        global.reseed(seed);
        auto make = [&](int) { return SharedCrit{&global}; };
        return run_trials(n, p, make, trial_of(SharedCrit{}), busy);
    }
    if (v == "shared_atomic") {
        static std::atomic<uint64_t> counter{0};
        counter.store(0);
        auto make = [&](int) { return SharedAtomic{&counter, seed}; };
        return run_trials(n, p, make, trial_of(SharedAtomic{}), busy);
    }
    if (v == "shared_rand") {
        std::srand((unsigned)seed);  // note: seeds the calling thread's state only on MS CRT
        auto make = [&](int) { return CrtRand{}; };
        return run_trials(n, p, make, trial_of(CrtRand{}), busy);
    }
    std::fprintf(stderr, "unknown version '%s'\n", v.c_str());
    std::exit(2);
}

int main(int argc, char **argv) {
    Args a = parse_args(argc, argv);
    const int p = a.threads > 0 ? a.threads : omp_get_max_threads();
    set_schedule(a.schedule);

    // Start the thread pool before timing, so thread creation is not measured
    // (the sequential baseline has no such cost either).
#pragma omp parallel num_threads(p)
    { (void)omp_get_thread_num(); }

    const T20Params tp;
    const OptionParams op;
    std::vector<PaddedDouble> busy(p);

    // trial_of(G{}) returns a callable taking G& for that generator type.
    auto t20_of = [&](auto proto) {
        using G = decltype(proto);
        return [&tp](G &g) { return (double)t20_trial(g, tp); };
    };
    auto opt_of = [&](auto proto) {
        using G = decltype(proto);
        return [&op](G &g) { return option_trial(g, op); };
    };

    const double t0 = now_s();
    const Acc acc = (a.model == "t20") ? dispatch(a, p, t20_of, busy) : dispatch(a, p, opt_of, busy);
    const double t1 = now_s();

    print_result(a, a.version.c_str(), p, acc, t1 - t0, imbalance_of(busy, p));
    return 0;
}
