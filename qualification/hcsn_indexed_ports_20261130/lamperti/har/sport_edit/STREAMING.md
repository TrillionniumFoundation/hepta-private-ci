# Whole-class edits from sufficient statistics and their retention limits

Four independent person-held folds were run in each of two activity orders. Each started with ten activities. The input scaler was fitted on those ten training classes before any future class appeared. Each of nine subsequent steps ingested only the new activity's labeled 72-dimensional training features. The retained model had old class counts and means, a single pooled within-class scatter and the initial scaling buffers. We evaluated 80 states, including 72 actual incremental edits.

For a newly introduced complete class c, compute its mean m_c and centered within-class scatter S_c once. Update S←S+S_c and n←n+n_c. The empirical shared covariance is S/n. OAS shrinkage uses only the covariance trace, squared Frobenius norm, sample count and dimension, so a fresh OAS common covariance and all linear Gaussian discriminants can be reconstructed without retaining old examples. Compile them into the same fixed 19-vertex simplex code and materialize and invert the actual financial probabilities. In every evaluated state the class predictions agreed with the independently fitted full old-example replay; maximum old-replay weight error was 6.26e−13 and maximum pairwise financial score error was 3.01e−12. On the 72 single-class updates, the median for updating statistics, fitting and compiling was 0.444 ms. Replaying all old feature vectors, fitting and compiling took 2.849 ms median. The median paired speed ratio was 6.36. Raw archive extraction was common and excluded from these update timings.

|Scoring condition|First ten only|All nineteen, adaptive covariance|All nineteen, initial covariance fixed|
|---|---:|---:|---:|
|Accuracy on every seen activity|79.95%|79.03%|74.23%|
|Original ten with all current competitors|79.95%|76.72%|75.89%|
|Original ten restricted to their own candidates|79.95%|81.93%|79.95%|
|Added nine with all current competitors|—|81.60%|72.40%|

Adapting the shared covariance changed 159 of 1,920 old-within-old decisions across the eight terminal splits/orders, while the fixed-covariance control changed zero. Opening the candidate set to 19 can change predictions even with an exactly frozen old score matrix. Equivalence to fitting on the same complete history is a different property from preserving all old class comparisons, and neither alone prevents new labels from winning old cases. The terminal numerical sufficient statistics require 33,272 bytes when the symmetric scatter is packed and 53,720 bytes in the dense array representation used. These sizes exclude installed weights and interpreter/container overhead.

The two orders reuse people and segments and receive different initial feature normalizers. Their results are paired order perturbations. They are neither independent data replications nor a streaming protocol for partial revisits to existing classes. No legacy training vectors are read by the update branch, although the separately run oracle retains the dataset for qualification.
