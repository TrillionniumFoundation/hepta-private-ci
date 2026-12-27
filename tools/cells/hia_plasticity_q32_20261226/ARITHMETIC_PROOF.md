# Executable arithmetic proof obligations

`prove_arithmetic.py` mechanically checks the arithmetic argument in
`NUMERICAL_CONTRACT.md` for the exact retained HIA assembly and Core bytes.
It requires `z3-solver==4.15.4.0`. The retained run checks all 27 obligations;
every SMT obligation is the unsatisfiability of a negated universal claim.
No sampled input establishes these claims.

```bash
python3 -m pip install z3-solver==4.15.4.0
python3 tools/cells/hia_plasticity_q32_20261226/prove_arithmetic.py \
  --kernel-dir tools/cells/hia_plasticity_q32_20261226 \
  --out /tmp/hepta-q32-arithmetic-proof
```

The output directory must be new. It retains the SMT-LIB query for each
solver obligation, the solver result, its time limit, the source bindings,
and a result manifest. A counterexample or an unknown/timeout result fails
the run. Different source or Core bytes are rejected before verification.

## Why the lemmas compose

1. Signed-to-unsigned wrapping followed by optional unsigned negation gives
   the mathematical magnitude for every i64 input, including `i64::MIN`.
   Division and remainder by `2^32` reconstruct both magnitude limbs.
2. Exact polynomial normalization proves the two-limb product expansion.
   Product bounds follow from
   `A*B-x*y = (A-x)*B + x*(B-y)` with nonnegative factors. Concrete integer
   interval bounds establish that each limb product fits u64 and that the
   Rust reference's signed product fits i128.
3. SMT proves that all intermediate additions fit u64 and that the carried
   high/low limbs equal the exact unsigned quotient. The four products are
   independent bounded variables here, a superset of actual limb products.
   Thus no input relationship is assumed merely to make a query easier.
4. Both asymmetric magnitude guards reject exactly the out-of-range
   quotient. Composition after the first guard cannot overflow u64.
   Wrapping restoration returns `-Q`, including zero and `i64::MIN`.
   Four polynomial sign identities complete the signed-product cases;
   applying the sign to the nonnegative quotient is division toward zero.
5. The retained Core is checked for the three ordered multiplication calls
   before the bounds comparison. Under Core's sequential trap semantics,
   an earlier overflow remains observable even if a later factor is zero.
   Separate SMT obligations establish inclusive clamp bounds, preservation
   of values already in the interval, and nearest-interval-value behavior.

## Scope of this result

The checked argument depends on the documented HIA primitive semantics,
the reviewed mapping from the pinned Core to these lemmas, ordered integer
arithmetic, and the correctness of Z3 and the checker. The SMT/polynomial
results are not independently proof-kernel checked. The checker does not
symbolically execute the final ELF, prove its loader/ABI/compiler, prove
the whole generator or establish model utility. The independent native
machine-refinement blocker therefore remains open. `qualify_native.py`
provides the separate, finite executed-image evidence.

The workspace was full during the first dependency installation attempt.
No proof was run in that failed installation. The successful run used an
isolated temporary dependency directory and the unchanged pinned kernel.
