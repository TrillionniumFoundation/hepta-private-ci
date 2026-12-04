# Exact-source CodeQL result review

Read [the complete Chinese analysis](CODEQL_TRIAGE.zh-CN.md). The review covers
every result in six already completed local-SARIF artifacts for Chain commit
`0952922ecb156c402fcbe12b502f814e95596b95`. It does not rerun CodeQL, dismiss
alerts, modify query scope or replace the missing API-export security verdict.

The original rule metadata remains visible: 979 Rust findings per source use
warning / security-severity 9.8; the two Python findings use error / 7.5. The
Rust constants and data-flow locations were reviewed individually, including
actual test module gates and full-buffer overwrites. Two historical Python
helpers retain an unfixed regex complexity defect. No present literal caller
was found in the stated entry-point search; manual or dynamic invocation is
not ruled out.

The sealed [CODEQL_TRIAGE_EVIDENCE.zip](CODEQL_TRIAGE_EVIDENCE.zip) contains
210 manifest data files plus its manifest, including all six original ZIPs,
981 per-result dispositions, 121 directly implicated source files, 60 additional
source-context files and an offline verifier. Archive size is 2,280,965 bytes;
SHA-256 is
`8b515a43f23b3169a5be1b5467db53b17d9078ce249ac4401de18839ca68c8fa`.

Root independently checked all archive members against the manifest and local
review inputs, then ran the offline verifier once in 1.386 wall seconds.
[The exact receipt](ROOT_VERIFICATION.json) records counts and CPU time. This
verifies stored identities and the result mapping, not all repository security.

The nearby report, rule metadata and summary are convenience copies. To run
the verifier, first extract the complete archive into a fresh directory; the
standalone preview script does not have its complete input tree beside it:

```bash
audit_unpack=$(mktemp -d)
python -m zipfile -e CODEQL_TRIAGE_EVIDENCE.zip "$audit_unpack"
python "$audit_unpack/codeql_triage/verify_package.py"
```

Head and prospective-merge scans refer to the same Git tree. Their Rust result
JSON differs in 186 artifact-table indices and in ordering. Comparison removes
only `artifactLocation.index` and compares the complete result multiset,
retaining messages, rules, locations, fingerprints and code flows. Two scans
are not counted as twice as many distinct vulnerabilities.
