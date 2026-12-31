# Persistent numeric belief cells

This adapter connects the authored numeric belief and hypothesis-redraw models
to the existing `leased_stem_20261230.Owner` transaction and lease machinery.
Each cell has its own persisted identity, active epoch, model lineage and
sessions. All these cells share one SQLite database. They are independently
identified logical owners, not separately replicated or distributed services.

## What is reused

Registration, active pointers, model storage, `BEGIN IMMEDIATE` transactions,
adoption, rollback, revocation, lease creation, division and finishing reuse the
existing owner. The adapter replaces its Stem-specific state codec, numeric32
input assumptions, event update and replay with scalar binary-observation
semantics. It accepts exactly the numeric and regime model codecs through
explicit imports. Archives do not name executable loaders.

The bound model identity includes the stored parameter identity, inference
source identity and owner source/environment identity. The environment profile
records Python, NumPy, SQLite, architecture and byte order. A changed runtime
does not silently inherit an old database's qualification or state validity.

## Division and differentiation

`divide(source_session, child_cell, child_session, role)` clones the complete
state at the leased source frontier. It uses that lease's model, even if the
parent cell has already adopted another active model. The child receives its
own cell identity and epoch zero. Later child observations or child adoption do
not update the parent's or sibling's states.

This operation copies the complete normalized posterior. It does not partition
the hypothesis bank or increase knowledge. The existing `DividedBelief`
partitioned calculation remains a separate object: conditional posteriors from
several partitions require their global masses before they can be combined.
Independent logical division in this adapter must not be described as a
distributed partition coordinator.

Every session origin records the exact parent session and parent frontier
commit. Each observation receipt records the previous commit, complete state
digest, input digest, cell, session, epoch, parameter identity and runtime.
New-model replay also records the precise source frontier in its genesis
receipt. These hashes detect mismatches and bind local evidence; they are not
authorization, authentication or protection against rewriting an entire
database consistently.

Historical retries validate the retained canonical observation bytes, the
event row's input digest and the receipt's input digest together. A valid
receipt digest alone is insufficient. Model caches are bound to both the
persisted payload digest and core identity; changing the stored payload causes
decoding and model/runtime verification again, including on a warm owner.

## Model changes and leases

Adoption runs the supplied evaluator on the exact active model and immutable
candidate inside the existing transaction. The existing owner checks the
candidate's parent, expected epoch, finite losses, positive improvement,
retention tolerance and nonempty protocol. The evaluator is a trusted
application component. A returned `Evaluation` is not independently proven
correct merely because the transaction accepted it.

Changing either numeric or regime weights requires genesis or complete
observation replay for a new lease. Old states are not relabeled. Replay
traverses the retained exact ancestral prefixes, including completed parent
sessions, and fails atomically for missing/corrupt inputs or commit links.
It replays numerical observations, not external device actions.

Old leases remain on their original model across adoption and rollback.
Rollback advances the active epoch and determines future leases; it does not
rewrite ongoing episodes. Explicit revocation disables the model's old leases
as well. This is the existing owner contract, not an assumption that old states
become valid for a different model.

## Qualification

From the repository root:

```bash
python -m tools.hcsn.persistent_belief_cell_20261231.qualify --output /tmp/belief-owner-qualification
```

Use a new output directory. The runner captures source hashes before and after
the tests, saves the log and qualification JSON, and writes the actual F32
calibration fixture weights.

The tests execute the real numeric model and real SQLite transactions. They
include a fresh Python process consuming the adopted model, a process exiting
with `os._exit(37)` after inserting an event and before updating state, nested
division/replay, corrupted ancestry, concurrent adoption and historical
receipt cross-session rejection. Process exit qualification does not simulate
all operating-system or storage-device power-loss behavior.

The accepted test candidate corrects the observation reliability from the
Q16 approximation of 0.6 to exactly 0.75 in an explicitly specified two-state
HMM with hazard 0.125. Its evaluator sums over all 16 observation paths and 16
hidden paths of length four. There is one finite oracle population and zero
new independent random samples. Retention in this fixture checks output
normalization only. It tests computed evaluation and lifecycle wiring; it does
not pass the six-family skill-retention gate, adopt the 12-hypothesis regime
candidate, demonstrate autonomous useful self-editing, or close full RSI.

No GPU training, HIA native execution or computer/phone action is performed by
this module. An inference implementation and acceptance evidence can be
connected subsequently only with matching model/runtime/state identities and
actual consumer evidence.
