# Calibrated native profile: execution evidence

This checkpoint preserves the actual ai395 preparation and compiler failures for native source #7760, commit46311378ca1001e2e37085c66b56c6458999c975, based on frozen protocol97b111fb99570a0beacf8af9677d5db491fb956c.

The first attempt cloned the original workspace but its fetch exited128 after8.178707 seconds with an empty log; total8.794159 seconds. A subsequent create-only write explicitly reported disk quota exceeded. Only reproducible, independently published copies and the agent-owned completed implementation target were removed; original experiment directories and the root integration target were not modified.

The second attempt successfully fetched/checks out the exact base, verifies the official just/nextest ELF hashes, binds the patch and stages its two source files. The first example build exited101 after6.724593 seconds: rustc could not write dependency outputs because of quota errno122. Total18.3356 seconds is retained precisely in the original execution JSON. No test result or formatting pass is claimed from either local attempt. The patch has four new real cold-head fixtures; its intended qualification is7 example controls and239 original package tests.

An independent original-workspace CI lane was submitted at #7762, sourceab5d15b93dc148e6afac88d36c9c52d0d5dca3db, run46560783059/job142347408505. Its outcome is pending at this checkpoint. It uses no public dataset, performs no development calibration and opens no final pool. Subsequent CI receipts will be appended without deleting these failures.

All local commands, source pins, plans, logs, exact launcher source and terminal receipts are preserved. Source files shown here are before formatter output. This is evidence only and authorizes no adoption, payment or reward.
