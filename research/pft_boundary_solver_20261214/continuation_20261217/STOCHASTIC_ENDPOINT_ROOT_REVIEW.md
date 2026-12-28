# Root review: stochastic boundary supplement

Reviewed proof blob: e3306d655cf3982d3993f58e5317bf1991d4df54.
Review type: independent mathematical reading and primary-source verification; no numerical or model run is claimed.

The endpoint data-processing argument needs only a reference endpoint law with no atom at the desired point. Relating its path KL to control energy requires the stated canonical measure, filtration, true-martingale and integrability conditions. Those qualifications are present.

For dX = sigma alpha dt + sigma dW, the HJB minimizer is alpha = -sigma grad V. Substituting the quadratic-logarithmic V into its time derivative, Laplacian and squared gradient cancels every coefficient. Ito completion of the square gives the asserted identity for all finite expected-energy adapted controls. Taking eta to zero excludes a deterministic hard endpoint in this specific nonzero constant-diffusion model without using failure of Novikov as an impossibility argument.

For a positive-definite Gaussian terminal covariance S, I+s Lambda = (1-s/c) I+s S^-1 is positive definite for all s in [0,c]. The affine control is continuous and has finite energy. Its entropy cost is the Gaussian relative entropy; the independent Ito identity proves the same energy minimum. The fixed-mean solution retains covariance c I. The soft-boundary pure-energy and terminal-penalty expressions sum to V, with neither counted twice.

The Brownian bridge truncation integral is log(T/(T-s))-s/T. The time-degenerate example has finite physical-drift energy but infinite noise-normalized energy. The anticipative example changes the filtration and is correctly excluded. Positive-probability answer events have finite conditional-reference entropy and are correctly separated from continuous singletons.

Root opened the author's Girsanov paper and checked Theorem 2.4's reference uniqueness condition; the published DCDS metadata for the Schrodinger survey and its author PDF were also opened. The cited standards are not presented as new discoveries.

No claim is made here about general LLM parameter identifiability, actual HIA compilation, large-model training gain, decentralized deployment, or closure of the original goal.
