# Exact encoded memory, rejection, and scope

The frozen contract uses two signed Q12 payload words, each from -4096 through
4096 inclusive, two validity bits, and zero reserved high bits. An invalid slot
must contain the zero word. Q12 means an exact integer divided by 4096; the
kernel neither rounds a source float nor reconstructs information absent from
that integer. A host quantizer is separate from this ABI.

## State operations

For a valid packed state s, HOLD returns the incoming SSA word directly through
a scalar selection. Therefore each permitted application preserves every bit.
Induction gives H^n(s)=s for every finite admissible n. The word has no elapsed
horizon field and no numeric integration error. This statement is conditional
on admitted HOLD operations and excludes intervening writes, resets, external
mutation, misclassification, loader faults, and invalid host/session identity.
It does not predict the correctness of a learned gate or a retrieved payload.

WRITE clears exactly the selected 16-bit mask, inserts the incoming signed
payload's low 16 bits and sets the selected validity bit. Mask disjointness
preserves the other payload, its validity flag and all reserved bits. The
incoming payload range makes the new selected slot legal. A zero written value
still has validity true. RESET maps every valid state to zero, clearing both
payloads and both validity bits. It rejects an invalid old state; it is not a
repair path for corrupted state.

## Total argument validation and integer ranges

Each existing unsigned 16-bit code is legal precisely when it is at most 4096
or at least 61440, the two's-complement encodings of the stated signed interval.
A code in an invalid slot must also be zero. All six higher state bytes are
constrained by state < 2^34; only bits 32 and 33 may be set above the payloads.
HOLD and RESET require zero address and zero payload. WRITE requires address
0 or 1 and a signed i64 payload between -4096 and 4096. Unknown operations are
rejected. The returned rejection sentinel 2^64-1 has nonzero reserved bits and
cannot be confused with a legal state.

Entry validation uses only constants, comparisons, boolean operations, masks
and right shifts by 16 or 32, all defined over the entire declared u64/i64 ABI.
After admission, signed payload AND 65535 lies in [0,65535], so its checked cast
to u64 cannot overflow. Its only left shift is by 16 and stays below 2^32.
Combining that result with a valid old state stays below 2^34. No unsigned
subtraction, multiplication, division, pointer, allocation or memory write is
used by this pure scalar export. Rejection occurs before any returned update.

## What the proof concerns

These are elementary properties of the generated typed integer algorithm.
The experiment executes source-pinned direct x86-64 machine code and independently
compares returned values against a signed-byte specification. Existing generic
unsigned machine-refinement profiles do not prove this signed-input program.
Finite execution and source pinning are not a universal machine refinement
proof. No compiler, interpreter, gate predictor, training procedure, ownership
system or production adoption is certified by this note.

The qualification's seeded operations are synthetic validation inputs. A
separate experiment supplies actual learned-gate decisions and records training,
readout calibration, corrupt-marker errors and every relevant identity boundary.
This kernel receives the chosen operation, not a gate score or event label, so
it cannot authenticate that choice or identify its training origin.
