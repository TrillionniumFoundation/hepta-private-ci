# HCSN column margin: independently executed HIA component

The fixed positive-weight HCSN **column** inequality now has a bounded exact
integer HIA implementation, actually compiled and executed on Linux x86-64.
This directory is independent of Runtime commit
`e8ca503341bbd4224ba6e02b748084c570d1fad9`; its CI branch remains unchanged.

The kernel supports 1–4 coordinates, positive 16-bit integer weights, and rates
with common scale 32768. It validates all six scalar inputs, zero diagonal and
padding, then checks the requested positive margin with exact integer arithmetic.
`PROTOCOL.md` gives the complete interface, outward conversion, mathematical
equivalence and full-domain overflow argument.

Actual execution produced **10439 exact-oracle agreements**: 2838 admitted,
5401 insufficient-margin, 2200 malformed. All 8239 well-formed cases additionally
matched the retained exact-rational HCSN gate at private-ci commit
`d68bc6326f9a086de786db667bac02e4a5046e0a`. Two asymmetric row/column negative
controls added 12 native calls and reproduced false admission when rows are
supplied as columns. The earlier 60250-case First-Passage run was not replayed.

| File | Role |
| --- | --- |
| `hcsn_column_margin.hepta` | Actual HIA source; one scalar export |
| `qualify.py` | Hosted compilation, exact oracles, native calls, receipt generation |
| `reference_gate.py` | Unmodified source extracted from the fixed original HCSN commit |
| `qualification/hcsn_column.so` | Actually executed ELF64 artifact |
| `qualification/build_receipt.json` | Direct backend and toolchain evidence |
| `qualification/qualification.json` | Actual counts, outcomes, controls, seed and hashes |
| `manifest.json` | Exact deliverable hashes and source/backend identities |

Native code performs the integer column comparison. Python hosts compilation,
packing, independent exact rational arithmetic, and original-reference checks.
Five conversion and eleven host rejection checks are explicitly Python checks.
There is no GPU, whole-worker self-hosting, or independent machine refinement
claim. A build-only receipt and an executed qualification are retained separately.

The caller still proves global bounds and their actual-model binding. All columns
must use the same dimension, exact fixed weight vector, positive threshold,
orientation, scale, state and parameter domain. Rational weights require a common
exact scaling into integer lanes; arbitrary rounding is unsupported. Recovery and
hazard lower bounds round down; influence upper bounds and requested margin round
up. This component is not a public MCP route, a complete NDU implementation,
checkpoint mapping, quality improvement, or model rollback transaction.

## Retained identities

- HIA source SHA-256: `5ad3022e5e505298f9fc1bdfde9dac42a1f3aa6c8becfc03fcaf73ebd5521d78`
- Executed artifact SHA-256: `bb0a3d9065a0c870449f7482868e1c5a4288e456c4aae59bf839c9cf722843f4`
- Driver SHA-256: `cc5074a7ab43cf08805cace63668315735da52a14bdb7f4beb9fe2c91f9b64bc`
- Case-stream SHA-256: `6b293f5acad7e8361b5a1590854fab1247601945ace241258c36614d985edbad`

The complete build and qualification receipts are the authoritative evidence.
