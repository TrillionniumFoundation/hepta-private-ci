# Fixed HX features to an observable probability readout

This executable integration uses 24 actual HX/renewal sequences, each with
eight input intervals. The hidden row is

\[
H_i=(b_{n,\mathrm{final}},a_{\mathrm{final}},N_{\mathrm{events}},1).
\]

The seven-class targets and the prior are explicitly synthetic constructions.
The script calls the unchanged observable_readout API at commit
1301606207b80cc445290ab14850603a9cb3af2a, Git blob
da657b41854b7a69cb48e432234a4a27bd949eca. Source identities are checked before use.

## Run

~~~sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python tools/hcsn/hx_readout_20261229/qualify.py
~~~

Use --readout only to identify an exact separately prepared API snapshot;
the script verifies its blob. The result retains the actual H matrix, prior,
complete target log probabilities, candidates, input plans, costs and source
identities.

## Qualification

The full-rank constructed target is solved and replayed using the actual
candidate. A second case combines 22 edit rows with two preserved old rows.
A consistent rank-one system is accepted with its remaining dimensions.
Contradictory targets, an essential singular-direction cutoff and full-rank
preservation with conflicting edits are rejected. Requested projected fitting
reports its residual, and the independent replay gate remains failed.

Two concrete replay failures are retained:

- Swapping state-feature columns while retaining the old readout changes the
  output distribution; changing the readout columns consistently restores it.
- Changing the financial diffusion parameter from 0.23 to 0.35 and rerunning
  the same input plans also changes the output distribution.

This closes the executable fixed-feature construction path. It does not
supply natural-language targets, learned hidden representations, held-out
quality evidence, low-precision runtime activation or a comparison with BP.
