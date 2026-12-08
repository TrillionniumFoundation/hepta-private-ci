# Prospective numerical-safety successor for the fit53 B49 compiler

## Prior failure remains a failure

The original primary plan is `a56be2c2a4e0d38be362f70dc036998f195d8206dc9a66ffa8a02e5d579b8946`,
with source/input seal `66fd27bce4f7fbab8817eb77f06df7fc4bc11243c2cafd12d5da1eb42f4c5d95`.
Its single HiGHS solve found a numerical min-L1 proposal, but exact F64-word
readback rejected seven predefined-margin constraints. The largest violation
was about 3.94e-16. No approved candidate or native quality evaluation followed.
All original files, proposal words, results and failed checks remain unchanged.
That outcome is neither an affine-separability impossibility proof nor a native
action failure. This is a separately identified, prospective numerical compiler
successor; it does not relabel the primary as a success.

## Fixed correction and unchanged scientific contract

Keep the same actual fit53 checkpoint, 792 complete disclosed States, original
terminal-permutation target actions, 49 editable Belief words (4272..4319 and
4323), protected 4275 network words and all non-network fields. Keep exact
delta L-infinity <= 16 and delta L1 <= 128, including bias. Keep the final
acceptance margin **delta = 2^-20** and its conservative outward rounding.

The only solver change is a fixed **2*delta** internal margin on the same native
sigmoid transition words. Thus the numerical solver aims one extra delta inside
the final acceptance set. No acceptance threshold is relaxed. Use one HiGHS
min-L1 proposal solve, tolerances 1e-9 and time limit 60 seconds. No adaptive
retries, alternate margins, target changes, posterior fitting or model selection
are permitted in this successor. Numeric optimality is not an exact dual proof
of minimum edit norm.

The frozen input has no early m=0 equality constraints or m>=1 conflicts; assert
this actual-domain condition before solving. The Rust 1.95/glibc 2.43 sigmoid
boundary table from the original probe is reused byte-for-byte, retaining its
original plan identity, compiler and result hashes. Adjacent-word predicate
checks do not assert a proof of exp monotonicity over every F64 input. They are
proposal construction evidence; actual full native evaluation is mandatory.

After solving, serialize and reload the 49 F64 words. Check the **original delta**
acceptance constraints and both budgets with exact rational arithmetic on the
represented words. A violation rejects this successor with no repair/retry.
Publish the solver constraints separately from the final acceptance constraints.
Seal this plan, code and fixed inputs before the sole solve.

## Native qualification after strict acceptance only

Use the original source commit `1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414`.
The unchanged full Runtime CI binary is SHA256
`7bf3ea2506fd580ffd8849f3dfe26ce931578a9a2bb264977584aec5ee95c238`.
Extract only into a new isolated Linux task directory and verify its manifest
before execution. Run its normalized `weight_policy_semantic_roundtrip` with
radius 128, declared research cost 0 and minimum mean gain 0. Preserve the
complete actual receipt; verify the original input and inverse artifact hashes.
No live model or controller is changed.

The CI owner's generic policy guard does not expose every State's scores.
Therefore append only a qualification reader to an isolated copy of the exact
native `policy.rs`, using its existing internal `nodes`, exact legal selector,
normalized law and full policy comparator. No scorer, encoder, transition,
interval or decoder arithmetic may be replaced. Retain the original source
hashes, append-only patch, compiler identity and resulting executable hash.
This reader accepts only the full checkpoint and two public schedules, never
external hidden vectors, graphs, scores or expected actions. Compare its complete
internally generated State keys and actions against the fixed targets externally.

Require exact target-action equality on all 792 States and the original native
full normalized finite-DAG comparison. Compare all 4324 serialized network
words and prove that only the predefined 49-word domain changed; all other
4275 words and non-network JSON values must match. Report the actual number of
changed words, which may be fewer than 49.

Run two predetermined native reader controls: the original no-op head, and the
accepted candidate's 49 head words negated. The no-op must preserve every action
and have zero policy delta. The negated head must fail exact target-action
equivalence; its utility is measured, not used to choose a different control.
The generic artifact owner explicitly rejects zero-word patches, so a no-op
owner refusal is expected and is not confused with a model-quality result.

Only the actual candidate and fixed negated control may enter independent
immutable artifact roundtrips. Both restore regardless of quality outcome.
Report construction, compilation, solve, exact checking, native scoring/DP and
artifact operations separately. No process-crash compensation, continuous-state
proof, independent holdout, general NDU optimum or financial return is claimed.
The unchanged Continuation heads can still leave the independently diagnosed
OOD root WAIT opportunity unresolved.
