# Independent text cohort selection

`PLAN.json` and `EXCLUSIONS.json` were fixed at commit
`315a8e9ab1e64ac650f21b28b108a0419cfb35d8` before either annotation CSV
was downloaded or analyzed for this selection. The source Git tree and license
were inspected first; no annotation row or new model output informed the seed,
filters, quotas, split assignment or row ranking.

The plan selects 12 new participants, with four participants in each of train,
calibration and sealed test, and eight captions per participant: 96 examples.
It excludes all 16 historical participants, old normalized captions and old
damaged inputs. Candidate canonical captions and damaged inputs are then globally
deduplicated before participant selection. Hash ranking uses the exact frozen
seed, namespace and JSON encoding. No model judges whether a candidate is easy.

This defines a deduplicated annotation-text population. It does not estimate
average performance on the original EPIC data distribution. Four held-out
participant clusters also do not establish broad population generalization.
Public pretraining contamination remains unknown.

`select_cohort.py` checks the exact Git blob and byte count of each official CSV,
then records SHA256 identities for retention. An insufficient eligible cohort
is a terminal selection failure with counts retained; it does not trigger a
silent quota reduction or reuse of historical participants.

The output layout separates information for inference and scoring:

- `actor_inputs/INPUTS_<split>.json` contains only opaque packet indices and
  damaged text with its input identity. Source row IDs, participant IDs, targets,
  and per-target hashes are omitted.
- `scoring_only/TARGETS_<split>.json` contains original text and participant/source
  metadata. The sealed test file is not an actor/controller input. The directory
  is mode 0700 and files are 0600; the later runtime must also omit the entire
  directory and source CSVs from model input mounts.
- `SELECTION_MANIFEST.json` records whole-artifact identities, source identities,
  split participant membership, counts and scope. It contains no target text.

The selection job launches no model and computes no held-out quality. Training
and calibration labels may be used in their intended roles after selection.
Held-out scores require frozen model/controller outputs and a separate scorer.
The original 16-context controller intentionally rejects these new inputs; a new
inference protocol must be frozen before executing this 96-context cohort.

`verify_selector.py` uses artificial captions to check order invariance, exclusion,
deduplication, quota failure, input-field isolation, scoring-file permissions and
source identity verification. A first fixture reused a row for two distinct
deduplication checks; its failure is retained, and the fixture now uses independent
pairs. The production selector and scientific selection rules did not change.

The source annotation license is CC BY-NC 4.0. Keep `../DATA_ATTRIBUTION.md` with
any retained or redistributed selection and source archive. Original narration
text is preserved; only the documented missing-character transform changes the
actor input. Audio/video alignment and semantic truth have not been verified by
this text-only selection.
