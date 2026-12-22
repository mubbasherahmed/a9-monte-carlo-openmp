// mc_seq.cpp - best sequential baseline. Compiled WITHOUT -fopenmp.
//
//   mc_seq model=t20 trials=1e7 seed=2026
//   mc_seq model=t20 trials=1e7 blockseed=1   (same streams as version=perblock)
//
// Speedups in the report are measured against this program, not against the
// parallel program run with one thread.
#include <chrono>

#include "common.hpp"
#include "rng.hpp"

template <class TrialFn>
static Acc run_single_stream(long long n, uint64_t seed, TrialFn trial) {
    Xoshiro256ss g(seed);
    Acc acc;
    for (long long i = 0; i < n; ++i) {
        const double x = trial(g);
        acc.sum += x;
        acc.sumsq += x * x;
    }
    return acc;
}

// Same block decomposition as the parallel "perblock" version: block b uses a
// generator seeded from (seed, b), and block results are added in block order.
// This gives a bit-for-bit reference for that version.
template <class TrialFn>
static Acc run_blocks(long long n, uint64_t seed, TrialFn trial) {
    const long long nblocks = (n + BLOCK - 1) / BLOCK;
    Acc acc;
    for (long long b = 0; b < nblocks; ++b) {
        Xoshiro256ss g(splitmix64_at(seed, (uint64_t)b));
        const long long lo = b * BLOCK, hi = (lo + BLOCK < n) ? lo + BLOCK : n;
        Acc blk;
        for (long long i = lo; i < hi; ++i) {
            const double x = trial(g);
            blk.sum += x;
            blk.sumsq += x * x;
        }
        acc.sum += blk.sum;
        acc.sumsq += blk.sumsq;
    }
    return acc;
}

// `mc_seq stats N`: work per T20 trial (deliveries bowled), untimed. Used in the
// report to explain load balance and to convert times into ns per random number.
static int work_stats(long long n) {
    const T20Params tp;
    Xoshiro256ss g(2026);
    double s = 0, s2 = 0;
    long long mn = 1LL << 40, mx = 0;
    for (long long i = 0; i < n; ++i) {
        long long d = 0;
        t20_trial(g, tp, &d);
        s += d; s2 += (double)d * d;
        mn = d < mn ? d : mn; mx = d > mx ? d : mx;
    }
    const double mean = s / n;
    std::printf("deliveries per chase: mean %.2f  sd %.2f  min %lld  max %lld  (%lld chases)\n", mean,
                std::sqrt(s2 / n - mean * mean), mn, mx, n);
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && std::strcmp(argv[1], "stats") == 0) return work_stats(std::atoll(argv[2]));
    Args a = parse_args(argc, argv);
    a.schedule = "-";
    const T20Params tp;
    const OptionParams op;

    auto t20 = [&](Xoshiro256ss &g) { return (double)t20_trial(g, tp); };
    auto opt = [&](Xoshiro256ss &g) { return option_trial(g, op); };

    const auto t0 = std::chrono::steady_clock::now();
    Acc acc;
    if (a.model == "t20")
        acc = a.blockseed ? run_blocks(a.trials, a.seed, t20) : run_single_stream(a.trials, a.seed, t20);
    else
        acc = a.blockseed ? run_blocks(a.trials, a.seed, opt) : run_single_stream(a.trials, a.seed, opt);
    const auto t1 = std::chrono::steady_clock::now();

    const double secs = std::chrono::duration<double>(t1 - t0).count();
    print_result(a, a.blockseed ? "seq_block" : "seq", 1, acc, secs, 1.0);
    return 0;
}
