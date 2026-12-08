# Retained first cold-worker output-sealing failure

Source03b846528305617fd5bfb6d218a98621b6d25768 ran on ROG as
1a251991edd-e37d-19221 in cold_dynamics_v1. Preparing twelve complete capsules
succeeded in 1.816485 process seconds. All six streamed-map comparisons with
the existing learned forward function had exactly zero feature difference.

The first cold OS worker actually resumed 720 state steps / 2400 kernel calls.
It wrote CONTINUED.npz, then its NPZ input-read allowlist correctly refused a
subsequent read of that new output for hashing. The worker recorded REJECTED;
the parent verification stage exited1 after .765775 seconds. Thus this is an
output-sealing integration failure after real state advancement, not a failed
source/clock check, not zero work, and not yet a passed cold-continuation gate.
Retain the original capsule, anchor, reference, continuation file and logs.

The narrow repair serializes the same output arrays into BytesIO, hashes those
exact bytes and writes them once. The independent parent then hashes the actual
file as already specified. No old-model input path is added to the allowlist.
Numerical updates, source models, checkpoint/continuation times, data, readouts,
faults and qualification criteria are unchanged. New source, capsule and run
identities preserve the failed attempt; its actual CPU work remains additional.
