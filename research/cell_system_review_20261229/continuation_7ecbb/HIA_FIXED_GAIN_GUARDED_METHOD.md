# Guard-dominated fixed-gain Core candidate

This candidate changes eleven `int.add.checked` instructions of the frozen
53-operation linear Core to `int.add.wrap`. No operand, instruction position,
guard, comparison, selection, return, function signature or required qualification
claim changes. The module is `cell_fixed_gain_guarded_v1`; the exported function
remains `cell_fixed_gain_step(x,y,qx,qy,mode,noise) -> u64`.
There are still 53 operations, within the unchanged 64-operation limit.

This proof concerns Core semantics. A completed native build or a completed
validation job does not establish `lowering_refinement`; the independent
validator must still produce that claim for the exact emitted artifact.

## Domain and dominance

Let `W=2^64-1`, `S=2^32-1`, `Q=2^29-1`, and `N=2^30-1`.
All parameters are unsigned 64-bit words. The six original checked-subtract
guards, in their original order, require

`x<=S`, `y<=S`, `qx<=Q`, `qy<=Q`, `mode<=1`, `noise<=N`.

These checks remain at operation indices 13 through 18, counting from zero.
The original mode predicate and witness checks also retain their positions:

- `8*qx` cannot wrap because `qx<=Q`; checked `rx=x-8*qx` rejects underflow,
  and checked `7-rx` requires `rx<=7`.
- The identical sequence for `qy` establishes `0<=ry=y-8*qy<=7`.
- Together these conditions establish the unique witnesses
  `qx=floor(x/8)` and `qy=floor(y/8)`.

The last such guard is operation 25. The first changed addition is operation 27.
There is one straight-line basic block, so every changed addition is dominated
by all ten original checked subtractions. A failed guard terminates with a trap;
none of the changed additions is then evaluated. In particular, the quotient
guards still precede the wrapping multiply, excluding aliases such as `2^61`.

The builder pins the complete original Core and linear builder identities,
checks that all ten named guards precede each replacement, and permits only
the eleven named additions below. The other 42 operations remain unchanged.

## Every replaced addition

The original select chooses `qx` or `qy` for `base_extra`, and `rx` or `ry` for
`numerator_extra`. Its operands have already passed the witness guards. Each
carry unit is selected from the constants zero and one.

| Output | Exact pre-wrap integer sum | Dominating facts | Maximum |
| --- | --- | --- | ---: |
| `base_common` | `4*qx+qy` | `qx,qy<=Q` | 2,684,354,555 |
| `base` | `base_common+base_extra` | previous row; selected quotient `<=Q` | 3,221,225,466 |
| `numerator_common` | `4*rx+ry` | `rx,ry<=7` | 35 |
| `numerator` | `numerator_common+numerator_extra` | previous row; selected residual `<=7` | 42 |
| `carry_1` | `unit_0+unit_1` | each unit is 0 or 1 | 2 |
| `carry_2` | `carry_1+unit_2` | previous carry bound; unit `<=1` | 3 |
| `carry_3` | `carry_2+unit_3` | previous carry bound; unit `<=1` | 4 |
| `carry_4` | `carry_3+unit_4` | previous carry bound; unit `<=1` | 5 |
| `carry_5` | `carry_4+unit_5` | previous carry bound; unit `<=1` | 6 |
| `rounded` | `base+carry_5` | `base<=6Q`; carry `<=6` | 3,221,225,472 |
| `answer` | `rounded+noise` | previous row; `noise<=N` | 4,294,967,295 |

Every sum is nonnegative and strictly less than `2^64`. Therefore reducing it
modulo `2^64` preserves its value, while its previous checked-add overflow branch
was unreachable. These are valid bounds for both mode values. They do not rely
on a particular workload sample or on the smaller graph-experiment noise range.

For any accepted six-word input, induction over the unchanged instruction order
shows equal intermediate values and equal final results. For an input outside
the accepted domain, one of the unchanged guards traps before any replacement.
Thus return values, accepted inputs and rejected u64 inputs agree over the
complete ABI domain, not only the 512 qualification cases.

The strict comparisons `numerator > 0,8,16,24,32,40` are unchanged. On `[0,42]`,
their selected units sum to `ceil(numerator/8)`. Consequently the result remains

`ceil(((4+mode)*x+(2-mode)*y)/8)+noise`.

The trap effect remains in the function declaration because its domain and
witness guards can still fail. Removing or weakening those guards would
invalidate this transformation. For example, if `check_noise` is changed to
wrapping subtraction, input `(8,0,1,0,0,W)` returns `3` with the new final wrap
addition; the original final checked addition traps. The candidate retains that
guard and rejects this input before evaluating either addition.

## Fixed inputs and regression evidence

`workload.json`, `objective.json`, `cost_policy.json` and `CONTRACT.json` are copied
byte for byte from the frozen linear input directory. No workload generation,
budget, profile, validator or selection policy is changed.

The new tests use actual modulo-`2^64` arithmetic, compare all frozen cases with
both predecessor programs in the existing checked-operation interpreter, and
compare 1,280 residue/quotient/noise boundary combinations with a separate integer
formula. Execution traces check the
pre-wrap upper bounds and rejection before the replaced operations. Mutants
weaken the noise or quotient guards and change strict carry comparisons;
their incorrect behavior is observed rather than assumed.

Command:

```bash
python3 -B -m unittest discover -s tools/hcsn/cell_graph_20261229 -p 'test_hia_fixed_gain_guarded.py' -v
```

The original 52-operation and linear 53-operation files remain frozen. This
candidate adds no native or RSI qualification claim. The exact input identities
are recorded in [the candidate manifest](graph_gain/hia_fixed_gain_guarded_inputs/SOURCE_MANIFEST.json).
