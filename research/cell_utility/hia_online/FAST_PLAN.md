# Can the HIA editor be made faster without changing one bit?

The native HJ16 joint editor used generic byte loops. Specialize the two
four-byte readers and the writer to four fixed shifts in HIA. Add a second
change to skip the entire trailing update for a zero elimination factor.
The third change skips individual zero coefficients, including the
back-substitution product. Compare all three cumulative variants with the
original. No pivot reordering or change in the Q16 update or Q24 readout.
Original length, guards, unchanged-output-on-error and scratch conventions
must be retained. All tests use the native compiler and no emitter fallback.
Explain why even the rejected inputs keep their return codes.

Validate with the original joint fixtures plus at least one random binary
design at each density 1%, 5%, 15%, 30%, 50%, 95%, 100%, intercept always
present, and an explicit count-boundary case. For every valid input compare
all coefficients with the independent integer solver. Check invalid frame
status, input, output and guards as before. Use the seven locked real groups
without adding new exposures. Count the exact numbers of zero factors,
trailing updates and products saved. Reproduce historical actions by bit
identity of the weights and previously locked inputs.

Measure native solve only on pooled, sparse 1% and medium 50%, in a fresh
child using a single compiler for each kernel. Warm up twice per input and
take 21 trials. Balance order by reversing the four kernels on an independent
second run. Report medians, ranges and compile times, with machine and order
limitations. Require a 2x pooled median improvement on both runs for the
combined unroll and zero-factor rule. Compare also the existing NumPy call
in the same experiment. No timing-based model selection, no claims of
universal speedup, no online use or authorization.
