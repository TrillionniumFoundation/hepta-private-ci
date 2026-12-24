# Pilot protocol history

No training pilot or CE preflight had been executed when these amendments
were made. Hyperparameters were not selected from training outcomes.

1. The first proposal used the available frozen development fixture:
   indices `[0,1000)` were eligible for the pilot updates and
   `[1000,1495)` were a development-only probe. It was explicitly not an
   independent test. This unexecuted proposal, including the requested
   once-only CE preflight and common consistency gate, is preserved as
   `PROTOCOL_TRAINING_PREEXEC_SUPERSEDED.json`.
2. During the source audit, the original 5,999-example fit split and
   1,495-example validation split were recovered. Before observing any
   pilot outcome, the protocol was revised to use the original fit split's
   first 1,000 examples as the training-eligibility pool. The complete
   frozen 1,495-example development fixture is used only for initial and
   final evaluation, without subdivision. The official test is unopened.
3. Protocol v2 keeps the same rank-four DCT subspace, raw checkpoint,
   frozen 90-parameter head, 25 updates, 32-example fixed minibatches,
   learning rate 0.01, FD step 1e-5, and identical SGD rule for all routes.
   A once-only preflight checks all 166 CE gradients on original-fit
   zero-based sample 17 using FD steps 1e-5 and 1e-6. Training is prohibited
   if this preflight fails. A shared scaled 1e-6 gate applies to the first
   and subsequent route gradients and parameter trajectories.

The recovered encoder reproduced the frozen development binary
byte-for-byte, as recorded in `ENCODING_RECEIPT.json` from the source audit.
This checks input provenance and preprocessing; it does not make the
previously exposed development set independent. The original-fit binary is
supplied explicitly to the driver, and the executed artifact identities
are recorded by the executor.
