# Historical workflow identity correction

The original development readback recorded the workflow used by historical run 46564785457 as an unqualified repository-relative path. That workflow exists at the run's actual source commit `30d4f13e517ffad9e72efd46b8f63c6517e74250`, but is not installed in this evidence publication's main-based tree. The unchanged canonical-doc checker therefore rejected the reference in job [142409061199](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46579056485/job/142409061199).

The current browsable `READBACK.json` now identifies that historical workflow by its filename, exact source commit, Git blob `68bc145dfc6276f6ea8bf81b9bbc0edff84c35f2`, immutable Git-data URL and actual run URL. This describes the real historical resource without claiming that it is a current installed workflow. No workflow is restored and no checker or acceptance rule is changed.

The complete original readback remains byte-identical in the immutable development publication `6b7d2311ebdb9ce29625a193d17c244f01ebac02` and in `READBACK.original-6b7d2311.json.gz`. Its original Git blob is `8f7618afe15abed9c9bdcd899f6a59ae04250463`; decompression must reproduce SHA-256 `0f61a169f3f10e0e4e1481abe59d87470eead04b500dfe3dfde8157d88768980`. Restoring the one original field in the normalized JSON reproduces the entire original JSON value. Every other observation, outcome and scope remains identical.

`REFERENCE_BINDING_REPAIR.json` records the original/new readback identities, verified historical workflow bytes, original complete failed job log, and actual local checks. The original failure remains a failure. The original frozen selection directory, protocol, models, final input, consumed-pool marker and complete final archive are unchanged. No model is fitted or executed by this correction.

The final evaluation continues to bind the original development publication, not the normalized browsable metadata. This correction cannot turn the failed quality gate into a pass.
