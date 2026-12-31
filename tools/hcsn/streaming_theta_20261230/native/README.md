# Direct HIA Q48 positive-memory step

This experiment compiles `theta_mode_q48.hepta` into Linux x86-64 machine
code and calls the generated shared object. The scalar update is

\[
Q^+=\left\lfloor\frac{QA+ZG}{2^{48}}\right\rfloor.
\]

The host prepares the positive-memory coefficients
`a = exp(-rate*dt)` and `g = -expm1(-rate*dt)/rate`, quantizes them and the
drive to Q48, iterates over modes, and computes the weighted readout.
The generated HIA source has 49 operations and the ELF has 15,128 bytes.
The compiler produces machine code directly; its Python host and external
`cc` linker remain part of the build. No C, Rust or LLVM source is generated.

## Exact integer contract

All arguments are u64. Set `S = 2^48` and `U = 2^60`. The complete accepting
domain is

\[
0\le Q\le U,\qquad 0\le A,Z,G\le S,\qquad
\left\lfloor(QA+ZG)/S\right\rfloor\le U.
\]

Four input guards and the final output guard trap on a violated bound.
The rectangular input box alone is not an invariant domain: `Q=U` and
`A=Z=G=S` must trap. The final guard checks the quantized result, so the
contract deliberately uses the floor expression. An unsigned ABI does not
validate the sign or range of a host value before host-side integer casting;
a production adapter must perform that conversion validation itself.

The physical raw-memory state range is `[0,4096]`, with drive and gain in
`[0,1]`. Coefficient consistency with one common rate and interval is a host
responsibility. The present positive profile excludes signed activations,
endpoint impulses, and intervals whose gain exceeds one.

## Arithmetic proof

Let `B=2^24`, so `S=B^2`. Write `x=xh*B+xl`, `y=yh*B+yl`, and
`C=xh*yl+xl*yh=Ch*B+Cl`, where both low limbs and `Cl` are below `B`.
Then, with `M=Cl*B+xl*yl`,

\[
xy=(x_hy_h+C_h)S+M,
\quad q=x_hy_h+C_h+\lfloor M/S\rfloor,
\quad r=M\bmod S.
\]

Thus `xy=q*S+r` exactly and `0 <= r < S`. Applying this separately to
`Q*A` and `Z*G`, then adding the two quotients and the carry from the **sum
of both remainders**, gives the stated floor of the sum. Rounding the two
products separately and omitting the final carry would be incorrect.

For `Q<=2^60` and `A<=2^48`, the left high product is at most `2^60`
and its cross term is below `2^61`. Each `M` is below `2^49`. The right
quotient is at most `2^48`; the combined quotient is at most
`2^60+2^48 < 2^61`. Remainder addition stays below `2^49`, and every shift
is by 24 or 48 bits. Therefore no intermediate checked operation overflows
u64 for inputs within the four input guards. The final guard implements
the remaining accepting-domain condition.

This proof is about the declared checked-u64 source semantics. Independent
refinement of the complete native lowering is a separate obligation.

## Actual execution

`RESULT.json` records the final execution of the current validator:

| Group | Actual checks | Result |
| --- | ---: | --- |
| Limb and domain boundary combinations | 1,893 | Exact integer equality |
| Seeded integer cases | 20,000 | Exact integer equality |
| 111 modes, 512 steps, three intervals | 170,496 calls | Exact integer equality |
| Four input guards plus output guard | 5 isolated processes | SIGABRT as specified |
| Total valid generated-machine-code calls | 192,389 | Passed |

The integer oracle uses Python arbitrary-precision products followed by
one division. It does not reuse the limb decomposition. The guard probes
disable core dumps and run in separate processes.

The same native calls drive the source-pinned 111-mode positive-memory bank.
The maximum absolute readout differences against the existing NumPy F64
reference were:

| Interval | Steps | Maximum absolute difference |
| --- | ---: | ---: |
| 0.0001 | 512 | 7.971956428320937e-13 |
| 0.125 | 512 | 2.646771690706373e-13 |
| 1.0 | 512 | 4.050093593832571e-13 |

The validator also records a conditional quantization-envelope diagnostic
and the actual empirical F64 comparison slack. Those diagnostics are not
a proved IEEE error budget or a proof against the ideal exponential flow.
Python `math` and NumPy coefficient evaluation and both readout reductions
have distinct rounding effects. The exact-integer comparisons do not use
the floating-point diagnostic as their oracle.

## Reproduce and identities

Use the Hepta compiler at clean commit
`62649f3b05e84ef1309837de52958ca6df8fb923`, Python with NumPy/SciPy, and the
system linker on Linux x86-64:

```bash
python3 tools/hcsn/streaming_theta_20261230/native/validate_native.py \
  --compiler /absolute/path/to/Hepta-checkout \
  --output /absolute/new/native-result-directory
```

The output directory must not exist. The validator checks the compiler
commit and clean working tree before and after execution, confirms the
principal imported compiler modules belong to that checkout, hashes them,
and records the generator, HIA, validator, and memory-reference source
hashes before and after execution. It checks the HIA against its generator.
`build.json` in the output directory is the build-stage receipt;
`result.json` supplies the subsequent execution evidence. The repository
stores source and the compact result, not a binary/base64 carrier.

## Integration scope

This is one positive-memory scalar step. Coefficient preparation, mode
loops, readout, training, model state ownership and restoration remain host
operations. No HIA worker was installed, and no RSI capability experiment
was performed. This work neither changes the required claims of the older
Temporal V2 borrowed-buffer workload nor counts that unexecuted workload
as executed. The next HIA stages are a bounded signed profile, complete
bank ownership/readout, the selected model ABI, and crash-safe integration
through the existing Cell owner.
