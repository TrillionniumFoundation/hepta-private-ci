# Sources and independence

The arithmetic contract is Python 3.14 standard-library Decimal:
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.from_float
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.exp
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.next_minus
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.next_plus
- https://docs.python.org/3.14/library/decimal.html#context-objects

The documentation specifies exact conversion from a binary float with from_float. Decimal.exp uses correctly rounded HALF_EVEN results. The adjacent representable values supplied by next_minus/next_plus therefore give outward bounds at the chosen precision; merely requesting a FLOOR context for exp would be insufficient. Basic arithmetic uses explicit FLOOR/CEILING contexts. The code records the actual Python and libmpdec versions and rejects exceptional arithmetic.

The interpolation proof is POSITIVE_KERNEL_UNIFORM_COMPARISON.md, immutable Git blob 24e906b02dc92bffd5cdadfe2859a0af8b67a5f9, SHA256 c942b6d5195037113928f610efffbb56f477393ecdbe7b435d747f3e77d0c88c.

The reference artifact is fixed by SHA256 36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0. The candidate identity will be bound only after the single frozen producer run. This verifier does not import the producer, its numerical operator, LP code, or Torch adapter.

