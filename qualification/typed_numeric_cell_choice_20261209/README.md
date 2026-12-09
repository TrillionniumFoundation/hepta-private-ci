# Typed numeric Cell qualification

The frozen Python population registers IntervalChoiceCell as a deterministic numerical producer. The study runs the existing CellOwner and ExactRetriever, including permissioned views, real persisted receipts and cross-process cold replay. Read [the results](RESULTS.zh-CN.md) for the stronger ordinary controls, complete costs and the task-ID construction limit.

- Original frozen model-free selection protocol and source fields are in PLAN.md and FROZEN.json.
- original-cloud.tar.gz contains the exact as-run code, full public sample, raw command logs, fitted router, every receipt and six original SQLite databases. Verify its SHA256 against control-plane.json before unpacking.
- cloud-source.py is the identical HeptaRuntime source that produced the archive.
- choose a clean current directory and invoke the cloud source using a disposable Python environment; it installs NumPy 2.3.5 if necessary and writes report.json and originals.tar.gz. Its full command, interpreter and cost records are retained.
- After unpacking into a new folder and setting PYTHONPATH to the unpacked scripts directory, run the nine unit tests, then each study.py phase in fit/ordinary/live/cold order followed by reduce.py. Use a new results directory for a fresh execution. Existing databases are intended only for cold replay.
- The historical population records contain public data. A host-selected dataset digest authenticates consistency of values within a public pinned domain. The host remains responsible for its provenance.
