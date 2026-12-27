# Original keyed release observer v3

This source continues the existing keyed Colab release only after the original H connection is available and the enclosing capture runner is reviewed. It has not been dispatched.

The sole v2-to-v3 change removes the unused `from __future__ import annotations` to follow the repository Python guidance. All release, control, verification and capture statements remain byte-identical. The old v2 source and its review are retained in the parent directory.

- Source: `colab_original_release_observer_v3.py`
- Exact change: `V2_TO_V3.patch`
- Root review: `ROOT_REVIEW.json`
- Complete source bundle: `SOURCE_BUNDLE.json`

The observer calls the existing manager, which remains responsible for activity, ownership, journal and provider gates. The observer does not retry an uncertain release. It does not itself implement the 150-second child deadline; the enclosing runner must impose that deadline and retain bounded complete-stream capture metadata. A successful source publication is not a release receipt. After an actual released receipt, the original Router collect operation must reconcile custody.
