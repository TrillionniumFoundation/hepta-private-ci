# V2 combined retention allowance

The reader-only 2 MiB ceiling does not cover the optimizer journal. V2 retains raw and encoded objects, and an owner must count repeated serialization.

For the fixed byte-bound FP32 coefficient document, a conservative allowance for reader result+journal and optimizer result+journal is:

- 43 point-attempt journals, each at most512 KiB:22544384 bytes.
- Four separately serialized history/result arrays, each at most43*64 KiB:11272192 bytes.
- At most48 root entries, each at most32 KiB:1572864 bytes.
- Validation, search, delivered moments, selection, bounded errors and fixed metadata:4 MiB.
- Complete reader result+journal:2 MiB.

Total41680896 bytes (39.75 MiB), excluding the physical owner's independently bounded lifecycle files. A proposed64 MiB combined result cap leaves room; this is a ceiling, not a target or completion guarantee. Root must freeze the actual owner limits.

Each point journal has fewer than180 Fraction occurrences, including the two34-value lists, repeated moment values, partial sums, normalized moments, two gradients, gap calculations and two completed-value references. A checked4096-bit decimal fraction pair needs fewer than2500 bytes. The two unselected quadratic bound expressions may exceed a checked return and are separately allowed up to three such arithmetic widths. Root integer strings and fixed keys still fit512 KiB. A returned point has fewer than20 Fraction occurrences plus root witness strings, fitting64 KiB.

The allowance applies to the fixed reader-generated coefficients and their algebraic prefixes, not arbitrary adversarial JSON or monkey-patched objects. Raw witnesses and rejected operands must use an independent exact owner serializer; candidate encode intentionally rechecks4096 bits and cannot safely serialize its own failed operand.

Schedule remains reader once, solve once, at most43 ideal points and44 roots under cap48. No failure licenses silent rerun, extra precision/grid, model or training calls.
