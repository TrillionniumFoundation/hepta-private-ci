# Native coupled terminal loss, gradient, and bounded candidate step

This package adds a single native terminal operation to the previously frozen
two-cell recurrence. It produces diagnostics and a candidate; it never installs
parameters, modifies recurrence state, or creates a new owner. Its sufficient
descent condition is conditional on a correctly bound fixed-theta trajectory.
See DERIVATION.md for the exact assumptions, integer bounds and smooth-loss proof.

## Borrowed-buffer ABI

The export is `cell_coupled_terminal_update`, with an exact 200-byte buffer.
All words are little-endian. Numeric input/output words are signed i64 unless
the table identifies them as unsigned. Q24 values use Q=2^24.

| Byte offset | Meaning |
| --- | --- |
| 0, 8 | u64 magic HICU24V1, version 1 |
| 16, 24 | u64 horizon 1..32, reserved zero |
| 32, 40, 48, 56 | theta0, theta1, target, reserved zero |
| 64, 72 | old h0, h1 |
| 80, 88, 96, 104 | old S00, S01, S10, S11 |
| 112 | RNE Q24 loss display |
| 120 | exact squared-error integer eq^2, scaled by Q^2 |
| 128, 136 | Q24 gradient integers |
| 144, 152 | raw proposed integer step dq |
| 160, 168 | raw proposed parameter integers thetaq+dq |
| 176 | integer sufficient-descent expression D; zero sentinel if skipped |
| 184, 192 | u64 decision and reason |

Decision 1 means a bounded arithmetic candidate, with reason 0; adoption requires
a correctly bound model, trajectory and sensitivity state. Decision 0 is
NoUpdate: reason 1 means proposed parameters exceed the box, reason 2 means the
rounded step is zero, and reason 3 means D>=0. Box rejection and zero-step cases
skip D and publish zero in its diagnostic slot. Raw proposed parameters can be
outside the box only in reason 1 and are never an admitted candidate.

Invalid input returns Core status 1; an oversized buffer returns the ABI status
4294967296. Neither changes any byte. A valid NoUpdate returns status zero and
writes diagnostics, so it is distinguishable from invalid input. All valid
outcomes preserve the entire 112-byte input region. Six input state words are
never overwritten; parameter adoption and version/trajectory binding remain
host responsibilities. Output writes are not a durable transaction.

## Qualification boundary

Only four predeclared development cases may execute before review and remote
freeze: accepted two-step impulse, parameter-box NoUpdate on that same trajectory,
small valid-gradient NoUpdate, and final-field input rejection. Every attempt
and native call is retained. The complete arithmetic grid must wait for the
reviewed frozen commit.

Formal qualification uses the already observed 384 trajectories crossed with
three targets, plus eight fixed rounding cases and eight invalid-buffer cases.
This is engineering qualification, not new holdout or efficacy evidence. Every
NoUpdate is retained. Exact Fraction smooth loss and actual rounded-native loss
are separate endpoints. The latter is not asserted to decrease.

The recurrence source and qualified ELF remain pinned to the previous package.
The new terminal kernel is freshly built with compiler commit
`1f42d962952a9ab76ac9d09be453d074e587b7fb`. Compiler source modules must match
their pinned Git blobs before and after native execution. No BPTT, nonlinear-cell,
production adoption, or RSI claim is made by this package.

## Commands and evidence

From the repository root, the permitted development command is:

```bash
python3 -B qualification/cell-hia-coupled-update/run.py development \
  --compiler-root /workspace/scratch/7434c55bcbc9/cell-coupled-compiler-recovery-1f42 \
  --run-name development_01
```

The formal command is available only after the six source files and FREEZE.json
have been reviewed and published. Substitute the independently verified full
commit and freeze digest; do not run this command during development:

```bash
python3 -B qualification/cell-hia-coupled-update/run.py execute \
  --compiler-root /workspace/scratch/7434c55bcbc9/cell-coupled-compiler-recovery-1f42 \
  --run-name formal_01 --source-commit REVIEWED_COMMIT \
  --freeze-sha256 REVIEWED_FREEZE_SHA256
```

Run names cannot overwrite earlier attempts. Each evidence directory retains a
source snapshot, canonical Core, object and shared ELF, build receipts, loaded
compiler-module blob identities, exact raw inputs/outputs and a summary report.
Native call-start and call-completion records are flushed independently; all
recurrence steps and candidate forward recomputations remain visible. The runner
checks local frozen Git content; remote publication is checked separately by the
reviewing coordinator.
