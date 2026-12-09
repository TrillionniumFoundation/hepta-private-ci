# Finite output-portfolio solver

Run from a directory containing the extracted `source` and a separate new absolute output path. Python requires NumPy. The six operative modules use rational interval arithmetic for the certificate and binary64 for the initial optimization proposal. Bytecode writing is disabled because the executable checks every source-directory entry.

```sh
python -B source/qualify_general_solver.py --source-manifest-sha256 51cf8d50ed281294beff53590481775cbd58434fd95ee5481efe743b55ee1575 --output /tmp/hepta-history-reproduction
```

The complete archive contains 8 source objects and 77 result objects. SHA-256 `776d93c3e7b242baddf895ac823ea164c4f7719c381b718c7e9ba51ebed25045`. It was read back in full and every member compared with its source file. Every one of the 76 other output objects also matched the transport inventory. The recovered six operative modules have individual hashes in the manifest. This run has its own plan, source manifest, output environment, paths and receipts.

On the 1,111-node synthetic model the final 48-bit policy has a regularized gap bound of 4.93585423159241e-29 at temperature 1/8. Its unregularized gap bound is 0.05604336737368924. Across six models the driver performed 6,467 proposal updates. Five anchor experiments cover a policy with zero feature residual and a positive policy gap, the order of chance and action optimization, deployed observation-dependent control, uncertain kernel entries and target perturbation. All certificates apply to their declared finite kernels and action sets.
