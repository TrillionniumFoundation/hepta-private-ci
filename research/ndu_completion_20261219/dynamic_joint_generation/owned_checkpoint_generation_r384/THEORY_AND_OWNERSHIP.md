# A separately owned fixed-checkpoint generation plant

Status: SOURCE_ONLY. No Python import, AST, Torch/model call, provider request, or scientific execution has been performed for this candidate. The failed handoff8 v1 and the independently bound v2 remain separate histories.

## 1. What changes, and what remains an actual obligation

The ordinary public entry is open_owned_generation(repo, inputs, original_binding). It accepts paths and immutable byte strings, never a caller's model, Tensor, optimizer, stream or callback. It constructs two original models and their two original ContextHeads inside one private owner, restores all 48 original tensors, then admits the two exact successful parent encoding records. Initial output is the parent's actual decoder output. New generation still uses addressed raw32 memory and the original recurrent body and decoder.

The only removed operation is the inherited per-operation full parameter copy/hash. _OwnedStream overrides _check_parameters to call the owner's metadata guard. The original _run, _state_snapshot, state/contract/clock/budget guards, generate_from_memory, partial-commit observation, and stop_outputs remain inherited. _OwnedEpisode copies only the constructor to admit the two exact owned stream objects; child, tick_fixed and stop_outputs are inherited.

No original production file is modified. The original handoff dependency is the corrected 30381-byte source, SHA-256 3c8b57b06e01deff097d3d40d8bc9b82e29ede025579125e45e1f73f22fe9269. The failed 30362-byte source is not an allowed dependency. The actual UnboundLocalError and earlier source-review miss are retained in the independent repair review.

This is a new plant and cost contract. It does not retrofit an old run, reuse a provider task, or make the eight original actions optimal.

## 2. Finite trusted-code premise

This is a trusted-process ownership API, not a Python sandbox. Its theorem assumes:

1. The exact new modules and eleven original dependencies are loaded by an isolated, source-pinned normal worker with bytecode writing disabled. The retained modules are not monkey-patched.
2. Only the public factory creates a production owner. It fixes reference=False and fault=None. The actor calls the public data-only methods; it does not use reflection, private attributes, module mutation, ctypes, native memory writes, signals, or external threads to alter the owner.
3. The pinned CPU Torch operators obey their ordinary contracts. No module/global forward or backward hook, compiled-call replacement, mutable buffer, optimizer or custom actor callback is installed. There is no concurrent training/WSP process sharing these model objects.
4. The public handle is used on its creating thread. An observation from another thread is refused before private work. The qualification's one foreign-thread refusal is a test of this guard, not permission for concurrent inference.
5. The six private input byte strings and original binding have the exact fixed pins. The containing caller dictionary may later change: the owner copied its dictionary and kept only immutable byte strings.
6. The original parent handoff is successful and independently accepted. Its normal collection is still incomplete: twenty normal outputs plus five exact original adapter-cache artifacts were independently verified; the remote submitted-source copy remains missing.

The private constructor's three fixed qualification fault modes deliberately violate or interrupt these premises to test failure retention. They are not options on the public production factory. A caller that imports private constructors is outside the admitted actor interface.

## 3. Why parameter words stay fixed between the boundary checks

Let P denote the private parameter storage allocated by model/head construction. None of its Tensor objects is accepted from the caller, exposed to an actor, returned in Reply, or placed in public mutable containers. The original fixed-byte restore writes P once before handoff. Its source and target each receive a full actual 48-tensor word read.

After restore, inspect the accepted call graph:

- Original ContextStream admission inspects source/configuration/parameter allocation.
- InputBank state admission materializes only new memory and fast-state tensors.
- HCSN _forward_blocks and decoder read P and create returned states/outputs.
- State commit writes only the stream's state/output/history fields.
- Metadata checks read identities, versions, flags, class methods, module hooks, configuration and registry membership.
- Evidence serialization detaches and copies actual returned tensors into bytes.
- No accepted operation calls copy_, add_, load_state_dict, optimizer.step, backward, requires_grad_, model.train, or a parameter replacement on P after its restore.

By induction over accepted public operations, P therefore keeps its restored contents under the finite premise. Tensor versions and no_grad are diagnostics and execution settings, not the proof: an untrusted write-and-restore could evade an end check, and Python reflection could expose private references. No such adversarial isolation is claimed.

Every continuing operation still runs the original private fast-state word guards. Removing repeated parameter-word scans does not remove checks on mutable generated state.

At closure, every one of the 48 current tensors is copied and hashed again and compared by full bytes with its saved initial word sequence. A failed comparison, metadata change, source change, retention error or partial closing step prevents a successful terminal publication. Incomplete initial restores still attempt a bounded final 48-word capture when model allocation exists; they cannot PASS.

## 4. Immutable public data and close-before-publish

Actor observations contain raw memory bytes, actual current state/output bytes, exact address histories, generation/advance budgets, economic clock and STOP availability. The added economic view contains known completed new fees, actual completed owner/stream work, the declared unit tariff and future closing work. It omits mutable model references, parameter Tensor objects, target scores, future randomness and hidden wall-clock identifiers.

The current output in an active observation is provisional. A successful terminal result exists only after original stream STOP, complete evidence retention, the full closing parameter comparison, source-after comparison, and release of private mutable model handles. The immutable payload's internal publication-effect marker is not an acknowledgement that an external transport or user consumed it.

The ordinary call limit permits at most 64 nonclosing/recorded attempts and still allows one final close. Exhaustion cannot make closing unavailable. Failed or closed owners cannot tick, STOP again, replace their checkpoint, or silently resume.

A training or WSP update must occur after the entire epoch closes, using a new separately admitted checkpoint, binding and new owner. This candidate accepts only the already fixed original checkpoint; no future training API or revalidation shortcut is implemented.

## 5. Costs remain at their real phase

The original fourteen stream prices remain exactly 1/1048576 per declared unit; parent setup is not charged twice. The selector setup remains 1/64 and mask extra fees remain (1/128,1/64,1/64,1/32), in the original 00/10/01/11 order. Tick rate remains -1/64. This candidate additionally charges each named owner work unit at the same strictly positive 1/1048576 rate.

These are declared tariffs, not measured hardware prices. Constructor/load calls cover a declared call category; the byte counters count the explicit Python word-copy/hash/comparison operations, not every internal Torch allocator copy, memory-bus transaction or host instruction. Parent validation's original one-call accounting is preserved and is not described as free.

For P = 3583104 original parameter bytes, a successful owner's parameter-only work is:

| Operation | Actual phase | Declared bytes |
|---|---|---:|
| Loaded-checkpoint word copy/hash | RESTORE_SOURCE | P copy + P hash |
| Restore into private target storage | RESTORING | P copy |
| Restored-target word copy/hash | RESTORE_TARGET | P copy + P hash |
| Full loaded/target comparison | RESTORE_TARGET | 2P compared |
| Closing word copy/hash | CLOSING | P copy + P hash |
| Full current/initial comparison | CLOSING | 2P compared |

Thus explicit word copying is 3P, hashing is 3P, comparison input size is 4P, and original target copying is P: 11P = 39414144 declared byte units, before all other work. The two initial read passes are not mislabeled as a single physical read. Final copy/hash/comparison costs are accrued during CLOSING, never relocated into setup.

Per-operation guards still pay for 48 metadata records, module/callable metadata records, and actual configuration bytes. Original fast-state checks, memory reads, decoder work, retained outputs, all new evidence copying/hashing and source/input checks are separately retained. A parameter metadata record is not a byte-level content scan.

The ordinary output retains exact work started/completed and stage receipts. A failure's known completed fee is a subtotal, not a statement that unobserved failed work was free. The restoration journal supplies its actual copy prefix even if a subsequent check fails. That journal-retention error does not overwrite the original restore error.

The single new owner removes repeated full parameter scans, but the new restore/closure and retention fees can still make immediate STOP optimal. No savings, speedup, improved quality or nontrivial policy is asserted before the new actual records and a new backup calculation exist.

## 6. Original F/H and the current scope

The current mechanism qualification evaluates no target, F, H, risk root, critic or policy gradient. Each fixed address/mask action has p=1 in its deterministic conditional mechanics, so F(Y)=Y. Different actions are not atoms of one artificial random law.

For a future deterministic backup, use the original tick and every new action/closing fee at the actual phase:
H_target(V)=V_child-C_action-1/64, with STOP paying its actual terminal guard/closure fee. Both original H target labels remain distinct; no coefficient is silently relabeled. The already reviewed negative-H extension can be used only within its actual validated domain and bound contract. This package does not call it.

The input parent quality interval and fee accounting do not imply a complete stochastic net-payoff box. A genuinely random next-law requires its own same-law monotonic-density and full net-domain proof. Actual CPU word outputs are not declared exact-real outputs. A saved exact-word comparison is a mechanism check, not a new ideal-real error certificate.

Only the existing image and speech reconstruction plants are supported. The pair is not a newly established natural same-event multimodal dataset. Text and video generation, a trained actor for this state, differentiable owner training, and policy improvement remain outside this candidate.

## 7. Fixed new mechanism menu

E0 closes immediately and checks invalid image address, Boolean/object controls, in-episode checkpoint replacement, caller-dictionary mutation, foreign-thread observation, the 64-call limit and still-available close.

E1 performs image address24 then0. An additional fresh internally restored reference owner performs the same two actions using the unchanged original full parameter guards. Full generated state/output/memory words must agree. This is a new bounded reference arm, not an old request replay.

E2 performs image0 and speech127 in one joint tick and then verifies forced STOP from exhausted advance budget.

E3 performs 00 and then speech0, verifying that 00 consumes time without an advance and that the exhausted clock forbids another tick.

E4 corrupts only the fixed public binding and must fail before any model construction, restore or parameter-word scan.

E5 flips one actual low mantissa bit through a private parameter byte view after stream STOP and before closing comparison. The original finite word remains finite; all 48 tensors are still scanned, exactly one full byte sequence differs, and publication must be absent. This is an explicit privileged negative fixture, outside the production no-write premise.

E6 injects a fixed MemoryError after an immutable internal payload has been assigned but before ready publication. Its effect stays STARTED_OUTCOME_UNKNOWN, the partial payload presence is recorded, and no successful result is returned.

E7 makes the original generation-history append fail after an actual image body/decoder return and partial field commit. It retains new current state/output, appended memory history, missing generation-history append, original UNKNOWN commit markers, and a FAILED episode with no invented STOP or rollback.

Complete-path expectations are eight owners with models (seven cases plus E1's reference), one pre-model rejection, eight full restores, 384 target copy calls, 1152 actual full-word reads, 85994496 explicit parameter-copy bytes, eight completed body calls and eight decoder calls. The original two-layer body implies sixteen block invocations; no hook-based independent block counter is claimed.

A caller-owned receipt exists before each case, retains each returned public value and each closed private evidence tree before assertions, and attempts closing if an assertion fails. Real prefixes are retained rather than filled to the complete-path counts.

## 8. Execution boundary and source size

All nine new Python files are below 500 lines. Existing dependencies are preserved whole. The source package contains a runnable library and fixed qualification function, not a dispatched worker or new normal request.

The normal private provider still has its existing source/input/artifact/ownership caps. This candidate does not assert that a future assembled normal wrapper already fits those caps. The full original dependency closure is 131635 bytes, before new modules, binding, transport and physical guards. The eventual source assembly and output serialization must be measured against the normal caps without hiding code in compression or silently relaxing limits.

A future root-owned execution must bind all new and old source bytes before/after, the six exact inputs and original binding, actual interpreter/Torch/build/CPU/thread facts, bounded process lifecycle and complete private output preservation. It must not inherit the failed old handoff's result, a different account's ownership, or an unrelated test qualification.
