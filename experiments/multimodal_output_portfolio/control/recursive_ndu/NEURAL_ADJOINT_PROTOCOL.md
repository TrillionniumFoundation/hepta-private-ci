# Fixed-policy neural recursive adjoint audit v1

Freeze this protocol and the driver before reading the new gradient outputs.
Reuse all 12 frozen models, 32 requests, 3 noise norms, 3 eta profiles and 3
budgets from the already audited neural recursive/fixed-T artifacts. No new
training, policy selection, noise selection, quality evaluation or GPU run.

Bind original result SHA256
61980a77e711e395d1a2118851f5e5f94af5f0cfd761c8cecf9e821393128091,
original manifest 038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80,
fixed-T analysis 92da24f2810eb76441ee492030d6db107b70a72718400839024df5b5827fbef8
and its manifest 79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d.

Policy, posterior, independent fair generation coins, eta schedule, all costs
and hard budget are fixed. STOP uses terminal eta at depth2. For each of the
10368 request-specific policies, compute root value, chance-node adjoints and
dV/dU(node,h), with zero weight at nonterminal/unreachable utility entries.
Verify nonnegative weights, sum1, saved fixed-T value, all path budgets and
physical expected/maximum MACs. Cost adjoints are risk-weighted sensitivities,
not ordinary expected hardware cost.

For common eta, independently flatten all four padded coin sequences with the
same posterior and path-dependent total costs; aggregate duplicate terminal
nodes and compare all dV/dU entries. For variable eta, report discrepancies
against flat root eta and flat terminal eta without requiring equality.

For predetermined request index0 in every one of the324 groups, hold the
policy fixed and apply a symmetric utility-table directional difference using
direction cos((node+1)*(hidden+1)/7), step1e-6. Value/mass/flat-weight tolerance
2e-12; directional tolerance5e-9. The perturbation is a derivative diagnostic,
not a physically regenerated neural output.

Persist all36 compressed gradient/state-adjoint arrays, per-group and overall
JSON, source/protocol/input hashes and a manifest on ROG. Runtime limit180s,
one CPU core. No full gradient arrays need downloading to local scratch.

These are terminal-utility gradients. Actual model-weight training requires
a true generated-quality VJP through encoder, transitions, recurrent state and
decoder. This audit does not run that neural VJP or prove global weight
optimality. Probability/policy/eta/cost derivatives are excluded. Upstream
outside-CE action randomization must not be replaced by inside-CE score terms.

