// models.hpp - the two Monte Carlo experiments.
//
// Both are templates on the generator type G, which only needs `double uniform()`
// returning a number in [0, 1). The same trial code is therefore used by the
// sequential baseline and by every parallel variant; only the generator changes.
#pragma once
#include <cmath>
#include <cstdint>

// ---------------------------------------------------------------------------
// Model 1: T20 run chase, simulated ball by ball.
// ---------------------------------------------------------------------------
// Outcomes of one delivery.
enum Outcome { DOT = 0, ONE, TWO, THREE, FOUR, SIX, WICKET, WIDE, NUM_OUTCOMES };

static const int OUTCOME_RUNS[NUM_OUTCOMES] = {0, 1, 2, 3, 4, 6, 0, 1};

// Probability of each outcome, by phase of the innings. Values are rounded
// figures in the range of men's T20 averages (powerplay ~7.6 runs/over,
// middle overs ~7.2, death ~9.4). A wide adds one run and the ball is bowled again.
//                                   dot   1     2     3      4      6      W      wide
static const double P_POWERPLAY[] = {0.40, 0.28, 0.06, 0.005, 0.140, 0.045, 0.040, 0.030};
static const double P_MIDDLE[]    = {0.33, 0.40, 0.08, 0.005, 0.085, 0.045, 0.035, 0.020};
static const double P_DEATH[]     = {0.30, 0.30, 0.08, 0.005, 0.130, 0.090, 0.070, 0.025};
static const double P_TAIL[]      = {0.42, 0.30, 0.05, 0.005, 0.080, 0.040, 0.080, 0.025};

struct T20Params {
    int target = 166;   // runs needed to win (first innings 165)
    int balls = 120;    // 20 overs
    int wickets = 10;
};

// Cumulative tables, built once.
struct T20Tables {
    double cum[4][NUM_OUTCOMES];
    T20Tables() {
        const double *src[4] = {P_POWERPLAY, P_MIDDLE, P_DEATH, P_TAIL};
        for (int t = 0; t < 4; ++t) {
            double c = 0.0;
            for (int k = 0; k < NUM_OUTCOMES; ++k) { c += src[t][k]; cum[t][k] = c; }
            cum[t][NUM_OUTCOMES - 1] = 1.0;  // guard against rounding
        }
    }
};

static const T20Tables T20_TABLES;

static inline int t20_outcome(const double *cum, double u) {
    int k = 0;
    while (u >= cum[k]) ++k;
    return k;
}

// One simulated chase. Returns 1 if the chasing team wins, 0 otherwise.
// `deliveries` (optional) counts every delivery bowled, including wides: this is
// the "work" of the trial and varies a lot from trial to trial.
template <class G>
static inline int t20_trial(G &g, const T20Params &p, long long *deliveries = nullptr) {
    int runs = 0, wkts = 0, legal = 0;
    long long bowled = 0;
    while (legal < p.balls && wkts < p.wickets && runs < p.target) {
        const int over = legal / 6;
        const int table = (wkts >= 7) ? 3 : (over < 6 ? 0 : (over < 15 ? 1 : 2));
        const int o = t20_outcome(T20_TABLES.cum[table], g.uniform());
        runs += OUTCOME_RUNS[o];
        if (o == WICKET) ++wkts;
        if (o != WIDE) ++legal;
        ++bowled;
    }
    if (deliveries) *deliveries += bowled;
    return runs >= p.target ? 1 : 0;
}

// ---------------------------------------------------------------------------
// Model 2: European call option priced by Monte Carlo (geometric Brownian motion).
// ---------------------------------------------------------------------------
struct OptionParams {
    double S0 = 100.0;   // spot price
    double K = 105.0;    // strike
    double r = 0.05;     // risk-free rate
    double sigma = 0.20; // volatility
    double T = 1.0;      // years to expiry
};

// Discounted payoff of one simulated path. One standard normal from Box-Muller
// (two uniforms per trial, so every trial uses a fixed amount of randomness).
template <class G>
static inline double option_trial(G &g, const OptionParams &p) {
    const double u1 = 1.0 - g.uniform();  // (0, 1], safe for log
    const double u2 = g.uniform();
    const double z = std::sqrt(-2.0 * std::log(u1)) * std::cos(6.283185307179586 * u2);
    const double ST = p.S0 * std::exp((p.r - 0.5 * p.sigma * p.sigma) * p.T + p.sigma * std::sqrt(p.T) * z);
    const double payoff = ST > p.K ? ST - p.K : 0.0;
    return payoff;  // discounting is applied once to the mean
}

// Exact Black-Scholes price: the analytic reference for the option model.
static inline double black_scholes_call(const OptionParams &p) {
    const double sq = p.sigma * std::sqrt(p.T);
    const double d1 = (std::log(p.S0 / p.K) + (p.r + 0.5 * p.sigma * p.sigma) * p.T) / sq;
    const double d2 = d1 - sq;
    auto N = [](double x) { return 0.5 * std::erfc(-x / std::sqrt(2.0)); };
    return p.S0 * N(d1) - p.K * std::exp(-p.r * p.T) * N(d2);
}
