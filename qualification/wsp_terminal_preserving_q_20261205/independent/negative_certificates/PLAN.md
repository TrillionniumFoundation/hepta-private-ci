# Independent check of five fixed terminal-preserving infeasibility certificates

This is post hoc independent proof readback of the already published fixed target menu. Targets 1, 13, 14, 16 and 20 are predetermined by the complete original result. No new target, model, LP, gradient, forward, random draw or blind result is used.

Read the original trained608 JSON directly and reconstruct its three interleaved 49-word affine Q rows. Decode every witness F64 hidden/score word with independent integer IEEE arithmetic. For each of the 495 positive support rows, independently reconstruct A and the original margin RHS from the preserved target or preservation rule, delta=2^-20 and n_Q*2^-35. Validate each local T mask against the declared fixed advantage intervals, and actual baseline argmax against the score words.

For y>=0, any x satisfying A*x<=b also satisfies y^T*A*x<=y^T*b. On the full294-coordinate box, the exact minimum of (A^T*y)^T*x is the sum of each coordinate times its lower or upper endpoint by sign. Strict K=min_box(A^T*y)-b^T*y>0 is therefore a contradiction, regardless of floating dual feasibility or normalization. Recompute all294 residual coordinates, the box minimum and all scalar fractions. No solver is called.

The editable displacements have box[-16,16]^147; absolute-value auxiliaries have box[0,16]^147, with their original abs/L1 inequalities available in the system. The actual five witnesses use98 preservation rows and one fixed target row each. A successful contradiction only excludes that fixed target in the published sufficient affine/margin/T system. It is not a proof that every safe improvement, every neural network, an unconstrained root policy, or the native sigmoid feasible set is impossible.

This run rereads the original parameter words. It does not independently reread the32 original feature streams. The302 distinct witness contexts are algebraically validated and identity-bound to the frozen compressed witnesses; their connection to original native feature extraction relies on the earlier complete qualification. A separate prospective0-forward source-slice check may later reread the original ROG streams, without changing this run's scope or evidence.

Resources: one local cloud-executor CPU,256MiB address space,CPU soft30/hard40seconds. The all-five fixed workload is small and uses existing local evidence; there is no GPU task or new provider allocation. Inputs and checker are sealed before execution and reread at exit. Every failure is retained. No producer or SciPy module is imported.

