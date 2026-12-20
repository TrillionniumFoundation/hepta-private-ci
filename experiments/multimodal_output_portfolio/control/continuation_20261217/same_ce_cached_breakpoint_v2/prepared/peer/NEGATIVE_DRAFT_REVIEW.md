# Preserved negative static review of the first frozen v2 caller

Original caller: 7990fa857ba008df3ab6b80a1d6c998341100c56, 667 lines / 34293 bytes, SHA256 f92b64a16bf3d7672f140b7c762d42b8c322859cb031ba35fc350b95f1e118f1.
Original INPUT: 7c3c71ebff85b7e601234ed5f33cb846cefe9c1a. Frozen operator: 3b0171e0e2e7536327334c4da1776d69988c61f4.

This was a source review only. The reviewer did not execute the caller, old operator, DP, exp/log, model, AST/compiler, H or CI, and did not write a ref. This record is not a failed execution report.

## Deterministic interface blocker found by control_theory

The new primal() at source lines 153, 156 and 163 calls O.sdot(rr['terms'], x).
The pinned O.split_matrix() changes each original mapping triple (j,n,d) into a pair (j,Fraction(n,d)).
The pinned O.sdot() still expects original mapping triples and iterates `for j,n,d in terms`.
Therefore the first initialize() baseline primal call at source line 339 would fail on an equality row with a tuple-unpacking ValueError, before any new DP call.

The narrow repair is to sum `O.mul(coefficient, x[j]) for j, coefficient in rr['terms']` at those three sites, or use an explicitly pair-shaped helper. Do not change the original operator, mapping, mathematical constraints or historical files.

## Resource classification issue independently identified by ROOT

The new guarded_binary() combines type and 512-bit operand rejection under O.guard, and also uses O.guard for the 2048-bit temporary bound. O.guard rejects input/internal errors, whereas the declared finite arithmetic resource limit must produce O.Limited and UNKNOWN with any already verified prefix.
The repair should leave wrong types rejected and classify genuine arithmetic-size limits as O.Limited. This is a failure-semantics correction, not an assertion that an admitted in-domain input was observed to exceed either bound.

Both observations were sent to the author and ROOT before a final peer. The author owns the correction; this reviewer does not edit the scientific caller. All other conclusions must bind the eventual exact corrected source, and this first frozen caller remains historical.
