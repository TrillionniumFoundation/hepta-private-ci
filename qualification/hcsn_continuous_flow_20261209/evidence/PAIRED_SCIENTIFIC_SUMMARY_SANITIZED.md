# Frozen-feature CE readout: paired timing results

A is explicit-gradient Newton-CG without autograd. B uses actual Torch backward gradients with the matched Newton-CG and explicit HVP framework. Ratios are B/A; values above one favor A. Both arms optimize the same regularized CE objective from the same initial coefficients. The encoder and neuron dynamics remain frozen.

There were 48 real fits in 24 fixed pairs over four rounds, plus eight declared synthetic warmups. All 48 met the fixed gradient and objective-agreement gates. Every repeated float64 coefficient file and float32 readout matched its corresponding original fit exactly. This identity is within each method/cell, not between the two methods.

| Feature family | Lambda | CPU B/A geometric mean | CPU four-round range | Wall B/A geometric mean | Wall four-round range |
|---|---:|---:|---:|---:|---:|
| h48 | 1e-06 | 1.294964419 | 1.264190860–1.326729339 | 1.299587432 | 1.266327025–1.323898181 |
| h48 | 1e-04 | 1.068009472 | 1.044439070–1.083958576 | 1.070140372 | 1.041136266–1.087916258 |
| h48 | 1e-02 | 1.162452152 | 1.087011292–1.251090930 | 1.160336933 | 1.080256743–1.249763996 |
| h48_q48 | 1e-06 | 1.034621450 | 1.015910332–1.052659651 | 1.032795618 | 1.015324798–1.051560474 |
| h48_q48 | 1e-04 | 1.076169134 | 1.069413494–1.088006362 | 1.078070480 | 1.069472557–1.088235055 |
| h48_q48 | 1e-02 | 1.102924475 | 1.030541728–1.140619948 | 1.103926568 | 1.031435907–1.141306225 |

Across all 24 pairs, CPU B/A geometric mean is **1.120046280870** and wall B/A geometric mean is **1.120913282724**. These are descriptive fixed-grid measurements on a shared Linux host, with one CPU thread per fit; no exclusive-host condition is claimed.

## Costs

| Cost component | CPU seconds | Wall seconds |
|---|---:|---:|
| 48 real solvers | 33.069028265 | 33.179909750 |
| Eight synthetic warmups | 0.771093650 | 1.402802903 |
| Four round main processes, including preparation and warmups | 37.941049801 | 58.880587409 |

The B arm performed 264 real backward calls, while A performed zero. Warmups performed a further 20 backward calls. Original 18-fit solver wall cost was 99.315522066 seconds and its main-process cost was 337.900533430 seconds. The earlier six operational attempts cost 6.736737326 solver seconds and 21.777986642 main-process seconds; their two tensor-layout failures remain included. None of these is the total control-plane or session elapsed time.

The independent complete-array audit has passed for all 40 candidates, 19 calibrations, 22 fixed-panel native heads and 18 matched-lambda solver pairs. Within every matched-lambda pair, all 3498 predicted labels are identical; the logit bits and float32 head coefficients differ between solvers. All 22 evaluated heads are unique, with no raw/calibrated head aliases or mismatched identity metadata. The selected H48 readout obtains 3306/3498 correct versus the historical 3307/3498: two predictions change, with a net loss of one correct example. The selected H48+Q48 readout obtains 3319/3498 and its full prediction vector matches the historical comparator. This verification used the retained arrays and performed no new fit, native forward, selection or test tuning.

The measured ratio compares the frozen NumPy explicit-gradient and Torch autograd implementations; it does not isolate BP overhead from framework, kernel or numerical-path differences. The experiment supports a modest measured cost reduction for this readout optimizer. It does not establish replacement of whole-network BP, benefits for multimodal encoders, large-model training speedups, energy savings, or superiority over trained Transformer/SNN baselines.

## Version identity

- Paired source manifest: `eafdd8fb158cc009d6d76cfb45c800336facd43f9f08dad30d45316d4dc21564`.
- Frozen summarizer: `1e86239c648c56f1f803888ba34d0c0968be7b9a3cddb9cd6988cc8762feca98`.
- Raw summary: `93bfefb3119214567ec8ffe7df471e9b786d8fb18423d155df451b2a7d9730fc`.
- This sanitized document contains scientific scope, version hashes and metrics; infrastructure identities and control commands are excluded.

## Completed quality audit and retrieval

Quality selection took 7.981784150 seconds and evaluation took 12.754734273 seconds. The recorded counters are 299760 cached-head rows and 593568 native forward operations, including the declared native parity work. These costs are separate from solver timing. All 330 quality logical files plus the export manifest were retrieved and checked against their recorded hashes. The prior tensor-layout failures and the independent auditor’s corrected list-initialization attempt remain retained; neither was reclassified as a successful solver run.

- Independent quality audit: `153bd426d91c2539c8dacd165dbc3b7fa60b85ef8a44db4357b9ea2aa748bead`.
- Quality archive: `cf97209f5c883e85335247bdcd270bef2bc77843163078cb3b9b843f1d696f83`.
