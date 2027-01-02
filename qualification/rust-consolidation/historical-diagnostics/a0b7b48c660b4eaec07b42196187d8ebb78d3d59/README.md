# Historical ZIP and TLS lock resolution probe

Source commit: a0b7b48c660b4eaec07b42196187d8ebb78d3d59
Source branch: dot/hepta-rustsec-lock-resolve-20261021

The three original commits only create and repair this source-branch-specific read-only workflow. The intermediate malformed shell/YAML edit remains in original Git history; the retained file is the final corrected source.

The workflow is restricted to its original branch, uses read-only repository permission and disables checkout credential persistence. It edits the ephemeral candidate manifest, pins ZIP 9.0.1 and four TLS/root-store versions, checks core-plugins and emits the resulting lockfile for review.

Those source-specific dependency probes are historical review inputs. The current manifest and lockfile are retained unchanged; this archive adds no active job and makes no claim that the pinned old probe ran on the current source.

The original workflow is retained outside the active workflow directory. MANIFEST.json binds its exact Git object, bytes and complete unique source history. No current native execution result is inferred from this archived workflow.
