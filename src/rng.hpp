// rng.hpp - random number generators used by every version of the simulator.
//
// Xoshiro256** (Blackman & Vigna) is the main generator: fast (about 1 ns per
// number), 256-bit state, period 2^256 - 1, and it has a jump() function that
// advances the state by 2^128 steps, so per-thread streams provably never overlap.
// SplitMix64 is used to turn a single 64-bit seed into a full xoshiro state and
// as a stateless "counter -> random number" hash for the lock-free shared variant.
#pragma once
#include <cstdint>

static inline uint64_t splitmix64_next(uint64_t &x) {
    uint64_t z = (x += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

// Stateless mix: the k-th output of a SplitMix64 stream that starts at `seed`.
static inline uint64_t splitmix64_at(uint64_t seed, uint64_t k) {
    uint64_t x = seed + k * 0x9E3779B97F4A7C15ULL;
    return splitmix64_next(x);
}

// Top 53 bits -> double in [0, 1).
static inline double u64_to_unit(uint64_t v) {
    return (v >> 11) * 0x1.0p-53;
}

struct Xoshiro256ss {
    uint64_t s[4];

    explicit Xoshiro256ss(uint64_t seed = 1) { reseed(seed); }

    void reseed(uint64_t seed) {
        uint64_t x = seed;
        for (int i = 0; i < 4; ++i) s[i] = splitmix64_next(x);
    }

    static inline uint64_t rotl(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }

    inline uint64_t next() {
        const uint64_t result = rotl(s[1] * 5, 7) * 9;
        const uint64_t t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = rotl(s[3], 45);
        return result;
    }

    inline double uniform() { return u64_to_unit(next()); }

    // Advance by 2^128 calls of next(): gives 2^128 non-overlapping sub-streams.
    void jump() {
        static const uint64_t JUMP[] = {0x180ec6d33cfd0abaULL, 0xd5a61266f0c9392cULL,
                                        0xa9582618e03fc9aaULL, 0x39abdc4529b1661cULL};
        uint64_t s0 = 0, s1 = 0, s2 = 0, s3 = 0;
        for (uint64_t j : JUMP)
            for (int b = 0; b < 64; ++b) {
                if (j & (1ULL << b)) { s0 ^= s[0]; s1 ^= s[1]; s2 ^= s[2]; s3 ^= s[3]; }
                next();
            }
        s[0] = s0; s[1] = s1; s[2] = s2; s[3] = s3;
    }
};
