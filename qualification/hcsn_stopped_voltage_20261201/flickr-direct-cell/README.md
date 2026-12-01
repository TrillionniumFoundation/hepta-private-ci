# Frozen original-security recurrent cell on complete Flickr8k training data

All 6,000 training images and 30,000 paired descriptions in each of the speech
and text views trained the 16-coordinate CCA readout. Three random input
projection seeds and three matched recurrent feature families were sealed before
the held-out pass. The archived test panel was previously used by other models.

| Encoder / readout | R@1 | R@10 | MRR | NLL |
|---|---:|---:|---:|---:|
| Frozen random directions, native equity + finite debt loss | 0.1867% | 1.6167% | 0.009754 | 7.87228 |
| Same recurrent width, both price corrections dormant | 0.1889% | 1.6333% | 0.009913 | 7.87764 |
| Same recurrent width, ordinary smooth controls | 0.1867% | 1.6322% | 0.009789 | 7.87515 |
| Direct CCA fitted to the full original raw vectors | 0.1767% | 1.9400% | 0.011237 | 7.81713 |
| Original million-parameter HCSN at its 6,120-second BP endpoint | 0.4822% | 4.2556% | 0.02065 | 7.01058 |

The original BP row comes from the prior endpoint on the same photo split,
and uses the original model's common-wall price parameterization. The new
readout uses the Table I equity and actual finite-maturity credit shortfall.
For each seed the native frozen extractor took 0.403–0.473 CPU seconds to
standardize the inputs, project, advance eight frames, and fit the CCA maps.
The common cache setup, data decode, held-out scoring, and weight serialization
are charged separately in results.json. The complete nine-model program took
11.052 seconds on the specified single CPU core. Quality was lower than the
full raw CCA and the historical BP endpoint.

Native minus dormant R@10 was -0.0167 percentage points, paired 95% interval
[-0.1700, +0.1333]. Native minus ordinary smooth was -0.0156 points
[-0.1200, +0.0856]. Corresponding NLL differences were -0.00535
[-0.01319, +0.00242] and -0.00286 [-0.00627,+0.00057], using 1,000 photo
clusters over the fixed three seeds. There is no resolved price-specific gain
on this configuration. The cells did reach the wall; in the native arm 24.87%
of held-image unit/frame evaluations had signed margin at or below zero.

| R@10 by query → gallery | Native | Dormant | Smooth |
|---|---:|---:|---:|
| Image → text | 3.233% | 3.167% | 3.300% |
| Text → image | 2.880% | 2.720% | 2.900% |
| Image → audio | 1.400% | 1.533% | 1.433% |
| Audio → image | 1.200% | 1.300% | 1.220% |
| Audio → text | 0.480% | 0.513% | 0.433% |
| Text → audio | 0.507% | 0.567% | 0.507% |

The original-security boundary was 67.4415153906. Checks at 3,077 positive
midpoints, random probes, and stopping-region/boundary controls gave maximum
errors of 1.34e-10 in raw equity and 1.01e-11 in raw bond shortfall. All nine
sets of weights, half-precision-free score rows, and the training seal are
included. Cold reloading original inputs and independently ranking by original
gallery index reproduced all 54 R@1, R@10, and MRR tables exactly and per-photo
NLL to within 4.77e-6 (float32 reduction order).

Run `OPENBLAS_NUM_THREADS=1 python direct_cell.py CARRIER OUTPUT_DIR` to refit.
Use `python cold_replay.py CARRIER OUTPUT_DIR` for an independent scoring
implementation. The carrier SHA-256 is fixed in linear_cca.py. Inputs are the
original compact image, speech, and text features.
