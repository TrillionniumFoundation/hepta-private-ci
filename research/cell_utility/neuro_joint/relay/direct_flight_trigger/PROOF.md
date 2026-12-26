# Trigger interface and measurements

The fixed kernel ABI carries 33 little-endian unsigned 64-bit words.
A global code in 0 through 3 names none, direct, conditional, all.
For each of eight independent cells the following four words are
the local three-bit support mask, a profile in 0 through 2, selected
arm in 0 through 1 and validity in 0 through 1. The selected arm must
be the complement of the indexed bit. Both implementations validate
the complete frame before they store any output. Result size is
eight words. This layout is an in-process ABI and is never sent
between peers.

After arm validation, a failed direct has a nonzero support mask.
A failed transfer has zero in its requested slot. Therefore the
conditional rule is exactly failure and any support. The C and HIA
entries still check the selected arm and both lengths. The native
output drives the actual retry decisions. The host materializes the
primary actions, invokes the public simulator, validates itineraries,
updates support, verifies the protocol and accounts for the bytes.

Each backend starts a fresh simulator for each role, and reuses an
identical request and arm only after actual invocation by one of its
own replica paths. A fourth fresh host replay captures the observed
inputs for a separate warmed comparison. In-memory tests use nine
measured passes after one warm-up. The bulk C driver makes indirect
calls to the native functions and stores all outputs. A separate ABI
test performs one foreign function call per frame and unpacks the
flags. The full interface test also packs fields at that boundary.
Python operates directly on host tuples. Packing, bulk and full
interface timings overlap and should not be added together.

CPU clocks cover the current process, excluding external compiler
or linker child CPU. Include wall time for build commands. The HIA
compiler and linker are preinstalled. Program loading and assembly
are separate from the simulation clocks. Machine artifact hashes
are toolchain-specific. This experiment only concerns the trigger.
