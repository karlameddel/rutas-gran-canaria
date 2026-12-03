"""Reproducible experiment defaults."""

SEED = 42

# Initial benchmark workload
N_QUERIES = 200
REPEATS = 3

# Bellman-Ford is considerably more expensive
N_BELLMAN_FORD = 10

# Final experimental workload
FINAL_N_QUERIES = 2000
