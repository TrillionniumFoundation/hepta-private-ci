# T3: cell-specific temporal credit with actual Q32 updates

This preregistered synthetic study implements a two-coordinate coupled recurrent model and compares exact per-coordinate adjoint credit, a shared scalar formed by averaging the exact adjoint, diagonal eligibility, and one-step credit. The shared arm still computes the full oracle adjoint before averaging; it is a mechanism ablation, not a deployable reward-only learner. Frozen and teacher controls are retained.

The derivation proves the finite-horizon adjoint/sensitivity identity by telescoping and provides an exact rational counterexample to unqualified shared-scalar descent. It does not refute reward-based policy gradients with correct eligibility or establish a general Neural Differential Utility theorem.

Every parameter update calls the frozen HIA-generated Q32 ELF, loaded through a sealed memfd, and compares the actual returned integer to the independent integer contract. The forward model, gradients, aggregation and assessment remain Python floating-point operations. The outer launcher applies the declared CPU, wall, address-space, file and core-dump bounds to the child and archives actual failures and partial results. These research calls create no production owner, candidate adoption or Agentd acknowledgement.

## Protocol and reproducibility

The 32 seeds, all four algorithms, 64 iterations, train/assessment counts, update bounds and metrics are fixed in `PROTOCOL.json`. All arms finish fitting before assessment episodes are generated. The source and seeds are accessible to the same operator, so this is development evidence rather than independently held confirmation. Equal data/iterations do not imply equal arithmetic cost. Recorded CPU includes reference-gradient computation.

Run `python -B build_bundle.py` to create the initial source lock and frozen standalone cloud entry. Later runs verify every input against that lock. The generated entry has no network dependency and uses only the Python standard library and the supplied exact ELF. Run it in a fresh working directory; it produces `hepta_t3_artifacts.tar.gz`, including the actual cloud execution report, source lock, stdout/stderr, all available inputs, fitted parameters, curves, native receipt and results. The launcher preserves the artifact if the bounded child fails.

The native image and mechanically copied loader/oracle originate from `tools/cells/hia_plasticity_q32_20261226/`; ELF SHA-256 is `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`. No current result is promoted to a full-input machine proof or production execution authorization.

## Research context

- Francioni et al., *Vectorized instructive signals in cortical dendrites*, Nature (2026), DOI: [10.1038/s41586-026-10190-7](https://doi.org/10.1038/s41586-026-10190-7). Population-specific cortical teaching motivates testing heterogeneous credit; the study is not evidence that this two-state implementation reproduces cortical learning.
- Bellec et al., *A solution to the learning dilemma for recurrent networks of spiking neurons*, Nature Communications (2020), DOI: [10.1038/s41467-020-17236-y](https://doi.org/10.1038/s41467-020-17236-y). Eligibility traces and learning signals motivate the separation; the present linear recurrence is not an implementation of the paper's spiking network.

All seeds, unsuccessful outcomes and costs are reported. Real multimodal tasks, a learned modulator, canonical execution wiring, independent held-out evaluation and recursive improvement remain separate research and integration requirements.
