# Integer-mask fixed-gain Core candidate

This candidate replaces only the guarded candidate's mode predicate and two
coefficient selections. It preserves the exported six-u64-word function
`cell_fixed_gain_step(x,y,qx,qy,mode,noise) -> u64`; its distinct module is
`cell_fixed_gain_masked_v1`. The change is `53 + 2*(3-1) = 57` operations, within
the unchanged 64-operation budget.

The qualification objective still requires all four original claims, including
independent `lowering_refinement`. Fewer source-level selections do not establish
fewer decoded machine paths, a successful proof, or a native workload pass.
Those outcomes must be measured for the exact candidate by the existing pipeline.

## Complete-domain equivalence

Let `W=2^64-1`. All operands of the new instructions are integers of type `u64`.
The existing checked subtraction `1-mode` still occurs before the new mask,
and therefore restricts any execution that reaches it to mode zero or one.
The mask is computed with genuine unsigned modular subtraction:

`M = (0-mode) mod 2^64`.

| Checked mode | Mask word | `v XOR ((u XOR v) AND M)` |
| --- | --- | --- |
| 0 | 0 | `v XOR 0 = v` |
| 1 | `W`, all 64 bits set | `v XOR (u XOR v) = u` |

This identity holds for every pair of unsigned 64-bit words `u,v`, bit by bit.
For mode one the mask subtraction deliberately wraps from `-1` to `W`; this
wrap is required semantics, unlike the internal additions whose bounds made
their overflow branches unreachable. No boolean-to-integer cast is introduced.

The program applies the identity to `(qx,qy)` for `base_extra` and `(rx,ry)` for
`numerator_extra`. Both values therefore agree exactly with the old
`select(mode>0,u,v)`. Each replacement uses two `bit.xor` instructions and one
`bit.and`; their inputs and results are all u64 words.

All other 50 operations are retained from the frozen guarded Core. In particular:

- The six original range guards require `x,y<=2^32-1`, `qx,qy<=2^29-1`,
  `mode<=1`, and `noise<=2^30-1`.
- The two checked differences and two residual guards establish the unique
  witnesses `qx=floor(x/8)` and `qy=floor(y/8)`, with `rx,ry` in `[0,7]`.
  The quotient guards still precede multiplication, excluding wrap aliases.
- The six strict carry comparisons and six carry selections are unchanged.
  All eleven guarded additions and their no-overflow bounds are unchanged.
- The return, function effects, parameter types and order are unchanged.

After the unchanged guards succeed, the selected quotient is at most `2^29-1`
and the selected residual is at most 7. Thus the prior bounds remain valid:
`base<=3,221,225,466`, `numerator<=42`, `carry<=6`, and `answer<=2^32-1`.
The final value remains

`ceil(((4+mode)*x+(2-mode)*y)/8)+noise`.

For an invalid input, the same checked-subtract guard still traps before the
coefficient bit operations. An invalid mode traps before even the mask is
computed. The replacement has no new trap or resource effect. The original
and candidate therefore have equal returns and equal rejection over all six
u64 input words, including values outside the intended numerical domain.

## Negative evidence and fixed data

The tests include two in-domain counterexamples to the incorrect mask `M=mode`.
Input `(16,0,2,0,1,0)` should return 10 but returns 8 with that mask, exposing
the quotient selection error. Input `(2,0,0,0,1,0)` should return 2 but returns
1 with that mask, exposing the residual selection error.

Removing the mode guard changes the acceptance domain. For example,
`(16,0,2,0,2,0)` must trap, but the mutant returns 10. Additional forbidden
modes include 3, `2^32`, `2^63` and `W`. These are deliberately bad variants;
the actual candidate retains the guard.

The new test interpreter reduces integer and bit results modulo `2^64`.
It compares all 512 frozen cases with the original and guarded programs and
checks 1,280 complete-residue/extreme-quotient/noise combinations against an
independent integer formula. A separate isolated fragment uses the actual new
instructions to check all 64 bit positions and alternating full-word patterns.
That fragment tests instruction semantics; it does not enlarge the production
function's accepted input domain or alter the qualification workload.

The builder pins the guarded builder, manifest and Core before transforming
the program. `workload.json`, `objective.json`, `cost_policy.json` and
`CONTRACT.json` are copied byte for byte; no validator, profile, budget or data
is changed. The predecessor files remain frozen.

```bash
python3 -B -m unittest discover -s tools/hcsn/cell_graph_20261229 -p 'test_hia_fixed_gain_masked.py' -v
```

Exact identities are recorded in
[the input manifest](graph_gain/hia_fixed_gain_masked_inputs/SOURCE_MANIFEST.json).
This local Core argument makes no native qualification or RSI claim.
