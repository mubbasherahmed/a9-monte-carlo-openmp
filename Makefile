# Build: make            (MSYS2: mingw32-make, or `make` inside an MSYS2 shell)
CXX      ?= g++
CXXFLAGS ?= -O2 -std=c++17 -Wall -Wextra
EXE      := $(if $(filter Windows_NT,$(OS)),.exe,)

all: bin/mc_seq$(EXE) bin/mc_par$(EXE)

bin/mc_seq$(EXE): src/mc_seq.cpp src/common.hpp src/models.hpp src/rng.hpp | bin
	$(CXX) $(CXXFLAGS) -o $@ src/mc_seq.cpp

bin/mc_par$(EXE): src/mc_par.cpp src/common.hpp src/models.hpp src/rng.hpp | bin
	$(CXX) $(CXXFLAGS) -fopenmp -o $@ src/mc_par.cpp

bin:
	mkdir -p bin

clean:
	rm -rf bin

.PHONY: all clean
