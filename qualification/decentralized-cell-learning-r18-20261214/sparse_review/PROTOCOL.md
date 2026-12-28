# R18 sparse-state independent review protocol

This review is separate from the candidate implementation and its performance
experiment. It writes only `r18_sparse_review`. The R17 frozen bytes and the
other agent's R18 protocol/implementation are read-only.

The old 15,607-row panel and its previously reported totals are already exposed.
This protocol fixes the following descriptive audit before this review's new
statistics run; it is not preregistration of an unseen statistical sample.

1. Pin and read the reference IntegerRidgeState, R17 Engine A, the R18 protocol
   and current sparse implementation. Compare the complete add/remove validation
   prefixes as normalized Python ASTs. Inspect the actual state mutation order,
   owned support construction, repeated-index histogram handling, and inherited
   moment/witness behavior. Do not execute or benchmark either state kernel.
2. Prove the exact binary support identities and induction for insertion and
   deletion. Specify single-threaded logical rejection atomicity separately
   from crash/OOM/concurrent-call atomicity. Check all-zero rows, repeated sample
   identities, batch membership, version increments and integer ranges.
3. Bound flat indices, within-batch histogram counts, live counts and visible
   numeric temporary arrays. Distinguish a bound on each pair-index block from
   total simultaneous memory, object overhead, unbounded identifier magnitudes,
   NumPy internal workspace and process resident memory.
4. Load the original panel using the pinned loader. Compute every support size
   including its bias, the complete histogram, mean/variance/second moment and
   fixed density bands (0; 1..6; 7..12; 13..18; 19..31; 32..46; 47..62).
   Check independently against direct Python counts and the original support
   totals. Use the existing 87 source groups and unchanged source stream; create
   no new owner, source identity, withdrawal authority or sampling assumption.
5. Record support histograms at all 88 original full-insert/source-withdrawal
   boundaries. For batch sizes 1,8,64,256,65536, count all original stream events,
   sparse contributions and greedy pair-index flushes under the actual 262144
   cap, retaining a digest of each complete event sequence. These are structural
   counts, not timing experiments. No state, solver, model or witness is trained.
6. Derive a parameterized complete-cost break-even condition. Explain why mean
   density alone is insufficient (second moment/variance and per-batch startup
   also matter), and why a numerical hardware density threshold cannot be
   asserted without measured costs. Keep dense/high-overhead regimes reportable.

Write source hashes before running the descriptive script, retain every result,
reject Python -O and existing result paths, and use create-only final manifests
and checkpoint files. The result is an independent mathematical/source review
plus reproducible historical descriptive statistics, not a new speedup,
generalization, production-owner or distributed-consensus claim.
