# Common-grid fee-prefix guard — implementation DRAFT

The mathematical claim is fixed by the source-reviewed CHARGE_CACHE_BRIDGE_THEORY_ZH.md. This new module implements only its sufficient common-grid condition. It has not been compiled or executed and has no test, CLI, owner, workflow or production registration.

## Source and input

The four dependency bodies are exact copies with origins in SOURCE_BINDINGS.json; no qualified core or other agent's file is modified. The new lib.rs resolves all four local copies explicitly. A capsule remains an externally authenticated input contract, not a proof that an original private file was loaded.

The guard requires the exact initial controller through the existing typed adapter: tick0, budget3, unbroken, no pending/history, +0 charges/elapsed and original defaults. It snapshots the full bounded controller and six public fee/duration fields before the semantic gates. It does not inspect the capsule's transition arrays, coordinates, mass, bank, model weights, hidden state or truth.

The certificate borrows the immutable original law. Its fields cannot be replaced through getters. Public prefixes are trusted caller-owned diagnostics; manufacturing or changing them is not cryptographic proof. Creating a new budget is not an authorized replay.

## Computation and sufficient decision

The only six RN calls are the source-shaped latency products L_t=RN(latency*duration_t). Each returned word is stored before finite/nonnegative or later exact gates. Seven original fee words (six READ, one REPAIR) and the six L_t are decoded by the unchanged wide dyadic reference.

For a nonzero canonical dyadic n*2^e, n is odd. The minimum e among those13 values is their largest common binary grid exponent. A zero value imposes no restriction; all-zero costs select k=0. All nonzero imported finite words have e>=-1074. Negative zero is numerically zero here and its original input/product word remains in the prefix.

Each slot adds L_t+max(read_price_t,repair_price) to the exact upper sum S. This conservatively includes at most one READ or REPAIR per tick, even where one is illegal. The guard returns the sufficient decision iff S<=2^(k+53) and S<=MAX_F64. Otherwise it returns NotEstablished. It neither changes a fee nor asserts that the actual legal paths violate equality.

The proof gives identical edge_fee words on all legal paths under the declared RN contract. It does not give identical cumulative charges, elapsed, public43, H, full fee traces, filtering, action values or NDU. Existing scalar-source correctness is still a premise until separately qualified.

## Exact success accounting

Outer wide calls are exactly36:

- zero constructor and REPAIR decode:2;
- six READ and six returned-L decodes:12;
- six max comparisons:6;
- six slot sums and six cumulative sums:12;
- lattice and MAX_F64 constructors:2;
- two final comparisons:2.

The six RN products have their own nested exact-work counters. Those counters are retained separately and are not hidden inside the36 nor double-counted with their parents. Integer bit inspection for the common exponent, public validation, copies and allocation consume real CPU but are not labelled wide arithmetic primitives.

The successful final gate compares counter deltas, so previously spent work is not reset. Default caps are64 outer exact attempts,6 literal attempts,4096 bits/exponent,1000000 outer limb iterations and64000 literal bit visits. These are explicit refusal caps, not observed CPU or wall-time guarantees.

An individual finite nonnegative cost is below2^1024. Even the conservative sum of12 such terms is below2^1028, with minimum source grid2^-1074; its aligned numerator needs at most2102 bits. The lattice limit has exponent k+53, at most1076; comparison alignment is bounded well below4096. This bounds the written exact expressions, not general rational products or memory allocation.

## Returned prefixes and refusal

Prefix stores original inputs, before/after counters, both zero and REPAIR values, per-slot decoded fee, actual RN product word, decoded L, max comparison and selected coefficient, term, cumulative sum, common exponent, both final limits/comparisons and decision. The actual scalar Work stores original operands, result/error and phase. Every returned arithmetic value is assigned to its retained slot before the next potentially failing arithmetic call.

Every Prefix field participates in the fresh-state check. Reentry sets only rejected_reentry and preserves earlier data. Invalid initial state, nonfinite/negative source fields, literal overflow, resource exhaustion or internal census failure returns Error with the input and partial values. NotEstablished is a successful calculation with a conservative insufficient condition; it is not a numerical failure.

There is no disk persistence, process deadline, fsync, restart, live checkpoint or crash recovery implementation. Allocation/process death remains an external owner issue. No current model or private fee has passed this guard.

## Deliberate exclusions

This source does not compute actual fee deltas on every original path, does not perform the all-action E(s) recurrence, and does not replace the original Oracle cache. Those are separate next steps if the sufficient guard is insufficient. It also leaves the original full-Bellman hybrid target, source-order85 module and all existing experiments unchanged.
