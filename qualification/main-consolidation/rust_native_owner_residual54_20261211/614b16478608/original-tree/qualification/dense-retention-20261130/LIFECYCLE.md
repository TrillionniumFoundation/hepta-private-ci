# Closed scientific study and continuing engineering checks

The optical-digits final corpus has been consumed. The existing scientific
result, including its retention failure, remains unchanged. This directory no
longer downloads the corpus or runs another candidate against it through its CI
entry point. A new study needs separately admitted data, a frozen protocol and
an independent final owner.

`run_ci.py` defaults to `--mode study`. That mode writes a structured
`REFUSAL.json` and exits **3**, before source snapshots, native commands, dataset
downloads or final parsing. Its candidate gate is `null`, not passed or a newly
measured failure. Even source-snapshot hashing is deferred because the directory
contains an original historical experiment ZIP.

The existing `frozen-native-study` job keeps that refusal as a failing scientific
check. It has no success override, skip condition or dependency on the new
engineering job. **The scientific gate is still open.** No required-check
configuration was changed. Branch-protection administration could not be read
through the connected GitHub app, so this change does not claim that the PR is
mergeable or that every repository requirement has been identified.

The distinct `native-engineering` job uses `--mode engineering` and retains the
original complete Neuron package test, zero test retries, release builds of all
three original examples, the original package-wide Rust formatting check and
source identity checks. It does not call either scientific experiment driver.
Its successful result says `engineering_qualified=true` and
`scientific_study_executed=false`; candidate quality remains unevaluated.

Engineering source snapshots retain the original qualification directory,
including the opaque bytes of its historical archive. The receipt explicitly
records `archived_evidence_bytes_hashed=true`. This is not a claim that no
historical evidence bytes were read: the precise boundaries are no dataset
download, no benchmark execution input load, no final decoding and no final
score. Before and after source hashes and clean worktree status must agree.

Earlier runner versions, complete original observations and negative results
remain available in immutable Git history. None of their thresholds, datasets,
predictions or labels were rewritten. This lifecycle change does not turn an
engineering success into new scientific evidence, adoption or useful-work
rewards.
