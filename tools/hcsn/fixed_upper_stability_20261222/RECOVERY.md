# Recovery provenance

The original shared workspace reported a full 20 GB filesystem, then became
unavailable while this research task was active. The task checkout itself
occupied approximately 96 MB. The stability computations had completed,
but their new JSON/NPZ had not been exported before the failure.

The two program texts were reconstructed from the retained tool-call
contents. Before writing, the recovery process verified their exact original
SHA256 values and rejected any differing pre-existing destination:

| Program | SHA256 |
| --- | --- |
| stability_bounds.py | bad190965afb2613bc3faa698d3c1fde714d16de8bec531c60ed2f11ba276778 |
| local_stability.py | 7cab0538f4be5e80f71bc038b51292401865d6cc5fce97b1c9eb8bf03bf3b73e |

The recovery checkout is task-owned on configured host rog:

    /home/qian-qi/work/hcsn-c0011f66-recovery-20261222-v1/source

Its scientific dependencies came from the published repository.
The unchanged programs were executed with fresh destinations named
BOUNDS_RECOVERY.json and LOCAL_DIAGNOSTICS_RECOVERY.json; the latter also
writes LOCAL_DIAGNOSTICS_RECOVERY.npz.

Runtime durable job:

    1a2a0db1982-d253-ebc0

The job succeeded with exit code zero and empty stderr. It requested a
100 percent CPU quota, 1 GiB memory maximum, nice 5 and a 120-second timeout.
The diagnostic itself sets BLAS threads to one. The bounds computation
recorded about 0.031 seconds and the eight-case diagnostic about 3.257 seconds.
These values exclude interpreter launch and serialization; they are not
training speed measurements and must not be compared with another host as
an algorithmic improvement.

The recovery outputs are new computations with their own environment,
timestamps, source identities and tensor hashes. The original unexported
JSON/NPZ bytes are not claimed to be recovered. The original console
summaries are only prior observations, and are not substituted for raw
artifacts. In the new execution, the FD discrepancies match those prior
summaries and the spectra differ by approximately 1e-14.

This README and review record are reconstructed documentation, not a claim
to byte preservation of the documentation left on the failed workspace.
No training, hyperparameter search, new random seed or dataset selection
was introduced during recovery.
