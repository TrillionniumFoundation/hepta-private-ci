# Result provenance

The JSON files in this directory are byte-preserving copies of the named reports produced on the authorized Pocket4 worker. Transfer verifies the chunk SHA256 before saving. A report's absolute remote paths identify its original immutable run; local copying does not change that plan or make it directly resumable from another directory.

`plan.json` describes the frozen data views, training-only folds and source hashes. `metadata_report.json` is the causal raw-feature baseline chosen by training folds. `predefined_baselines.json` includes constants and the predefined executable-class shrinkage baseline. Per-arm `*_report.json` contains readout results; `*_materialization.json` contains the actual model checkpoint hash, exact stored-weight changes, all-development runtime metrics and predeclared numerical qualification.

No files in this result directory contain worker test results. Original trading-domain test reports are not inputs to this phase. CPU readout metrics and actual GPU model metrics are reported separately; the measured differences are in each materialization record.
