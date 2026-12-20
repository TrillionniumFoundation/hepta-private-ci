# Native IV width and HIA feasibility design

This source-only design covers every observation frame in the existing bounded
native LS ABI (`n<=512`, Q24 state ball8, Q8 time0..512, Q12 drives±4096).
It leaves all frozen LS, BE and known-noise study sources and evidence unchanged.

The full-domain proof is in `MATH_CONTRACT_ZH.md`; the concrete HIA instruction,
zero-write preflight, signed-limb multiplication and proposed240-byte ABI plan is
in `HIA_DESIGN_ZH.md`.192 bits are sufficient, not minimal.128 bits are disproved
by a valid fixed frame with a134-bit determinant and142-bit numerator.

`verify_bounds.py` is a host-only, deterministic arithmetic check of explicitly
listed boundary frames and the proposed limb operations. It does not import or
execute scientific code, call native libraries, generate research seeds, estimate
new quality labels or qualify a native IV implementation. Execution records and
all source pins are retained separately by the parent audit task.

There is no new IV native kernel or runtime in this directory yet. The next
implementation must preserve exact input validation, zero writes on HOLD/reject,
native moment formation and exact quantization, followed by independently frozen
functional verification and owner admission.
