# Independent constrained online comparison

This source defines a later, separate execution of the same 32 sealed masked
inputs used by the free online comparison. It reads no sealed targets. Each input
runs three policies, in the existing index-based rotation: the predeclared
`ndu/uncertainty10/eta_1_256` primary, always initial, and always refine. Each
policy makes its own fresh initial call. The public model, prompt, sampling and
seed namespace match the constrained 96-input actor; exact NFC admission, raw
output, full score support and whole-tokenizer decoding remain mandatory.

The primary's ten weights are selected by the separately frozen train/cal fit.
The only selection still permitted at bundle time is binding that fit's declared
primary gate and its pre-test marker. The family, eta, feature order, arithmetic,
lambda menu and token reservation are already fixed. No online result selects a
new policy or parameter. A complete run uses 96 initial calls, 32 fixed-baseline
refinements and zero through 32 primary refinements: 128 through 160 physical
calls. A failed run reports its actual attempted, synchronized and retained calls
instead of claiming this complete-run count.

## Durable decision boundary

`online_flow.py` calls the real frozen shared inference on the retained initial
row. `run_cloud.py` writes and fsyncs DECISIONS and refreshes the original archives
before returning a ticket. Only then may refinement dispatch. The dispatch path
again checks the decision, its exact serialized bytes, the on-disk decision
prefix and the selected initial's raw identity. There is no access to a future
refinement result while choosing it. Persistence failure prevents dispatch.

Slot `3*(packet_index-64)+order_position` identifies one policy execution. Record
ordinal `2*slot+int(action == refine)` gives 192 possible locations; omitted
refinements are intentionally absent. Gzip record indices retain packet, split,
policy, slot, ordinal and action. The independent scorer must replay those roles,
raw FSA/tokenizer bytes and complete finite score support before scoring. See
`PROTOCOL.md` for the decision and cost contract.

## Freeze and execution

`SOURCE_MANIFEST.json` binds the source catalog and eleven executable modules.
`python bundle.py --fit FIT_DIRECTORY --out NEW_DIRECTORY` reads only
ONLINE_GATE.json and CRITICS_FIXED_BEFORE_TEST_SCORING.json from that fit, validates
their exact declared fields and source bindings, and emits a bounded single
source bundle. It refuses an existing output directory. It submits no remote
work. Without the real fitted gate there is no production bundle.

The fourteen fixed provider artifact paths and eight archive names are declared
in PLAN_TEMPLATE. No glob or model-cache recursion is needed. Complete finite
support, including top-k ties, is retained without truncation. Archive capacity
is reserved before a call; failures retain known token IDs/counts, original
partial bytes, attempted identity, observed wall time and any physical uncertainty.

The local flow, admission, storage and private artificial-bundle tests use no
neural forward pass, GPU or targets. Their simulated callback counts are not
physical model usage. The actual fit binding, independent bundle review, actual
live preflight and online model execution are separate pending gates. This batch
collects full scores for all three policies; it does not claim equal production
observation overhead or semantic improvement from structural validity alone.
