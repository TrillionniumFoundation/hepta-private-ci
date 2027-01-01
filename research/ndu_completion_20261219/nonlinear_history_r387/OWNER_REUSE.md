# Physical owner reuse and SOURCE_ONLY boundary

The new RUN_ONCE.py is byte-for-byte the reviewed general-H revision3 launcher (8815 B, a478c74fae715e3fe5353cc1c1c789592e3338a7465576e3df0d26a441169631). RUN_OWNER.py keeps that reviewed lifecycle and limits. Only the following seven strings change:

- Before: `Create-only owner for the frozen independent nonlinear real-H fixed16 run.`
  After: `Create-only owner for the frozen nonlinear-history fixed16 integration.`
- Before: `ndu-general-real-h-fixed16-282018-r386-v1`
  After: `ndu-nonlinear-history-fixed16-282018-r386-v1`
- Before: `STRICT_NONLINEAR_REAL_H_FIXED16_ONLY`
  After: `FINITE_HISTORY_VARIANCE_F_LOGCOSH_H_FIXED16_ONLY`
- Before: `from qualify_r381_real_h16 import run_fixed`
  After: `from qualify_nonlinear_history16 import run_fixed`
- Before: `hepta.general-real-H.fixed16.local-actual.v1`
  After: `hepta.nonlinear-history.fixed16.local-actual.v1`
- Before: `BOUNDED_REAL_H_AND_INDEPENDENT_POSITIVE_SERIES_REFERENCE`
  After: `FROZEN_HISTORY_F_H_WITH_INDEPENDENT_MOMENTS_AND_H_ENDPOINTS`
- Before: `report.get("candidate_expected_refusals")`
  After: `report.get("expected_refusals")`

No new mathematical candidate or reference has been imported or executed while preparing this package. The 11 published candidate/dependency modules are unchanged. The additional reference/audit/qualifier sources are new SOURCE_ONLY code and require Root review. No Python AST check is claimed by the author.

RUN_FREEZE binds the new operation identity and the distinct create-only /tmp execution root. The pinned interpreter is an expected identity; the actual owner must perform its fresh full-byte admission. If admission fails, preserve the original refusal and do not rerun under this identity. Only Root dispatches after source acceptance.

The old source-only draft audit blob 8717d8273afb4531ea80858db125a18f70a4240f is retained as history: the final audit additionally validates complete LP allocation prefixes, with no candidate or menu change. This source-only development checkpoint was not an actual qualification.

The launcher retains child stdout/stderr itself. The outside caller also retains the launcher's original stdout/stderr in a new exclusive external directory as specified by LOCAL_REQUEST.json; this covers admission failures before the launcher's transport directory exists. A live or unknown child stream is never labelled complete. Arbitrary process interruption can still prevent final retention; no atomic crash-proof exit or aggregate memory guarantee is claimed.
