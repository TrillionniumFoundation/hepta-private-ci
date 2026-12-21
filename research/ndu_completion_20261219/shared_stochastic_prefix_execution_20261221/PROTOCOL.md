# Single local Fraction qualification: owned child and actual wait

Status: collector source candidate; no scientific launch is authorized by this document. The scientific five-source candidate remains cafe774c77d03e0cd4ff2233dea5e90ae22898d39e2b9f4bbc8e93676be97b54. Its scientific freeze binds the 145 cases / 1849 atoms / 4018 comparisons, CPython 3.12.16 binary, and 60 standard-library files observed in a metadata-only isolated import probe. The probe imported no scientific source. It does not freeze the entire operating system or all shared-library transitive dependencies.

## Frozen identity and launch

Create this directory's SOURCE_FREEZE.json from exactly run_once.py and this protocol, plus the exact scientific SOURCE_FREEZE.json identity, `wait_seconds=60`, and `cleanup_wait_seconds=5`. The collector verifies both supplied freeze SHA256 values, its actual entry file, all five scientific files, its two files, interpreter version/binary, and the declared stdlib file identities before and after. Run with the exact absolute frozen interpreter and `-I -S -B`; optimization is disabled. Publish and read back the scientific and outer sources/freezes before the unique authorized invocation.

The collector creates a new output directory outside both source trees. It launches precisely one owned Python child with the same isolated flags. A frozen bootstrap adds only the already-verified scientific directory to sys.path, then executes the fixed check_shared_prefix.py entry with the requested new qualification directory and publication. The scientific directory may contain non-code review documents, but no extra Python modules or directories. No candidate child import or execution occurs during preparation.

The child has no subprocess/fork/exec/network/model/dataset operation. Ordinary standard-library imports and the fixed exact_models.py are its only code dependencies. The separate import probe is a declared byte-bound scope, not a claim that every future runtime module or operating-system dependency was transitively frozen.

## Wait, exceptions, and cleanup

The outer is the sole waiter for the child and requires default SIGCHLD handling. It invokes actual Popen.wait(timeout=60). A timeout is recorded even if the child exits during subsequent cleanup. Any exception after launch, including handled SIGTERM/SIGINT, enters finally; if no real wait result has been obtained, it kills only its own still-unreaped Popen child and invokes actual Popen.wait(timeout=5). It neither reads unrelated process metadata nor signals numeric PIDs obtained from procfs. There is no process-group kill and no claim about an unbounded descendant tree.

Events during the owned-child interval append to an in-memory list and perform no file I/O. Thus an event journal write failure cannot interrupt the cleanup path before the real wait. stdout/stderr are direct binary file streams opened before launch and flushed/fsynced/closed after the wait. Cleanup failures remain explicit, and a missing actual wait can never pass. SIGKILL, host loss, severe I/O failure, or repeated external interruption can still prevent publication; preserve the external nonzero/unknown observation rather than infer cleanup or retry.

The 60-second science wait and the additional 5-second cleanup wait are bounded waits, not an absolute bound on identity hashing, stream I/O, manifests, or external tool scheduling. No automatic retry, changed budget, or changed science is permitted.

## Evidence and pass gate

START.json records the exact child command and preflight identities before any launch. CHILD_WAIT.json records the actual returned child exit, timeout, owned-child wait completion, events, and exceptions. RESULT.json additionally requires unchanged identities, real child exit 0, no timeout/failure, all five expected scientific output files, matching manifest bytes, 145 cases, 1849 atoms, and 4018 individually saved passing comparisons. MANIFEST.json binds all outer and nested output files other than itself.

A JSON wrapper_return_code or passed field is not the actual outer process exit. The caller must separately retain the exact exec request, initial tool reply, any session waits, final original tool reply with actual outer exit, and complete outer stdout/stderr. If a final manifest or stream fsync fails after an earlier JSON file was written, the nonzero/incomplete outer observation prevents acceptance. No missing receipt is synthesized from the intended command.

The caller uses a new private execution directory for these tool records. The original science output remains read-only after completion. Only after full closure may it derive a public projection; PIDs, private paths, tool capability fields, and private launch identities remain outside that projection.
