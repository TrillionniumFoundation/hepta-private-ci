# Independent readback of the original confirmation failure

This directory adds a read-only extraction and diagnosis of the original two CI artifact ZIPs. It corrects the old derived diagnostic's use of `independent_page_replay`; the original report already contains `independent_history_page_replay`. The frozen Chain V31 package has not been rewritten.

`confirmation_timeline.json.gz` decompresses byte-for-byte to the original reviewed `confirmation_timeline.json`. `PUBLICATION_FORMAT.json` records both identities. Compression keeps the full nested observation data compact; it does not change observations or convert a failed phase into a success.

Read `CONFIRMATION_DIAGNOSIS_ZH.md` and `confirmation_review.json` for the observed failure stage and scope. The two pressure lanes received all seven submission acknowledgements but did not finish independent history replay inside the original four-second window. Final independent confirmation was never invoked.

To reproduce the derived JSON, place the original `ci_enabled.zip`, `ci_disabled.zip` and frozen `ci_confirmation_diagnosis.json` in an artifacts directory and run `python3 extract_confirmation_timeline.py --artifacts-root PATH --output confirmation_timeline.json`. Input ZIP identities and original source identities are inside the timeline. The extractor requires the actual replay field and fails explicitly if it is missing.

This records no new pressure experiment, runtime fix, deadline change or promotion of qualification. Existing whole-parent throttling and nested Host observations do not establish exact per-request CPU cost; the unchanged-window independent confirmation target remains open.
