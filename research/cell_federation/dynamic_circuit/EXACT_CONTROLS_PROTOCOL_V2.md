# Exact circuit control protocol V1

Four finite, deterministic rational controls accompany the dynamic tracking and Cell birth/retirement derivations. They use Python Fraction arithmetic only and execute no model, provider, Rust/HIA process, deployment or training.

D01 substitutes the controlled HCSN constants into the conditional dynamic bound. It checks R0=197/(17*2^19), delta_max=9466603/38923141120, equality R(delta_max)=1/16 and a strictly larger algebraic radius for delta_max+10^-12.

D02 runs exactly 32 coordinate transitions of a declared two-coordinate affine map. Kappa=1/2, H=2, D=2, P=1, epsilon=0, delta=1/256, B=4 and R=13/128. At transition t, coordinate t mod 2 updates using parameter version t-1 and coordinate state indices (t-2,t-1). Initial states at -2,-1,0 are zero. The context is c0(s)=1/4+clamp(s,0,32)/128, c1(s)=3/4-clamp(s,0,32)/128; F_s(x)=(kappa*x1+(1-kappa)c0(s),kappa*x0+(1-kappa)c1(s)). Every actual transition is logged and all eight last-D+1 block envelopes must satisfy both the one-block inequality and the bound from E0=7/12. This one schedule does not stand in for proof of all asynchronous schedules.

D03 checks the exact nilpotent matrix identities, the expanding alternating product, and eight clipped alternating transitions starting at (0,1/10). The final four states must be the specified nonzero period-two orbit. The general switching conclusion rests on the explicit derivation, not finite sampling.

D04 checks the birth example at exactly alpha in {0,1/4,1/2,3/4,1}. Old matrix rows are (1/4,1/8) and (1/8,1/4), kappa=3/4, all state weights 1, incoming b=(1/4,1/8), r=1/4 and outgoing v=(1/4,1/8). It also checks denial of v=(3/5,0) by L=3/4>U=5/8, and rejects the positive-weight corner case L=U=0. Denial by this sufficient rule is not a proof that every denied circuit is unstable.

The source, this protocol and both theorem documents must be frozen before the sole invocation into a fresh output directory. Preserve original source, START, all exact rational events, FINISH, actual process stdout/stderr and whole command time/CPU. A failure remains a failure; no automatic replay or changed expected values. There is no timing-advantage or production-generalization hypothesis.

## Execution-before-first-run amendment V2

Independent static review identified that Python assertions can be disabled by -O or PYTHONOPTIMIZE. The runner must explicitly reject sys.flags.optimize != 0 before creating the output directory and record the observed value in START. The outer source-freeze/execution wrapper must apply the same check, and the execution environment explicitly sets PYTHONOPTIMIZE=0. All four controls, formulas, finite sizes, expected values and failure retention are unchanged. V1 source remains preserved and was never executed. The corrected V2 theorem documents state exact old-function preservation at birth and distinguish the continuous proxy fixed point from the actual quantized state system.
