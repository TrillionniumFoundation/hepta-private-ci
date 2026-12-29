# Full-width squared-charge consumption in two u64 limbs

Date: 2026-12-29, America/New_York.

This delivers an exact mathematical derivation, a 26-instruction HIA candidate,
and deterministic Python verification. **No HIA tool was called. Core admission,
machine emission, independent native lowering refinement and native execution
remain unverified for this candidate.** The current independent Safe Core guide
reported by the root task does not list shifts; the three shift instructions
below therefore remain a concrete native-proof scope question, not a presumed
capability.

## ABI and intended semantics

\[
(\mathrm{hi}:u64,\mathrm{lo}:u64,\delta:u64,\mathrm{part}:bool)\to u64.
\]

The original remaining budget is \(B=2^{64}\mathrm{hi}+\mathrm{lo}\).
The charge is the **complete** integer square \(S=\delta^2\), for
\(0\le\delta\le2^{64}-1\). If \(B<S\), either value of `part`
must abort. Otherwise `part=false` returns the low limb of \(B-S\), and
`part=true` returns its high limb. The caller invokes both with the
same original `hi,lo,delta`; both calls are read-only.

This covers the magnitude of the difference between any two signed 64-bit
coordinates, including
\[
|(-2^{63})-(2^{63}-1)|=2^{64}-1.
\]
The caller must compute that magnitude without prior signed overflow. Computing
the coordinate difference is not part of this ABI.

The candidate is
[consume_edit_budget_u128.hepta](consume_edit_budget_u128.hepta).
It uses seven constant instructions plus nineteen arithmetic/comparison/select
instructions: **26 operations, one return terminator**, below 64 even if the
return is counted. It uses only u64 values and Boolean flags, with a single
scalar u64 result.

## Exact square decomposition

Write
\[
\delta=a+2^{32}b,\quad
a=\delta\bmod2^{32},\quad b=\lfloor\delta/2^{32}\rfloor,
\]
so \(0\le a,b\le q=2^{32}-1\). Set
\[
t=ab,\quad aa=a^2,\quad bb=b^2.
\]
Each multiplication fits u64 because
\[
q^2=2^{64}-2^{33}+1<2^{64}.
\]
The HIA candidate uses wrapping multiplication, but no wrap can occur in these
three products. This choice does not truncate \(\delta^2\); it multiplies the
bounded halves.

Since
\[
\delta^2=aa+2^{33}t+2^{64}bb,
\]
split \(t=2^{31}q_t+r_t\), where
\(q_t=t\mathbin{\mathrm{>>}}31\) and
\(r_t=t\mathbin{\&}(2^{31}-1)\). Then
\[
2^{33}t=2^{64}q_t+2^{33}r_t.
\]
Thus the cross term has limbs
\[
t_{\rm lo}=r_t\,2^{33},\qquad t_{\rm hi}=q_t.
\]
The left shift fits:
\(t_{\rm lo}\le(2^{31}-1)2^{33}=2^{64}-2^{33}<2^{64}\).
All shift counts are fixed 31, 32 or 33, strictly below 64.

Define
\[
p_{\rm lo}=(aa+t_{\rm lo})\bmod2^{64},\qquad
c=\mathbf1[p_{\rm lo}<aa].
\]
Both summands are u64, so their sum has at most one carry. For nonnegative
u64 summands, the wrapping result is less than the first summand exactly when
that carry occurs. Therefore
\[
aa+t_{\rm lo}=p_{\rm lo}+2^{64}c,
\]
and
\[
p_{\rm hi}=bb+t_{\rm hi}+c,\qquad
\delta^2=2^{64}p_{\rm hi}+p_{\rm lo}.
\]
The two Boolean-to-integer conversions use `select(flag,one,zero)`,
not an undocumented cast.

### Why both checked phi additions are safe

The intermediate bound is essential; merely saying that the final square
fits u128 does not by itself justify arbitrary reordered intermediates.
Here the particular order is bounded directly:

\[
t_{\rm hi}\le
\left\lfloor\frac{2^{64}-2^{33}+1}{2^{31}}\right\rfloor
=2^{33}-4.
\]
Together with \(bb\le2^{64}-2^{33}+1\), this gives
\[
bb+t_{\rm hi}\le2^{64}-3.
\]
Adding \(c\in\{0,1\}\) then gives
\[
p_{\rm hi}\le2^{64}-2<2^{64}.
\]

Consequently both `int.add.checked(bb,thi)` and its subsequent checked
carry addition are safe for **every** valid u64 delta. Neither relies on the
budget being sufficient.

At the maximal delta \(2^{64}-1\), the bounds are attained:
\(t_{\rm hi}=2^{33}-4\),
\(bb+t_{\rm hi}=2^{64}-3\), \(c=1\),
\(p_{\rm hi}=2^{64}-2\), and \(p_{\rm lo}=1\).
The largest square is
\[
(2^{64}-1)^2=2^{128}-2^{65}+1,
\]
not the wrapping u64 value 1.

## Exact checked budget subtraction

Let \(H=\mathrm{hi}\), \(L=\mathrm{lo}\), and define
\[
r_{\rm lo}=(L-p_{\rm lo})\bmod2^{64},\qquad
b_{\rm sub}=\mathbf1[L<p_{\rm lo}].
\]
Then
\[
B-S=
2^{64}(H-p_{\rm hi}-b_{\rm sub})+r_{\rm lo}.
\]

The high part is evaluated with two checked subtractions:

1. \(h_0=H-p_{\rm hi}\), checked.
2. \(r_{\rm hi}=h_0-b_{\rm sub}\), checked.

They succeed exactly when \(H\ge p_{\rm hi}+b_{\rm sub}\). This is equivalent to
\(B\ge S\): either \(H>p_{\rm hi}\), or \(H=p_{\rm hi}\) and \(L\ge p_{\rm lo}\).
If \(H<p_{\rm hi}\), the first check aborts. If
\(H=p_{\rm hi}\) but \(L<p_{\rm lo}\), the second aborts. No valid sufficient
budget is rejected, and no insufficient budget returns a limb.

The high checks are placed before the final part selection. A low-limb request
cannot skip them. The specification of the eventual native artifact must
preserve these traps for both part values; a native optimization that returned
a wrapping low limb on an insufficient budget would fail the contract.

For \(\delta=0\), both limbs are unchanged. For \(B=S\), both are zero.
For \(B=2^{128}-1\), \(\delta=2^{64}-1\), the returned pair is
\((r_{\rm hi},r_{\rm lo})=(1,2^{64}-2)\).

## Read-only pairing and cumulative use

There are no buffer, memory-write, call, allocation or external-effect
instructions. The declared effect is only `trap`.
Both limb calls consume the same immutable scalar snapshot. They must not be
implemented by writing the first returned limb into a shared budget and then
calling the second against that changed budget.

The caller combines the pair only after both calls succeed. Existing owner
transactions must handle any publication or vector-wide atomicity. This
research component does not introduce an operation journal or Rust production
path.

For a sequence of magnitudes \(\delta_1,\ldots,\delta_n\), induction gives
\(B_k=B_0-\sum_{i=1}^{k}\delta_i^2\) while each call succeeds. Since charges are
nonnegative, a one-unit-short aggregate budget must eventually abort. Successful
coordinate checks do not themselves authorize publishing a partially completed
model edit.

## Independent verification

Run:

```text
python verify_reference.py --output <new-verification-directory>
```

[reference.py](reference.py) contains two deliberately different computations:

- The candidate model uses the specified 32-bit split, wrapping low arithmetic,
  explicit carry/borrow and checked high arithmetic.
- The oracle forms one arbitrary-precision \(B\), computes `delta ** 2`,
  subtracts it once, and extracts the result limbs.

The verification harness additionally evaluates the actual written 26-operation
instruction list using a small restricted text model. That model is not the HIA
frontend, Core admission, or an independent native proof engine. Its purpose is
to catch discrepancies between the delivered text and the arithmetic model.

Tests cover powers of two and adjacent values across all 64 delta bits; budgets
at, below and above the exact square; low-limb borrow boundaries; random full
u64 deltas/full u128 budgets; exact, one-below and one-above random thresholds;
both part values on every case; strict ABI range checks; repeat/order independence;
and six concrete negative controls. The latter catch:

- Truncating delta to u32.
- Truncating its square to u64.
- Omitting the square's low-addition carry.
- Omitting the budget-subtraction borrow.
- Returning a low limb despite high-limb underflow.
- Returning a low limb despite the final borrow underflow.

Inputs and outputs use decimal strings in JSON to avoid double-precision
rounding. Boundary vectors, prospective native vectors, the random generator
seed and complete-stream digest are retained. Native vectors are explicitly
marked **unexecuted**.

## Original R1 six-delta fixture

The exact recovered fixture is from Hepta commit
`3d8ce02eb958e388e4b8662e5f8917c68d1107f8`,
`research/decentralized_cell_20261228/results/rust_probe_v2.json`,
Git blob `10e6bacdbd804fa2c47abd78ec9ad3142a2ec04e`.
The harness verifies that blob and derives the magnitudes from its original
anchor/weight arrays:

\[
[887683,\;6879546,\;11495500,\;13759092,\;1775367,\;10563432].
\]

The starting squared budget is \(18014398509481984\), the total exact charge
is \(484313290792382\), and the remaining budget is
\(17530085218689602\). Both returned limbs agree with the direct integer
calculation at every step. Starting instead at total charge minus one aborts
at coordinate index 5 for both part values.

These are rechecks of the original numeric fixture, not new training,
new users, new native execution or new R1 source qualification.

## Source contract and remaining native-width obstacle

The candidate spelling follows the retained
[assembly grammar](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d8ce02eb958e388e4b8662e5f8917c68d1107f8/tools/hcsn/hia_q30_boundary_20261222/contracts/assembly_grammar.md)
and
[opcode catalog](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d8ce02eb958e388e4b8662e5f8917c68d1107f8/tools/hcsn/hia_q30_boundary_20261222/contracts/opcodes.json),
whose Core catalog lists const, checked shifts, wrapping multiplication,
checked additions/subtractions, bit.and, compare.lt and select.
The older [q24 example](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d8ce02eb958e388e4b8662e5f8917c68d1107f8/tools/hcsn/foundation_20261227/hia/q24_lerp.hepta)
also demonstrates the const and checked-right-shift syntax.

Historical catalog inclusion is not current native support. The root task's
current independent Safe Core guide does not list shift/division proof support.
This candidate contains two `int.shr.checked` and one
`int.shl.checked`; they may be admitted/emitted while an independent
native proof correctly returns unsupported. No profile, allowlist or verifier
was changed. The existing u64/u32 kernel's proof does not transfer to this
u128/u64 candidate.

Root should retain the first actual admission/emission/refinement/execution
result under its own current context. Test insufficient budgets for **both**
part values and check the final linked image separately from object-level
behavior. If the selected independent proof profile cannot validate shifts,
that remains an explicit blocker even if bounded execution vectors pass.
