# Reproducibility and execution boundary

This package records verification already performed in V8 over immutable cached data. It does not authorize another training candidate, Python Reader, owner rollout, or H request.

Inputs:
- actual capsule 36d7bdc2d392ad250f188c9716452dfef1e65549;
- original CAPTURE 9f4a41275fab7d02623a9f528f8c259b4f941171;
- original WEIGHTS c7939a42d169ec68479cb74e0e14d1b73e1019c0;
- the 13 source pins and science freeze in INPUT_REFERENCES.json.

Parse each actual capsule files[].content into the files map after checking every name, UTF-8 length, and SHA256.
In CAPTURE, parse readonly_verification_inputs named SHARED_PUBLIC_POLICY.json; parse original_files named CRITIC_Q24.json and READOUT_240.json.
The original capture pending-status wording is retained. Later Root acceptance is f757df0973ae4f3df12351bb650adf1f4c0819ae.

AUDIT_CORE.js defines auditFit240Core({files,weights,policy,baseline,sourcePins,freezePin}).
Its result contains the counted reference audit; retained contains reconstructed affine blocks and integer weight/loss values.
AUDIT_NATIVE.js defines auditFit240Native({files,capsule,retained,policy,weights,baselineReadout,capture,sha256,utf8,freezePin}).
sha256 consumes the byte-array returned by utf8. No Python source is imported or invoked.

ANALYZE_MARGIN_CAP_V2.js defines analyzeSavedGradientMarginCap({files,policy,retained}).
It consumes only the original saved gradient and original initial parameters. It emits scalar direction bounds and all 400 pair witnesses, never a new parameter vector.
The fixed expression uses the original geometry cap, half of each decreasing-pair robust slack, and unchanged downward 32-bit representation.
Observed rejected-candidate rounding errors are not used to reduce rho or any pair threshold.

Analysis-only V1 failed its 200000 GCD cap; source and failure are retained. V2 keeps that cap and formulas, delays canonical reduction until emission, and adds a 2048-bit check. Two hunks, +3/-3, include the schema change. The patch was verified both directions, preserving the executed source strings' lack of a final LF; the generic helper's extra final LF initially failed the strict byte comparison and was not accepted as source content. No scientific cap or source changed.

Audit wall times describe verification programs, not model performance, training duration, or cloud billing.
The successful H's external printed CPU time 5.49+0.03=5.52 seconds and separate owner/NDU outcome were supplied by Root; those H log bytes are not embedded here.

No Git refs were modified; no new H, training entry, rounded candidate, export, native Reader call, graph, risk, or NDU evaluation was performed by this package.
