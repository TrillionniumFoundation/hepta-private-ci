# NDU performance-difference conservative update: four fixed cases

Frozen source: c8e36de21d9e96cb3bdaf844b39cd48c5af682af. Root review: d994254b39820126b96f6d74e350b434f4b5fe96. Actual: 971643029b72b45e0639b645d8cfeee11b0e7f15.

One immutable entry completed all four predeclared cases and 142 checks. Case A has gain 32/45 and reliable lower bound 1/4; B has gain and lower bound 1/8 despite conflicting local signs; C retains gain -1/32 with a positive uncorrected critic score; D retains gain -40/111 when generator, clock and terminal cost change together. Both known false-positive comparisons remain in the result. The true-new-value solver is not an admission input.

Actual work: 1,892 rational constructions; 37,483 integer wrappers; 3,932 Euclidean iterations; 2,092 comparisons; 6,654 structural units; maximum accepted/preflight widths 19/20 bits. Outer elapsed 70 ms in this V8 invocation. This is finite declared-model validation, not natural-modality training or production episode accounting. No scientific entry was replayed. Original source-only status records stay unchanged.

All original member text and full actual JSON are preserved exactly. Commit staging may append large text in pieces; this directory at its final commit contains the complete originals. Each ordinary commit changes fewer than 500 lines and every file is below 512,000 bytes.
