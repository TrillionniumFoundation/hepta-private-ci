# Public-cohort original training and root review

Status: the original public-cohort run completed, and the original summary files and physical output index were recovered with stable before/after identities. This directory preserves the original H envelope, outputs and the independent saved-result review.

## Source and execution

- Candidate: `dbc2a0730e53be1154b5d7863a396b745eaeaeda`.
- Owner: `1c63ea57e70b5f8478db0170699290343628d744`.
- Request: `bf8b96d857893ce4908b47b90534d1f0c7cd21db`.
- Original H: `rog / 1a2c0ef39b9-49c7-13b27`; exit 0, durable complete logs, both streams at EOF, no automatic retry.
- Request digest: `57b8cab099d952429319a8ce19cc98ef3df0103f1e1894f7cda538148cf39719`; fingerprint string `6321024936858702402`.
- Original work: 6 initializations, 200 forwards, 192 backwards and 192 updates; two seeds, three arms, 32 steps each.
- Original scientific elapsed time: 17.855181213002652 seconds. This is the original run duration, not a claim of 20 hours of research.
- The owner fully verified 434 output files. This root recovery contains the original RUN/OUTER/INDEX and 605 independent summary, identity and arithmetic checks; it does not claim a second local recovery of every weight or every output body.

## Historical evaluation under the correct cohort NDU

Larger values are better. Every arm is reevaluated under the same correct cohort objective.

| Seed | cohort_ndu arm | risk-neutral arm | row-first arm | train-mean STOP |
|---|---:|---:|---:|---:|
| 2801 | -0.308272614397156 | -0.33273462018470557 | -0.3082721744580327 | -0.1001494329571866 |
| 2802 | -0.30299791735269743 | -0.3260642108996659 | -0.30299768050667764 | -0.1001494329571866 |

The cohort-NDU arm improves on the risk-neutral arm by 0.02446200578754959 and 0.023066293546968486. It is below the row-first arm by 4.399391232978722e-7 and 2.3684601979656605e-7, and below train-mean STOP by 0.20812318143996938 and 0.20284848439551084. All comparisons and signs are retained in ROOT_SAVED_RESULT_REVIEW.json.

Same-parameter row-first-minus-cohort Jensen gaps for the NDU arm are 3.4516236653570065e-7 and 1.7035246058227926e-7. Their small size is not evidence that conditioning order is interchangeable.

## Scope and remaining work

The model receives a fixed public template and one of four mode cues. The eight hidden worlds are used by the assessor; the original observed feature is discarded. This is a coarsened conditional-law task, distinct from the full-feature natural task. There is no new external feedback during the two refinement steps.

These are historical development evaluation data, with eight worlds and four cues, not a fresh population holdout or 32 independent observations. The result establishes an executed training path and its recorded objective comparisons. It does not establish global parameter optimality or superiority to the STOP baseline.

A separately frozen saved-data analysis will decompose fixed-generator control gaps from generator gaps, choose paths only on the training law and evaluate those same paths on the historical evaluation law. No such analysis outcome is imported into this original result.

## Files

- RUN_RESULT.original.json, OUTER_RESULT.original.json and ARTIFACT_INDEX.original.json preserve the exact original bytes.
- H_START.original.json, H_STATUS.original.json and H_LOGS.original.json retain the original tool envelopes.
- READ_RECOVERY.original.json preserves the successful bounded page responses and before/after file identities.
- REVIEW_SAVED_RESULT.py and ROOT_SAVED_RESULT_REVIEW.json contain the independent 605-check review. The maximum baseline reconstruction error was zero.
