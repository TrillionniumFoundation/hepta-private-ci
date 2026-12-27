# Direct-programmed HCSN stem

CPU compilation of typed affine knowledge into a protected semantic subspace,
with the existing two-state phase-type HCSN branch maintaining dynamic latent
state. Construction uses NumPy, no examples, gradients, optimizer or GPU API.
GPU use in evaluate.py is forward qualification of CPU-authored tensors only.

The three presets contain 100807692, 503654412 and 996651532 stored FP32
parameters. These are generated from a small analytic description; they are
not independently learned facts. The twelve guaranteed rules also have the
compact implementation B @ input + b. Dynamic tasks must separately establish
the value of the HCSN branch and of increasing model size.

Run compile_campaign.py --root /absolute/new-output from this directory's
repository. The output must not exist. Each tensor shard has a SHA-256 and an
exact runtime shape. The fresh artifact schema distinguishes direct programming
from historical dataset-derived training. Edit patches preserve the parent.

See research/hcsn_direct_programmed_20261227 for the fixed evaluation protocol,
scope, independent review, actual results, HIA qualification and audit.
