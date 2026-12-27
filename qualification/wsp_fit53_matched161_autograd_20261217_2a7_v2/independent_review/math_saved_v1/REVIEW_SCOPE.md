# Matched161 saved-evidence review: prepared, not executed

This independent reviewer targets the frozen experiment at commit
05cca2eb0c97b1ba7977b028580f51d25ce5eb7c, protocol SHA
b9908e6b5b702836e787316c2d07e22ca7945b97657f35cbfedfe7418c194b78,
and 501-input manifest SHA
b7195f6183e758e57e4febcb9bd4c49ddaefe81c05242a4208ecb12be7cdc796.

The primary workspace was offline when this source was prepared. The source
has been manually reviewed but has not yet passed Python AST parsing or run
against the sealed scientific artifacts. No PASS result is claimed here.

The operator must first bind the complete output manifest and syntax-check
the source without importing it, then run a single read-only audit. The
output directory must be outside the scientific root and must not exist.

Command arguments:
--root SCIENCE_ROOT
--manifest SEALED_MANIFEST_PATH
--manifest-sha256 SEALED_MANIFEST_SHA256
--out NEW_AUDIT_OUTPUT_DIRECTORY

The sealed manifest must contain root-relative paths, byte counts and SHA256
for the complete scientific outputs (it may also repeat frozen inputs).
The input/source/declaration pins are additionally enforced from the frozen
protocol. Every consumed original is checked; the audit writes only its
own output directory.

Scope:
- Complete source and target P/R saved argmax and migration fields.
- Four BP endpoints and fixed post-finalization A3 saved predictions/values.
- 1,000,062 exact Bellman substitutions, including both baseline policies.
- 642,897 saved first-legal argmax checks and 1,610 Boolean reach traversals.
- All four counterexample chains, exact teacher safe sets, source-H aliases,
  fixed witnesses, actual saved margins and rounded-region inequalities.
- All 322 root floors per endpoint, nonroot harms, stratum/law means and
  paired BP4 versus A3 differences.
- Complete F32 checkpoint identity, fixed body and raw-endpoint F32 casting.

These are planned counts, not observed completion counts.
No Actor, representation, policy-value recurrence, optimizer, solver,
training backward, random world, or entropy is called. NumPy is used only
for decoding stored arrays, storage casts, and numeric-word comparison.
The auditor imports no scientific project modules.

Saved-evidence consistency cannot independently prove causal production of
predictions from weights, OS input-role isolation or execution chronology.
The direct-represent mass/bank arrays were not separately stored. The
conservative compiler diagnostics are not recompiled or used as admission.
The scope remains the exposed 161-world design and known exact laws.
