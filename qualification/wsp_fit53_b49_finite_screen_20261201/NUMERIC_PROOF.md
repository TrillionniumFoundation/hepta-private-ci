# Exact arithmetic and bounded-work notes

This is an implementation of the already reviewed support1/support2 screen. It does not add a solver or modify any original threshold, margin, RHS or radius.

## Integer representation

For a finite binary64 word let E be its exponent field and F its fraction field. Let k=F if E=0, otherwise k=2^52+F, and s=max(0,E-1). Its exact value is

v = (-1)^sign * k * 2^s / 2^1074.

This also covers subnormals and both zero signs. No floating multiplication, logarithm, square root or transcendental is needed to form its exact value or squared norm.

Define N(h)=sum(k_j^2*2^(2s_j)), so ||h||^2=N(h)/2^2148. Define Q similarly for all147 original Q words. The original ball radius squared is Q/2^2150. For a positive saved RHS let b_units=b*2^1074. Then the single-row exclusion is precisely

(b_units^2 << 2150) > Q*N(h).

The strict inequality is essential: equality does not exclude the closed ball. The necessary squared radius is b_units^2/N(h), retained as an exact reduced rational.

Two rows with the same complete H bytes and opposite signs cancel exactly. For lambda=(1,1), alpha=(b_units_i+b_units_j)/2^1074. Only alpha>0 is a Farkas contradiction. The screen chooses the maximal saved RHS per sign within each exact-H group, with original-index tie breaks, and reports the first lexicographic pair *among these fixed extreme pairs*. It does not enumerate arbitrary pairs or search multipliers.

## Integer sizes and reuse

Every finite F64 word has |v*2^1074|<2^2098. With147 terms, Q<2^4204. For the authenticated H in[-1,1], N(h)<=49*2^2148<2^2154. Therefore:

- the positive single-row left comparison has fewer than6346 bits;
- its right comparison has fewer than6358 bits;
- comparing two candidate squared-radius ratios needs fewer than6350 bits;
- a pair alpha numerator has fewer than2099 bits.

The16384-bit cap thus has a large analytical margin. Every explicit integer product/add/shift is checked before allocation and after the operation. Fraction is used only to reduce already bounded reporting ratios; it is not used49 times per repeated row.

Each distinct392-byte H row is normalized once. At most14413 distinct selected H rows occur, so at most49*14413+147=706384 square terms are needed, including Q147. The19060 row loop and its group pass are fixed; they do not call a projection, spectral routine, optimizer or adaptive search. Raw key payload is bounded by392*14413 bytes. Python object overhead is not claimed to be a hard256MiB bound: the unchanged ordinary owner retains its2GiB address-space cap and reports actual RSS. The60CPU/75wall limits remain a proposed bounded execution, not a measured performance claim.

## Input and scope gates

The loader authenticates all original archive bytes, original32 H slices, graph state order,23 original cached arrays per selected world, and each old action's masked argmax from the stored score words. It rebuilds the *bytes* of sign*H in SYSTEM order by exact sign-bit changes and requires the original complete A SHA. It never re-evaluates log1p or RHS.

The Q147 radius comes from the authenticated original4x49 head and is bound to the same historical head SHA. Original weights are only read as JSON words. No model object, encoder, head forward, graph or DP is constructed or evaluated.

Semantic alias annotations require original nonzero true terminal rewards of opposite signs, legal STOP/4/5, old terminal actions, and identical H under the fixed deterministic shared-score source. Zero truth supplies no required direction. A semantic certificate concerns the all-old-terminal-oracle target; it does not rule out a weaker partial safe improvement. Proxy-only Farkas/radius conclusions do not become necessary statements about every good F64 B49 policy.

## Failure retention

Input authentication must finish before the screen starts. Source/protocol DRAFT gates precede all private archive reads. A prefix journal is fsynced at each input stage and every256 single rows. The current strongest witness and current first pair/semantic witness are also retained in the in-memory failure result immediately after discovery. On a cooperative error, final RESULT saves this latest prefix without a new model calculation. A hard termination can preserve only the last fsynced prefix and the owner's observed termination/cost.

The ordinary owner is reused unchanged. It is a normal bounded numerical child lifecycle, unrelated to the halted private interruption/authentication-recovery work. Unknown writer termination forbids output traversal or retries. A complete inner mathematical result alone is not an outer success receipt.
