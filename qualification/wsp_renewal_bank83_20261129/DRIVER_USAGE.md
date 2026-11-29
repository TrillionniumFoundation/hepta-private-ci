# Executable bank83 diagnostic

Run only after the separately frozen R2 and Q147 studies. Their protocols
and outputs are not changed. No real checkpoint has executed this driver
at publication.

Use the original170 private inputs and the original protocol from
def96748960a30eaf917bd43a368cfddddfd547f. The pinned source directory needs
the11 files in PROTOCOL_FROZEN.json: the five loader/vendor dependencies
and six semantic files. The sibling exact-certificate source is also
required and SHA-checked. Python3.11 / NumPy2.3.5 is the declared CI profile.

    python -B run_bank83.py --inputs /private/inputs \
      --pinned /private/original_source \
      --original-protocol /private/original_protocol.json \
      --output /private/new_bank83_attempt

The process fixes BLAS threads to1. It authenticates sources, rebuilds X,
replays the hidden layer against the original H cache, then seals all four
score interventions before their utility evaluation. Q and every parameter
remain unchanged. There is no retry, clipping, tolerance adjustment or
selection of a better single node after a failure.

Private output contains the sealed score/bank arrays, bound action and
occupancy arrays, complete world metrics, decomposition, swap invariants,
single-node exact certificate and source hashes. Rebuilt X/H are represented
by hashes and can be regenerated from the retained original inputs.
A failed owned parent records partial reports and cost; preexisting output
directories are refused unchanged. An interrupted internal native call has
unknown exact internal work, so its attempted count and elapsed cost remain
explicit. An actual result is not implied by syntax or synthetic CI success.
