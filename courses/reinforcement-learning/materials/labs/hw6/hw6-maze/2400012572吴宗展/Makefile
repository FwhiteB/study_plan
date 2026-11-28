CXX = g++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra -pedantic
RUNS ?= 100
OUT ?= results

.PHONY: all experiment

all: maze

maze: maze_main.cpp maze.hpp
	$(CXX) $(CXXFLAGS) maze_main.cpp -o maze

experiment: maze
	python3 plot_results.py "$(OUT)" --runs $(RUNS)
