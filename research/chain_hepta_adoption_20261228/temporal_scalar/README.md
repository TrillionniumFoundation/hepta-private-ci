# Two scalar implicit Euler references

This private research directory is independent of any owner, production checkpoint, consensus or runtime. It does not alter V1. On integer Q24 coordinates, choose H = 2^27, 1 ≤ t ≤ T = 86,400,000,000 and 1 ≤ h < 2^64. With scale S, the lifted drive D = S d and prior X have absolute value at most HS. The first value is the first lifted drive. The scalar step rounds

    D + t(X − D)/(t + h).

The 37-bit version implements the truncation specified in the typed integration notes. The experimental 48-bit alternative rounds to nearest with ties to even, for both internal and displayed values. These formats have distinct identifiers. For a signed quotient q toward zero, the exact number is b + r/(t+h), with b = D + q. For truncation, when b and r have opposite signs, move b one unit toward zero. For nearest, adjust toward r when twice the absolute remainder exceeds the denominator, or equals it with odd b. Form t+h in i128. The largest internal magnitude is 2^75, so |t(X−D)| < 2^113. Neither implementation multiplies h by D. Both return an integer between the inputs because integer endpoints already round to themselves and both rounding functions are monotone.

For exact implicit Euler on the same inputs and starting value, the absolute error in Q24 units obeys e_next ≤ [T/(T+1)] e + c/S where c=1 for truncation or 1/2 for nearest. Geometric summation with e_initial=0 gives e ≤ c(T+1)/S. Projection adds at most c. This is a uniform bound, independent of the sequence of positive steps. It says nothing about the continuous-time discretization error or strict contraction of the quantized map. For example X = S−1 and D = S with maximum t and h=1 can remain fixed in both modes.

## Run

Use a fresh directory with a Rust 2024 compiler and Python 3.12. The comparison uses only synthetic integer inputs.

```sh
rustc --edition=2024 -Dwarnings -Coverflow-checks=on --test trace.rs -o tests
./tests
rustc --edition=2024 -Dwarnings -Coverflow-checks=on -O trace.rs -o scalar
python3 -ISBO compare.py ./scalar
rustc --edition=2024 -Dwarnings -Adead_code -Coverflow-checks=on --crate-type=rlib --crate-name scalar_trace trace.rs -o libscalar_trace.rlib
rustc --edition=2024 -Dwarnings -Coverflow-checks=on --extern scalar_trace=libscalar_trace.rlib restore.rs -o reopen
python3 -ISBO restart_check.py ./reopen
```

The 46-byte record binds only the scalar encoding, rule, time constant, sequence, clock and internal value. The restart driver checks four split runs in fresh processes against their four uninterrupted counterparts, including exact intermediate checkpoint bytes. It does not simulate physical power loss or supply the owner identities, journal, multi-cell migration or deployment acceptance. An interval of 2^64−1 is a stress point for scalar arithmetic. A pair of strictly increasing positive u64 timestamps has a maximum difference of 2^64−2.
