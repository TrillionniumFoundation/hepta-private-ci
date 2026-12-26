# Implementation qualification history

- `qualification_v1.json`: the unchanged candidate `259ef2458ad444236c79cc23670a8c437ee5ba324b6fc170a54df344e739ab0b` passed 96 short prefix comparisons and six rejection cases.
- `qualification_v2.json`: the same candidate passed 128 comparisons and the same rejection cases. A fourth, fixed 8-step actual-Q24 mixed stream was added because the first Q24 boundary case kept all memory moments zero. Seed 2026122399 is an implementation-check seed and permanently excluded from future scientific E. Both outputs are retained.
- Both use exact Fraction references; first-step and all-IID agreement are tested, whereas shared-component approximation errors are reported rather than represented as exactness.
- The development protocol, its 12 streams, three bin counts and fixed comparator are unchanged. No development score had been observed when this qualification was extended.

- `qualification_v3.json`: after source review, added structural model/bin/time-budget binding and float64, mass, log-weight, moment-cone and pair-presence admission checks. Candidate `76ac65c8929a83cafa2a5a579690a521450d6a863cabfb1c9c397e04234f3470` passed 128 comparisons and 12 rejection cases. The original candidate remains in `versions/bounded_filter_initial.py`. No long-horizon development score had been observed.
- `qualification_v4.json`: same candidate and cases; added explicit current-step log-evidence comparison to the exact reference, including the first-step/all-IID 2e-9 threshold. PASS. This closes a qualification omission found in independent review; it adds no runtime error bound for shared histories.
