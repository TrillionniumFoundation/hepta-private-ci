# Reissue the shared transform after removing a participant

In MERGE.md the cached-transform diagnostic used a shared transform that still
depended on the removed person. This follow-up excludes each training person
in turn. Retain only first-round summaries for the other three people.
Recompute their shared transform in person order, broadcast the new 144-byte
payload and regenerate their three feature packets from local windows. No
old Gram or cross-product can be used by the refreshed learner.

Run the same fixed four DSADS splits on the same already observed
UCI Daily and Sports Activities archive by Barshan and Altun,
[DOI](https://doi.org/10.24432/C5C59F) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Check all sixteen direct three-person refits and every left-to-right order
of the three new feature packets. Require zero changed decisions relative
to direct refitting and the same decision differences as MERGE for the
separate stale-transform arm. Report upstream and downstream body totals
apart from protocol headers, prior cache contents, and deployment.
Subject removal in the mathematical training set does not prove deletion
of any data, historical models, ledgers, replicas or user records.

Use refresh312.py next to the existing sufficient_statistics directory
in the same research tree. For a single-file CPU job, prepend the contents
of merge306.py before its def panel line, followed by refresh312.py.
Both operate on public data with NumPy. Inspect stage before acceptance.
