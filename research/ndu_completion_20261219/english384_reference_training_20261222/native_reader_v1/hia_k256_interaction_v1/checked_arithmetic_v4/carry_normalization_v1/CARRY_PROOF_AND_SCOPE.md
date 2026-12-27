# Checked-add carry normalization: exact scope and proof

Status: source-only candidate. No Python compilation, solver call, H start or target ELF execution by the author.

## 1. Fixed failed evidence

The original partition query is 8185 bytes, SHA256 06d27ccdb1ae22c71840515fb2076f3bb861ae56033f63e597c43a987c96d41a.
Its 431-byte diagnostic (SHA256 9021c6c20cdcc683c6bc9dee7702aeeb8ea93b0d6c8d6e3995df6221afb917eb) reports UNKNOWN/timeout, 39.61325948603917 seconds, solver_timeout_ms=39575. The original H and all retained files remain unchanged.
This query is terminal_pair_04_09. Its violation simplifies to true (Core abort versus machine return). The contradictory conjunct is in its path guard.

## 2. Exact original AST instance

Let q be a 47-bit word, and p a Boolean. In the failed query, q is the complete extract63:17 of a nested multiplication; p is the exact shared comparison appearing in both increments. Neither q's defining multiplication nor p's defining predicate is constrained by this rewrite.

Set a = Concat(0_17,q), b64 = If(p,0_64,1_64), b47 = If(p,0_47,1_47), s = a+b64 (64 bits).
The original source-level trap is T = ULT(s,a). The saved simplified split trap is
  Tsplit = Not(Or(Extract63:47(s) != 0_17, ULE(q,q+b47))).
The parser-side audit accepts only this exact AST shape, all widths, identical q in every position, identical p in both ITEs, and the same ordered constants 0/1. It requires exactly one match in assertion 3 of the original five assertions. It does not pattern-match arbitrary ULE or discard a carry term.

For all q,p, T = Tsplit = false. If q+b <= 2^47-1, low47(s)=q+b >= q and the ULE disjunct is true. The only remaining case is q=2^47-1 and b=1; then s=2^47, so the high extract is nonzero. Independently, the full 64-bit unsigned sum satisfies q+b <= 2^47 < 2^64; thus s equals its nonmodular sum and cannot be below a.

The claim that ULE(q,q+b47) alone is always true is false. At q=2^47-1,b=1, low47(s)=0. One fixed SAT query preserves this counterexample.

## 3. Generic source rule

For a bitvector term t, U(t) is an unconditional unsigned upper bound:
- A bitvector literal is bounded by its exact unsigned integer.
- ITE is bounded by the maximum of its two value branches; its predicate is not read as an assumption.
- ZeroExt has the child's upper bound.
- Concat combines child bounds using each child's own width: (Uhi << width_lo)+Ulo.
- Every other constructor, and every traversal/depth fallback, receives the full unsigned range 2^width-1.

Structural induction gives unsigned(t) <= U(t) for all valuations. Children may be correlated; independence is not needed. All host arithmetic uses unbounded Python integers. The procedure never inspects multiplication, predicates, source path conditions, ABI assumptions, measured inputs, shifts or extracts; an extract is simply an unknown word of its actual result width.

The checked-add source point retains value=normalized(a+b,typ). Only when U(a)+U(b) < 2^w, where w is the logical Core result width, may ULT(value,a) be replaced by false. This strict inequality also proves each operand fits w bits. Consequently no 64-bit carrier wrap or w-bit normalization wrap occurs. If the proof fails, the original ULT is returned without alteration. Equality with 2^w is not sufficient; max64+1 is the second fixed SAT counterexample.

The implementation checks its value AST equals the original normalized addition. It limits bound traversal to 128 visits/depth16 and certificate recording to 64 records/1 MiB; any exhausted recording budget retains the original trap. Unknown syntax never receives a speculative smaller bound.

## 4. Preserved refinement theorem and outcomes

Only the private Core checker source changes. The exact original Core document, object, ELF, x64 model, partition builder, all other dependencies, source identity inventory, loader/ABI assumptions and required refinement claims remain unchanged.
The original outcome() continues appending a row even for a false guard. No Core or machine terminal row is removed. The original six by twenty-nine cross product is retained: four initial obligations, three structural queries, 174 terminal cells = 181 queries.
Every admitted successful run must still retain and pass every one of those queries. Empty cells are submitted as UNSAT obligations; they are not silently pruned.

Each actual normalization records original operands and trap SMT, logical/carrier widths, both unconditional upper bounds, strict limit, replacement false, and an empty assumptions_added array. The original failed SMT remains pinned and retained. This evidence makes the change auditable; no asserted input-domain axiom is added to Z3.

## 5. Fixed bounded lemma execution

Four queries use the same identified Z3 4.15.4 runtime:
1. free q47,p: wide64 ULT(a+b,a), expected UNSAT;
2. free q47,p: XOR(split trap,wide64 trap), expected UNSAT;
3. free q47,p: not ULE(q,q+b47), expected SAT, with exact max47/one witness checked;
4. max64+1 with a non-strict range threshold, expected SAT.

No multiplication term occurs in these solver queries. Parsing the original SMT and verifying the exact instance is a bounded AST operation, not a replay of the original hard solver query. The parser audit substitutes the already proved false split term only in its diagnostic copy; it never edits the retained original query.

The lemma module also calls the new source bound/fold methods on the exact original AST instance and checks conservative fallbacks. It has 21 deterministic checks and four solver calls on a successful path. A mismatch, UNKNOWN, deadline or retention error fails the run and preserves completed files.
The lemma's shared work deadline is 12 seconds, each solver timeout at most 2 seconds, H30 seconds/512 MiB. Its actual result is still null.

## 6. Original artifact continuation

After Root accepts the lemma result and identical private source, the artifact continuation uses the same original five obligations and 181-query strategy, shared 60000 ms and H120 seconds/512 MiB. It uses new private source_carry_v1 and new artifact_carry_run_v1; original source_v1, source_partition_v1, artifact_run_v1 and artifact_partition_run_v1 remain.
The existing 40-query arithmetic tests are not replayed. Native Z3 runs in both proof stages; target ELF/compiled candidate instructions are never executed.

The bounded normalization removes the identified impossible overflow guard. It does not establish in advance that all remaining cells will complete within 60 seconds or that any new proof has passed.
