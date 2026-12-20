# Separate-instrument IV numerical reference

This is an independent exact reference for the new `temporal_iv_w_q8` profile.
The 26-byte observation contains actual drive U and separate instrument W.
Source rows and the 16-byte workspace are read-only; output is exactly 240 bytes.
It preserves old 22-byte evidence as the W=U specialization and does not change
the already sealed known-noise study, model, data, endpoints or library.

Root publishes all eight sources first, then creates a capsule using
`freeze.py --output NEW_CAPSULE --publication-commit FULL_40_HEX_COMMIT`.
Root verifies exact published source readback separately; the supplied commit
field is bound by the external manifest pin and does not itself prove publication.
No fixture constructor is called by the freezer. Root externally pins the returned
manifest before running:

```text
python -B source/verify_reference.py --manifest SOURCE_MANIFEST.json
  --source-pin EXTERNAL_SHA256 --output NEW_RESULT_DIRECTORY
  --authorized-fixed-fixtures
```

The verifier checks every source byte before compiling the three numerical/helper
modules from those verified bytes, without pycache. It uses no producer/model
code, native library, RNG, existing or future study seeds, or learning labels.
It retains raw frames, original errors, exact rational results, real process
time and source hashes before/after. The reference itself makes zero native calls.

Native adapters can use the frozen `fixture_cases.valid_cases()` and
`rejection_cases()` factories and call `fraction_oracle.observation_oracle()`
**after** each actual native return. The exact interface and fixed counts are in
`protocol.json`; no case filtering or replacement is allowed after freezing.
The Python integer specification uses threshold search, while the Fraction
oracle forms a physical-unit moment system and solves it by Gaussian elimination.

This qualifies arithmetic and buffer behavior only. Constructing exact algebraic
equations is not a learning experiment. A valid numeric W field cannot prove
orthogonality to measurement error, excitation, legitimate event timing or fair
selection. The contract includes a control-dependent-measurement counterexample.
