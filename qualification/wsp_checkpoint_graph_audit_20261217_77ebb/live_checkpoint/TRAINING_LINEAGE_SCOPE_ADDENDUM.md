# Training lineage measurement scope

Date: 2026-12-17. This note qualifies the frozen live report without changing its raw measurements.

The current scheduler records 114 completed jobs. Its current `training_lineage` declares `completed_jobs_are_cumulative_updates=false`, `optimizer_reset_each_job=true`, and `mode=BOUNDED_CONTINUOUS_EPISODE_FROM_CONFIGURED_PARENT`. The current configured parent and inspected latest candidate were independently identified.

These facts establish that the completion count must not be read as 114 cumulative optimizer updates to one continuously improving checkpoint. The audit did not inspect every historical job’s original configuration and parent file. Thus a sentence saying all 114 jobs use the same parent should be read as the current lineage/implementation declaration, not a newly executed exhaustive audit of all 114 jobs.

`NO_FORWARD_TRIAL / NO_CONTINUOUS_OPEN_WINDOW_FITS` belongs to the latest completed candidate `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`, job `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286`. It is distinct from the previous adapter `f8f71a43303e13208411ecfe340ee1f5e4b87c4fef33545b6deb5b530c452032`.

The comparison reports 19 changed ACT A coefficients and zero changed ACT B coefficients versus that previous adapter. Zero is the number of changed B coefficients; it does not mean the current source B matrix is zero.
