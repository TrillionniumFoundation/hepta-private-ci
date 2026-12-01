# Independent reference and analytic witnesses (source design only)

## Shared input, independent algorithms

Both implementations receive exactly the same fixed public law values, but the reference is not allowed to consume the candidate Program, native coefficient book, node list, computed mass, action Q or winner. It first completes its own full tree, indexed by the ordered path of (action,outcome) symbols, and seals its complete records. Candidate wire parsing/comparison occurs afterwards. Candidate/reference equality is not asserted until both complete results and their work are retained.

The independent Python controller records tick, remaining read budget, broken sensor, pending(source,due), successful observation history, last symbol/reliability, and exact public elapsed/charge representation. Explicit action legality is STOP/SUBMITs always; WAIT before6; READ before6, budget>0, unbroken, no pending and due<=6; REPAIR before6 only when broken. A READ starts a request and consumes its budget. Every continuation advances exactly one tick. At a due boundary the separate outcomes are Failure, Success0, Success1; no other boundary emits observations. Failure sets broken, success records the actual due-slot reliability, REPAIR clears only broken. Physical mass always evolves by the supplied table.

For each node, the reference computes terminal p by forwarding a fresh copy of current m through the remaining tables; Q0=0,Q4=b-2p,Q5=2p-b. For each legal continuation it computes its fee and independently derives children. NoDue carries b; Failure scales mass and b byf; Success multiplies advanced mass by(1-f)E_y and sets b to that sum. Each branch contributes V(child)-fee*b(child). Sum branches exactly; select the smallest action ID among exact maxima. A zero child chart is evaluated with the same remaining structure.

No common-Markov-key cache is used. Terminal forecast recomputation and row-sparse forward propagation intentionally differ from the native shared-backward coefficient/dense-column calculation. This costs additional reference work that must be recorded, not labelled free.

## Fee class A: exact grid

Latency products in slot order are(1,2,3,1,2,3)/64. The maximum of each read price and repair price gives(2,2,2,3,2,2)/64. Every reachable charge, extra fee, latency addition and returned edge fee is therefore an exact integer multiple of1/64 with total coefficient at most25. The reference can compute all five source charge-trace words by integer arithmetic and exact integer-to-binary64 encoding. It does not reset accumulated charges even though edge-fee independence follows.

## Fee class B: finite rounded case table

Let epsilon=2^-60. At most six continuations occur. Before any large fee, charges are k*epsilon with0<=k<=6. The only large READ fees are1 at slot0 and1/2 at slot4; each can occur at most once. Once any large fee is paid, charges are one of1/2,1,3/2 and adding one epsilon cannot change the binary64 word.

The lower-neighbor spacing matters when the source returns RN(after-before). Just below1/2, the half-ULP is2^-55=32epsilon; just below1 it is2^-54=64epsilon. Because k<=6, RN(1/2-k*epsilon)=1/2 and RN(1-k*epsilon)=1. Adding k*epsilon to a large fee is also strictly inside the relevant upper half-ULP. None of these cases is a rounding tie.

Thus the independent table is:

| Before charge | Extra fee | After charge | Returned edge fee |
|---|---|---|---|
| k*epsilon |0|k*epsilon|+0|
| k*epsilon |epsilon|(k+1)*epsilon|epsilon|
| k*epsilon |c in{1/2,1}|c|c|
| large A |0 or epsilon|A|+0|
| large A |c in{1/2,1}|A+c|c|

Rows whose second large fee would duplicate its fixed slot are unreachable and not invented by the reference. Latency is+0 and elapsed increments exactly by1. WAIT omits the extra-add operation but returns the same after charge and+0 edge fee. All selected source-return words can be produced by exact integer word encoding, not host floating arithmetic or the production RN implementation.

The fee-alias witness must use root READ delay1 and a success outcome. Failure would mark broken, and a delay2 request would remain pending; either would make the proposed next READ illegal. With Success0 at tick1, a legal tiny READ rounds its fee to+0 after prefix1, whereas the hypothetical zero-prefix fee isepsilon. The control checks the real full-prefix path and retains the contrast as a closed analytic fact; it does not run a second zero-prefix Bellman problem.

## Non-normalized and zero-chart witnesses

At root, T0 preserves all rows except negative coordinate0, whose coefficient is1-2^-40. With m0=1/2,m32=1/4,b=1, root WAIT yields mass total3/4-2^-41 and still b=1. Root READ's three child b values sum to1/4+(3/4)(3/4-2^-41)=13/16-3*2^-43, so charging the parent b instead of each branch b is observably wrong.

On the path READ/Success0, READ/NoDue, WAIT/Success0, slot1 swaps the sole remaining negative mass onto coordinate32 and slot2's perfect observation0 eliminates it. The returned chart is(0,0), not a division error, normalization request or prunable omitted tree. Every later legal action then has exact Q=0 and lowest-ID winner0. This is a distinct full-path activation even if its controller resembles another branch's controller.

## No premature hardcoded scalar answer

Root values and complete Q arrays have not been computed in this design. They will come from the single independent reference invocation for each fixed case and be saved before comparison. The analytic witnesses above are hand derivations, not a claim that any implementation passed. Expected path completeness, literal fee table, branch identities and zero-chart equalities are fixed now and cannot be fitted to returned answers.

The reference's operation budget and failure prefix are part of the upcoming owner contract. Fraction CPU, serialization, parser work, copying and hashing are additional real costs. No private model, old DP graph, provider or prior qualification controls are required.

## Coordinate authority in this draft

The independent reference must hard-code/validate the original stored grid order before constructing its positive mask: interior index i=0..30 has(i-15)/16; index31 is-1 and32 is+1. The positive mask is{16,...,30,32}, not a contiguous suffix17..32. Source-specific grid admission is a required first barrier, not a generic33-dimensional test.
