# PFT explicit-suite follow-up

Registered before the follow-up local driver invocation. Base is published
36d357eab9639089420e988c38fc385f03b68fdd, tree
ee45976d8d8490651bb46be775d1c052f31d371c.

The actual hosted run 46204036523 / job 141162474670 stopped before executing
any suite because its exact LedgerTests expectation remained eight after this
PR added three producer zero-pin controls. Preserve the 45,086-byte uploaded
failure artifact, SHA256
b578844eb72f42f8ca37124d9b8e9e5390e092646eb4d549f6bc2c78372072ad.

Change only that expected-count literal, from eight to eleven. Keep all five
named suites, their classes, fail-fast behavior, skip refusal, exact source and
runtime checks, numerical assertions, baseline fixture, and process deadlines.
The prospective total is 27 controls: ledger 11, codec 5, JSON peer 4, binary
peer 4, and admission 3. No new test is needed for a static count literal.

The local rehearsal uses a clean Git capsule containing the sixteen exact
tracked files recorded by that hosted failure. Every capsule source is checked
against its retained SHA256 and the published Git tree blob. It is deliberately
a partial source capsule, not a full checkout or hosted result. Run the actual
modified driver once with its real local Git HEAD and the current CPython
3.12.14 / NumPy 2.3.5 runtime, one BLAS thread, an output directory outside the
capsule and a 120-second process-group bound. Keep all outputs even on failure.
This is an engineering regression, without user, model or historical-science
inputs.

After that execution, run the original repository just fmt workflow and pinned
Ruff 0.15.13 on the changed source. Preserve executed source bytes and compare
ASTs. Do not repeat tests solely for formatting. Verify that restoring this one
count literal recovers the exact published driver bytes. Publish as a forward
update of the existing draft PR, preserving its original four-file patch and
both failure and successful observations. Hosted CI for the new head remains
required; none of these checks grants model or useful-work authority.
