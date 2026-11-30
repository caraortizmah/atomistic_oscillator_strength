# Performance and scale: how fast the program produces data

This page is for anyone who plans large data sets with qm_etdac_calculator, for example as input for machine learning or embeddings: users who need to know how long a run takes, and developers who need to know where the time goes. It needs no knowledge of the code.

All numbers below are **estimations made with synthetic data**: random values written in exactly the format of the real input files, so that the program reads, checks, calculates and writes them as it would real data. The values carry no chemistry; the sizes do. The purpose is a realistic order of magnitude at large scale, not a benchmark of one machine.

## How the estimations were made

- Machine: 2 virtual CPUs (Intel Xeon, 2.1 GHz) and 8.4 GB of memory, a small cloud machine; a current laptop is usually faster. Python 3.11, numpy 2.4, pandas 3.1.
- Program: measured with version 1.2.0.dev0, with the vectorised calculation (step 7); the calculation is unchanged in 1.2.0 and 1.2.1.
- "Measured" rows were run end to end with `qm-etdac auto`: list files, every input check, the calculation and the `.h5` file. "Extrapolated" rows use the measured rates; the time and the size of the results grow in proportion to the number of samples, and the memory of one run grows by about 0.21 MB per sample, because a run keeps all its samples in memory until it writes the results.
- Size of one sample: the largest pair the method is meant for, two tryptophans (TRP-TRP, 2 x 27 = 54 atoms, 22 carbon core atoms with one core MO each, 26 excited states). A smaller pair is faster. The real Phe-Tyr data of the publication (47 atoms) are of the same size.

## 1. One sample: the loop and the vectorised calculation

The ETDAC calculation of one sample is two matrix products (step 1: core populations x transition intensities; step 2: x virtual populations). Until step 7 the program added the contribution of one molecular orbital at a time in a loop; since step 7 it uses matrix products (vectorised). Both give the same results to about 16 significant digits (see ADR 0002).

The table times the calculation of one sample alone, for growing systems. The proportions follow the Phe-Tyr data (40 % of the atoms are core atoms, one core MO per core atom, 1.3 virtual MOs per atom); the values are random. Each time is the best of three runs (one run for the two largest systems).

| Atoms | Core MOs | Virtual MOs | Loop | Vectorised | Speed-up |
|---|---|---|---|---|---|
| 47 | 18 | 61 | 0.012 s | 0.001 s | 11x |
| 200 | 80 | 260 | 0.064 s | 0.002 s | 35x |
| 500 | 200 | 650 | 0.48 s | 0.006 s | 80x |
| 1000 | 400 | 1300 | 3.1 s | 0.029 s | 109x |
| 2000 | 800 | 2600 | 25 s | 0.19 s | 134x |

The loop time grows roughly with the cube of the system size; the vectorised time grows much more slowly, because the matrix products run in optimised numerical libraries. For the amino-acid pairs this program is made for (about 50 atoms) the calculation itself takes about a millisecond either way; the speed-up matters for larger systems.

## 2. Batches of amino-acid pairs

A run reads a set of samples (geometries of one system), named in three list files. The time below covers everything a run does. A list file holds at most 10 000 entries in release 1.2.0 (up to 10 100 with a warning), so larger sets are split into several runs; rows marked "hypothetical" show single runs above that limit.

| Samples | Runs | Time (one after the other) | Memory per run | Size of the results | |
|---|---|---|---|---|---|
| 100 | 1 run | 2.3 s | 110 MB | 2 MB | measured |
| 1 000 | 1 run | 20.5 s | 310 MB | 16 MB | measured |
| 10 000 | 1 run | 3.6 min | 2.2 GB | 156 MB | measured |
| 100 000 | 10 runs of 10 000 | 36 min | 2.2 GB | 1.6 GB | extrapolated |
| 1 000 000 | 100 runs of 10 000 | 6.1 h | 2.2 GB | 15.6 GB | extrapolated |
| 20 000 | 1 run (hypothetical) | 7.3 min | 4.2 GB | 313 MB | extrapolated |
| 100 000 | 5 runs of 20 000 (hypothetical) | 36 min | 4.2 GB | 1.6 GB | extrapolated |
| 1 000 000 | 50 runs of 20 000 (hypothetical) | 6.1 h | 4.2 GB | 15.6 GB | extrapolated |
| 50 000 | 1 run (hypothetical) | 18 min | 10.4 GB | 781 MB | extrapolated |
| 100 000 | 2 runs of 50 000 (hypothetical) | 36 min | 10.4 GB | 1.6 GB | extrapolated |
| 1 000 000 | 20 runs of 50 000 (hypothetical) | 6.1 h | 10.4 GB | 15.6 GB | extrapolated |

In short: about 22 ms and 16 kB of results per sample. The total time depends only on the number of samples; how they are split into runs changes the memory of each run and the number of result files. Runs are independent, so on a computer with more cores, or on a cluster, they can run at the same time and the times above divide accordingly. A single run of 50 000 samples needs about 10 GB of memory: more than this test machine has, within a 32 GB laptop.

## Where the time of a run goes

For 1 000 samples, measured in one run:

| Stage | Share of the time |
|---|---|
| Reading and checking 3 000 CSV files (format, values, paths) | 35 % |
| Calculating 1 000 ETDAC matrices | 42 % |
| Writing the `.h5` file (compressed, with provenance) | 23 % |

At this size most of the calculation time is _bookkeeping_ of the tables around the matrix products, not the products themselves.

## What this means

Producing ETDAC data is not the bottleneck of a workflow. A million samples of the largest amino-acid pairs take a few hours on a small machine, less on several cores, and about 16 GB of disk. The costly steps lie before and after this program: the quantum-chemical calculations (ORCA) that produce its inputs, and the use of the `.h5` results afterwards, for example to build embeddings or train models on them.

## Limits of these estimations

- The values are random; real data of the same size take the same time, because the program does the same work for any values.
- The times are for one small machine; repeat the measurement on yours before planning a large campaign.
- Memory grows with the samples of one run, so keep runs at 10 000 samples or fewer (the 1.2.0 limit) unless a computer with more memory is available.
- Writing results needs a file system with hard links (not FAT or some network drives); check this on a cluster (ADR 0003).
