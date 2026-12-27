# Integration and independent review

The original 11-member author archive was copied byte for byte. The library and finite qualification remain self-contained in this directory; the frozen author source and README were not rewritten during integration.

The original author run contains 22 finite check groups. Root read the full proof, implementation and qualification script, then independently replayed the saved 1D/2D verdict inputs by enumerating all box vertices. The final controlled replay recomputed 23 stored verdicts and 48 vertices, including domain margins, complete data identities and direct tracking-floor acceptance. It did not import the author's implementation or rerun its 22-group plan.

The final review and its script are under root_review/. The preceding review and script are retained separately because that first replay did not record its Python optimization flag. The controlled script rejects optimization, ran with Python isolation and optimization disabled, and records the actual flag. Neither pass is model training or an independent scientific sample.

The root verifier is an execution-audit script with explicit paths to the retained Mac staging directory and its original archive. The portable author entry point is qualify.py, which requires a fresh output directory. Runtime adoption, scheduling and task evaluation are outside both scripts.

The integration manifest binds each published payload. The original archive receipt and packaging process records remain in the staging directory; the archive itself is identified by hash and not duplicated in the repository.
