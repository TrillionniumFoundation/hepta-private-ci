# Cell runtime evidence

`bind_cell_evidence_v1` groups a per-Cell head output with an existing local
Neuron runtime receipt for diagnostics. It does not authenticate either
publicly constructible input.

It accepts a `CellHeadV1` plus its `CellHeadOutputV1` and a
`NeuronRuntimeOutputV1`. It checks:

- Cell ID and head digest binding;
- nonempty model-runtime, temporal-state, checkpoint, and action digests;
- the local runtime receipt's semantic digest;
- the runtime's bounded confidence and OOD ppm values;
- the existing non-authorizing authority posture.

The resulting `CellEvidenceV1` keeps the head action digest, runtime receipt
digest, model binding digest, confidence/OOD measurements, abstention, and
resource receipt together under one canonical evidence digest. It is suitable
as input to the observation adapter now exported by
`codex_hepta_intelligence::group_cell_observation_from_evidence_v1`. Neither
the evidence digest nor that adapter is an authenticity proof. It does not grant
authority, execute a model, train a critic, or claim System2 emergence.

The model binding digest is retained from the existing runtime signal. The
adapter does not reconstruct it from incomplete output fields, which keeps the
existing runtime receipt contract intact while making the evidence dependency
explicit.
