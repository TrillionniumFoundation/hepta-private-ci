# Published calibration and consumed final evidence

## Current final state and read-only recovery

The one-use final has completed and **failed the primary gate**: 1,564/1,902
new-class correct, with 61 old-class regressions. The pool is consumed. The
[final result](FINAL_RESULT.zh-CN.md) and complete original archive include the
saved final inputs and all five prediction records. The historical development
publication text below describes the earlier pre-final stage; its future-tense
instructions do not authorize another final execution.

The large archives are retained by immutable Git object identity and restored
outside the working tree. `EVIDENCE.json` pins both original archives to commit
`b55cff773c450abe3ef49480ab887c8571d64b76`; `restore_evidence.py` checks every byte
count, SHA256 and Git blob before writing a new destination. A complete recovery
repository can be supplied with `--repository`; the restorer does not fetch or
modify source. Run from the repository root:

```sh
hepta_router_evidence_root="$(mktemp -d)"
python3 -B qualification/dense-calibrated-router-results-20261201/restore_evidence.py \
  --output "$hepta_router_evidence_root/archives"
python3 -B qualification/dense-calibrated-router-results-20261201/review_final_saved_predictions.py \
  --archive "$hepta_router_evidence_root/archives/calibrated-final-e6dac557-20261201-fadf.tar.gz"
python3 -B qualification/dense-calibrated-router-results-20261201/verify_development.py \
  --archive "$hepta_router_evidence_root/archives/ci-development-46567461580-1.zip"
```

This removes archived binaries and logs from ordinary checkouts while preserving
their original contents in repository history and independently restored source
backups. It does not reduce the size of existing Git object databases. Historical
readback manifests continue to describe their original publication paths.

The standard-library auditor reads the selected pinned archive directly into
memory, verifies all 52 members and 51 manifest entries, and recounts all 19,115
saved prediction rows. It prints JSON without creating an extracted directory.
It does not build or execute a model, change the selection, or run the saved
runner. Use --archive for a different location of the same exact archive and
--output to create a new report file; an existing output file is not overwritten.

Archive-only recovery reports local_source_checkout_verified=false and leaves
source_head/source_worktree_clean null. It verifies the original recorded source
identity and recorded clean result, without pretending to inspect a local source
checkout. To additionally reproduce the original live Git checkout check on a
POSIX host with access to this repository, prepare a separate exact worktree:

```sh
hepta_final_review_root="$(mktemp -d)"
git fetch origin 30d4f13e517ffad9e72efd46b8f63c6517e74250
git worktree add --detach "$hepta_final_review_root/source" 30d4f13e517ffad9e72efd46b8f63c6517e74250
python3 -B qualification/dense-calibrated-router-results-20261201/review_final_saved_predictions.py \
  --archive "$hepta_router_evidence_root/archives/calibrated-final-e6dac557-20261201-fadf.tar.gz" \
  --source-checkout "$hepta_final_review_root/source" \
  --output "$hepta_final_review_root/review.json"
```

That optional check requires the exact clean qualified source and refuses a
different or dirty checkout. Run without -O/PYTHONOPTIMIZE; optimized Python
mode is explicitly refused so verification assertions cannot be disabled.
Both modes retain primary_gate_passed=false, final_pool_consumed=true and
DENY_ALL. The original independent v1 report remains unchanged; the portable
auditor identifies its extended output schema as v2.

## Historical pre-final development publication

This evidence-only package freezes the **unchanged successful development output** from Actions run [46567461580](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46567461580), job [142369921119](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46567461580/job/142369921119), attempt 1. It performs no new calibration, fitting, final evaluation, adoption or reward.

## Exact result and source

The selected candidate is `1/full`, threshold Q24 `-541442`, the floor midpoint of the inclusive interval `[-605030, -477854]`. The original development output reports 50/60 new-class correct, 96/100 old-class correct and zero formerly-correct old-class regressions. All eight fitted groups and every threshold decision interval remain in the original files. Development data had already been observed; this is adaptive development calibration, not an independent quality result.

The original 56-candidate seven-threshold experiment failed its development gate. That failed epoch is retained in [#7758](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7758). The separate continuous protocol was frozen in [#7756](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7756), followed by the final-only evaluator in [#7768](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7768).

- Qualified source: `30d4f13e517ffad9e72efd46b8f63c6517e74250`.
- Workflow head: `a98882bd3a37ced70405b61ab76a17142fa8b16e` ([#7773](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7773)).
- Original fitted-evidence source: `544d1246e1835ca5a9ed9cc5aacbc2d056fd32b4`.
- SELECTED.json SHA256: `e6dac557c9d1bdc892b512dfe972ba95a754ce2bd006f98ac6de3caffe91992f`.
- Selection MANIFEST.json SHA256: `f18591234771af307e0ea6fd7e379db13b3e4af01d942e30f104b387d21889fc`.
- Protocol SHA256: `d96b39c3a173e3fb2576487d1615b8e77921f1dfe7f9093baeafc8d9c8630c8b`.
- Actual native ELF: 4,338,536 bytes, SHA256 `acc69d9d3eef03a0f8150ee3770c4cc0b6a9437ece4bded367d7a2747e455eaa`.

The publication commit is an evidence commit. It is not a new qualified runtime source. The evaluator's clean working tree must still be exactly source `30d4f13...`, with this publication Git object available for `git show`. The evaluator imposes no parent/ancestry requirement on the separate evidence commit.

## Complete original evidence

The 32 files under `development/` are byte-for-byte copies of the successful CI artifact's development directory. Its manifest has 31 entries and complete exact file coverage. All four model artifacts, all native development results and command receipts, label-isolation result, intervals and selection are retained without reserialization.

`ci-development-46567461580-1.zip` is the complete original 73-member Actions artifact, ID 15449625177, 1,422,110 bytes, SHA256 `1f71716ad17bcb2aa1357fde7466d8c96421e5ce011d05fd183a8432dee1f649`. It includes the actual ELF at `hepta-calibrated-development-preparation/native/digits_kernel_router`, preparation and source receipts, every native test/build/tool log and both inner and outer manifests. The separate `ci-job-142369921119.log` preserves the decoded job log returned by GitHub. The workflow file is copied from the exact workflow head.

The actual original-source qualification passed 7 example controls and 239 crate tests with zero skips, the Python arithmetic and synthetic final-input controls, release build and two expected native CLI refusals. Scoped fix, format and diff checks succeeded; the final source status and both diffs are empty. No tests ran after tooling. The complete recorded qualification wall time is 37.637686159 seconds; this includes compilation and tooling. The calibration wrapper records 0.39709815000000503 seconds and zero refits. These are measured execution scopes, not a training-speed comparison, and nested costs must not be added twice.

## Preserved limitation and readback

The original top-level archive manifest lists 64 files but omits the nested `development/MANIFEST.json`. The frozen `seal()` excludes every file whose basename is MANIFEST.json, whereas its strict `manifest()` checks complete coverage. The first independent audit check correctly rejected the top-level coverage; this failure is retained in READBACK.json. Every listed outer entry matches its byte count and SHA256. The inner selection manifest has exact coverage and passes the final evaluator's required validation. The original outer manifest is preserved unchanged, and the original ZIP digest binds the omitted nested manifest as well. This package does not repair the source or relabel the outer manifest as complete.

The `verify_development.py --archive` command above performs read-only archive, selection, executable and publication checks against the restored original bytes. It does not execute any model or open a final input.

## Separate one-use final stage

This publication and its readback are prerequisites for the original final-only command. They are not a final execution or an assurance that no other host has consumed the holdout. The coordinator must establish a single owner and reconcile any existing final attempt before authorizing one launch. The earlier UNKNOWN Desktop request described by #7773 was development-only; it is not relabeled as success and must not be replayed.

At this publication preparation, the retained CI receipts explicitly say `final_source_accessed=false`, `final_loaded=false`, `final_scored=false` and `native_refits=0`. The audit read no final images, labels or scores and ran no final or native inference. Repository/Actions searches found no published continuous-calibration final result in the inspected relevant references and recent runs; this is a bounded read-only observation, not a global host-state attestation.

After the immutable publication has been read back and the coordinator has established the unique attempt, the already defined evaluator accepts this exact selection SHA, the original preserved ELF, a clean `30d4f13...` source checkout and the separately frozen UCI pool. Do not rebuild and substitute a different ELF. The general qualification wrapper rebuilds an ELF unconditionally; an ELF hash mismatch is a refusal, not permission to change SELECTED.json.

The final pool is the original UCI optdigits.tra partition reserved by input-freeze commit `84b0c94271a07d4cd2b1ee43d6e153dd451f6cfa`. Its canonical pool SHA256 is `a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3`. The unchanged gate is zero old-class regressions and at least 1,522/1,902 new-class correct. No final data is included here.

A final primary failure, control failure or accessed/incomplete attempt is retained with its exact state. No threshold change, replacement candidate, refit, outcome-based retry or claim that a consumed final pool remains untouched is allowed. The local FINAL_CONSUMED marker only prevents repetition from that directory; it is not distributed single-use authority. All records remain DENY_ALL with no actual consumer use, model adoption, reward, proof-of-useful-work or foundation-model claim.
