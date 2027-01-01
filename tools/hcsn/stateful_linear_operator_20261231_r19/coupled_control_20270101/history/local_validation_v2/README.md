# Preserved original coupled v2 evidence

The original 11-case local CPU invocation passed 3002 checks with 27 expected refusals. Its RESULT SHA256 is `d7417210e5fd3296d93347650c9a501e589156104d563e15826c0fd80a30657d`; the original manifest SHA256 is `a253e585cf0f4a9351aa745511154bae387fc6527d3d9a6ca3ca4c30ba5136fd`. The original candidate SHA256 is `86fb1dbf03e8ea29e862e74af065f62940f347b366b0119fe6947ffc4d8d4c75`.

These historical results are unchanged. A later static counterexample exposed a history-cost multiplication/cancellation defect outside this fixed panel. The 3002-check pass therefore does not establish correctness on that counterexample or qualify the repaired source. The independently frozen v3 source and 12-case result are stored separately in `../../local_validation_v3/`.

`science_bundle.tar.gz` contains all 10 original frozen inputs, 50 original scientific files and four original execution records, for 64 members. Its SHA256 is `fbfe4f99163c45d4d95d026581d6351d3822509b734239da74923b79a190c329`; ARCHIVE_MANIFEST.json lists every member. Original RESULT, INPUT_IDENTITIES, ENVIRONMENT and execution records are also expanded unchanged. No model was re-executed while preserving or publishing this archive.

The later arithmetic defect, original static input and repair review are retained elsewhere under history and static_review_v3. No historical gate or output was rewritten to describe the new source as having passed the old invocation.
