# Conditional local model publication

This Linux research driver extends version_retention/restart.py. Use a new private directory on one local filesystem, with one immutable contract and two already materialized model versions. All readers, writers and collectors must cooperate through the same flock gate. The active pointer, private gate and contract must stay in the same directory. An externally edited store, multiple machines, network filesystems and physical power failures are outside this experiment.

A writer first reads the pair (generation, pointer digest). Under the exclusive gate it rereads that pair, verifies the selected model and updates only if the pair still matches. A generation can reaffirm the current bytes. One successful conditional update increments the generation. Thus at most one update from any given parent can be accepted while every writer uses the same protocol. Revisiting old content cannot restore a prior generation. Replacement is the visibility point. Directory sync precedes the success response. An interruption in between may leave the caller unaware of publication. A returning writer must reconcile before any new publication and must not infer failure from loss of the response. Reconciliation validates the active body, discards the private uncommitted file under the exclusive gate and syncs the directory. It does not provide a permanent per-request history.

Run the disposable local checks with `python3 -ISBO test_commit.py`. For the integration study invoke the following in a fresh workspace with NumPy, bubblewrap, the pinned native reader, approved public data projection and both reopened transport receipts available.

```sh
python3 -IB trial.py RESTART_PY SWAP_PY HANDOFF_PY PLAN NEW_STORE RECEIVED_ROOT READER WINDOWS
```

The first publication uses the previous initializer before competition begins. Both writers must snapshot the same parent before either may publish. The first pair proposes the new version twice. The second pair proposes a refresh and rollback. Either proposal can win the second race. Only one commit may result. The driver also runs three controlled child exits at the boundaries after writing the temporary pointer, after replacing the pointer and after syncing its directory. A fresh interpreter reconciles each. An in-use read protects the new version even after a rollback. The final reclaim in the disposable store removes only an unreferenced expanded copy. The input receipts are read-only. The two versions are the DSADS fold 2 references previously used for controlled delivery, without quality promotion.

The held panel is derived from Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Nine repeated consumer calls use the same 2,280 windows. They are functional checks of versions and classification identity.
