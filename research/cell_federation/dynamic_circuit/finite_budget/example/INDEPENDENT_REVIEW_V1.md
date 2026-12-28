# Independent exact-arithmetic check of the finite-horizon example

The function body in EXACT_ARITHMETIC_FUNCTION_V1.js was evaluated once in functions.exec using JavaScript BigInt rational arithmetic. EXACT_RESULT_V1.json preserves its actual returned values. The retained function definition is the body that was executed; saving these files did not run it again. This was algebraic substitution, with zero model calls and zero state transitions.

For E0 = 1/2, tau = 1/16, Q = 2^24, kappa = 111/128, epsilon = 197/(4Q), H = 2, D = 2, P = 1, and delta = 200/Q, the independent calculation gives:

- K = 76416/289.
- R = 480949/151519232, exactly equal to the reported steady envelope.
- At k = 14, the envelope is in [0.070749214232, 0.070749214233] and is strictly greater than 1/16.
- At k = 15, it is in [0.061774404721, 0.061774404722] and is strictly less than 1/16.
- The k = 15 drift cap times Q equals exactly 1267552966965463718501120170040696587 / 5026069915817058947672294028163284, enclosed by [252.195649522596, 252.195649522597].

The exact cross-multiplications establish the two comparisons, independently of floating-point logarithms. The decimal enclosures use integer division at scale 10^12, not rounded binary64 values. Monotonicity of the envelope then makes k = 15 its first successful positive block for this registered example.

A proof covering block here has B = H + D = 4 transitions. Thus four transitions are one such block, and sixty transitions are fifteen blocks. H = 2 is the scheduler's update-coverage window, not the proof-block length.

These are values of a sufficient mathematical envelope, not measured state errors or a runtime success. E0 <= 1/2 must still be justified by the actual initial history and the chosen norm. The current finite editable-owner source separately limits MAX_TRANSITIONS to 16; this calculation does not increase that capacity or authorize sixty actual transitions. Source permissions, physical calls, and a future runtime protocol remain separate.
