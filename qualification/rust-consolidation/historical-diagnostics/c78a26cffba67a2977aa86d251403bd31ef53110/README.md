# Historical Fleet formatting stage

Source commit: c78a26cffba67a2977aa86d251403bd31ef53110
Source branch: ci/pon-fleet-format-stage-20261010

The four original commits only create and repair a source-specific staging workflow. They install the original Rust 1.96 formatter, preserve an exact source/tree/blob binding and run the complete original Fleet command.

The staging workflow detaches the historical bc0c0549e892bbfe8e4697e4ed003a072cd31ba1 source, limits the formatter delta to release.rs, checks retained production/test identities and can publish the old fixed delivery branch. Its original source explicitly keeps staging metadata out of delivery.

The original write permission, publication logic, source pins, test command and budgets are preserved byte for byte as inactive provenance. The current active CI, source, permission settings and required gates are retained unchanged.

The original workflow is retained outside the active workflow directory. MANIFEST.json binds its exact Git object, bytes and complete unique source history. No current native execution result is inferred from this archived workflow.
