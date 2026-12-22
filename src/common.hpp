// common.hpp - command-line parsing and result printing shared by both programs.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "models.hpp"

// Trials per block in the "per-block seed" version. Each block gets its own
// generator, so the answer does not depend on the number of threads.
static const long long BLOCK = 8192;

struct Args {
    std::string model = "t20";      // t20 | option
    std::string version = "perthread";
    std::string schedule = "static"; // static | dynamic | guided, optional ":chunk"
    long long trials = 10000000;
    int threads = 0;                 // 0 = OpenMP default
    unsigned long long seed = 2026;
    bool blockseed = false;          // sequential only: reproduce per-block streams
};

static inline Args parse_args(int argc, char **argv) {
    Args a;
    for (int i = 1; i < argc; ++i) {
        const char *s = argv[i];
        const char *eq = std::strchr(s, '=');
        if (!eq) { std::fprintf(stderr, "bad argument '%s' (use key=value)\n", s); std::exit(2); }
        std::string k(s, eq - s), v(eq + 1);
        if (k == "model") a.model = v;
        else if (k == "version") a.version = v;
        else if (k == "schedule") a.schedule = v;
        else if (k == "trials") a.trials = (long long)std::atof(v.c_str());  // accepts 1e7
        else if (k == "threads") a.threads = std::atoi(v.c_str());
        else if (k == "seed") a.seed = std::strtoull(v.c_str(), nullptr, 10);
        else if (k == "blockseed") a.blockseed = (v == "1" || v == "true");
        else { std::fprintf(stderr, "unknown key '%s'\n", k.c_str()); std::exit(2); }
    }
    if (a.model != "t20" && a.model != "option") { std::fprintf(stderr, "model must be t20 or option\n"); std::exit(2); }
    return a;
}

// Accumulated result of a batch of trials. For the T20 model `sum` counts wins
// (each trial is 0 or 1, so sumsq == sum); for the option model it is the payoff.
struct Acc {
    double sum = 0.0, sumsq = 0.0;
};

static inline void estimate(const Args &a, const Acc &acc, double &est, double &se) {
    const double n = (double)a.trials;
    const double mean = acc.sum / n;
    const double var = (acc.sumsq - n * mean * mean) / (n - 1.0);
    double scale = 1.0;
    if (a.model == "option") {
        OptionParams p;
        scale = std::exp(-p.r * p.T);
    }
    est = scale * mean;
    se = scale * std::sqrt(var > 0 ? var / n : 0.0);
}

// One CSV line on stdout; the benchmark script parses it.
// model,version,threads,schedule,trials,seed,estimate,stderr,time_s,imbalance
static inline void print_result(const Args &a, const char *version, int threads, const Acc &acc,
                                double seconds, double imbalance) {
    std::string sched = a.schedule;  // "dynamic,64" would break the CSV line
    for (char &ch : sched)
        if (ch == ',') ch = ':';
    double est, se;
    estimate(a, acc, est, se);
    std::printf("RESULT,%s,%s,%d,%s,%lld,%llu,%.12f,%.12f,%.6f,%.4f\n", a.model.c_str(), version, threads,
                sched.c_str(), a.trials, a.seed, est, se, seconds, imbalance);
}
