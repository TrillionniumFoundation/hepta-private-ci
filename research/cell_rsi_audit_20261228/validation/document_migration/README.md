# Historical editing evidence migration: verified candidate

The exact six-path source delta passed both real historical saved-data consumers,
20 migration checks, the original development document gate and git diff checking.
The tested parent is a575de73aea72663c56aee2ec75fd9a4c5b22c27; its staged source
candidate tree is 847fe7299cd4d617318d3fb12ecce8d4340df822. Apply only the listed
delta to the current target. Do not overlay that entire older source tree.

The original code and evidence remain in published historical commit
6f9c1d5adba582098378573a56cee66a112c15ec. The resolver reads 552 exact files
(10,559,470 bytes), restores original paths only in temporary storage, calls the
unchanged historical consumers and removes the temporary storage. The current
producer's 310 retained inputs/sources are checked separately. The final run
preserved all 549 original current files other than the retired receipt and the
two explicitly replaced facades.

The original collection consumer rechecked 61 ZIP members, source identities,
three saved 54/56/54-check runs and their raw arrays. The original native
collection consumer passed all 25 source/archive/manifest/result checks. These
are saved-evidence checks, not new native execution. Actual producer execution,
model forward calls, native calls and training steps are all absent here.

One negative case injects a changed manifest only in a fresh temporary
snapshot. The real original native verifier rejects it; the current facade
preserves the caller prefix and all partial original checks while leaving
passed=false. Missing Git source, changed current producer inputs/source,
restored active status paths, failed status, hash drift, unsafe paths and Git
replace indirection are also covered. RESULT.json contains all 20 outcomes.

The final fault injection happens only after the original native verifier has
passed all 25 checks. A failed final materialized check now resets the caller's
passed field while retaining its prefix and all original checks; the actual
facade CLI writes passed=false and exits 1. The outer wrapper also covers
closure, active input, original verifier and temporary-context exit errors,
then rethrows. The CLI independently closes its passed field on exceptions.
The real pre-fix false success is retained in PRE_FIX_FALSE_SUCCESS.json and
the complete discovery logs; it is a recorded defect, not qualification.

The resolver overwrites inherited GIT_ALLOW_PROTOCOL with an empty deny-all
allowlist, retaining GIT_NO_LAZY_FETCH=1 and GIT_TERMINAL_PROMPT=0. A local-only
file-transport control succeeds with inherited file permission and explicit
protocol.file.allow=always; the same command under the actual resolver
environment rejects with exit 128. No external URL is involved in that check.

See ARCHIVED_EVIDENCE.md in the editing directory for the current navigation,
immutable links to the original report and receipt, and exact policy reasoning.
The original scientific report and both publication manifests are unchanged.
The earlier baseline report's separate external archive was a proposed route,
not a new canonical requirement. This migration uses already-published Git
history; it does not issue a new external execution/release receipt.

SOURCE_FREEZE.json and SOURCE_UNCHANGED.json bind the five complete source/nav
files before and after the final gates. PUBLIC_FILES.json includes those files
and both executable verifiers needed to reproduce the migration. The full
historical closure, all 004/005/006/007 reports/logs and complete source snapshots are
inside ATTEMPTS.tar.gz, together with the pre-fix discovery and both failed
common-tree preparation attempts. Tar metadata and account/work-directory projections are
explicitly mapped by original and published hashes in PROJECTION.json.

RECOVERY_SCOPE.json distinguishes the earlier local preparation failures,
preserved from observed tool output, from the complete retained remote attempts.
The initial local raw files did not survive the executor reset. No missing log
or old source version is claimed to have been recovered or reconstructed.

Reproduce in an authorized clone with the pinned historical objects and NumPy:

~~~sh
python3 -B tools/hcsn/verify_editing_evidence_migration.py --output-dir /tmp/hepta-migration-new-run
python3 -B scripts/hepta-docs.py verify --profile development
~~~

Use an absent output directory. Missing historical Git objects fail explicitly;
the resolver never fetches them or substitutes current-tree material.

The source candidate passed the full development profile with legacyPaths=0
and historicalEvidenceRevalidated=false. Historical verification was performed
separately by the two real consumers. The publication artifacts were collected
after those source gates; integration on the latest target still needs its own
ordinary gate. No release, runtime, model, promotion or RSI claim is made.
