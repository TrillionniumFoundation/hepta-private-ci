# Symmetry archive readback observability repair — preserved design v1

Status: source preparation only. No patch is installed and no fixture, cloud task, SDK, model, or scientific function has run.

## Established evidence

The original request is wsp-bd719729-fixed-field-saved-symmetry-v1. The complete 40-record original phase journal contains four archive_put RETURN records followed by archive_readback_verify RAISE with only builtins.OSError recorded. The original source puts the science wrapper after successful private archive staging; this invocation did not reach that wrapper. Original submit_attempts is one. The normal later stage-inspect returned ABSENT_THIS_READ for four objects. This later, non-atomic observation does not erase the earlier PUT RETURN records and is not a proof of historical absence or remote termination.

The exact failing syscall, errno, HTTP status, remote response, and temporary-file phase were not retained. Current disk availability cannot establish historical ENOSPC. Static code uses the same destination for PUT and readback. No path, chunk-protocol, or download defect is yet proven.

## Proposed minimal change

Preserve the original request destination, HTTP method/parameters, chunk size and markers, response limits, no-retry behavior, strict archive length/SHA verification, original exception object, profile and authorization gates.

Add a context-scoped readback observer. It is inactive outside the original archive_readback_verify operation. Record typed phase boundaries for temporary-directory creation, download, local stat/read and cleanup; record bounded HTTP status after response entry without copying credentials, query parameters, headers, bodies, URLs or arbitrary exception text. Retain the exact already-bound remote request path privately. A public projection contains only bounded identifiers/digests, input bytes/SHA, fixed phase labels, exception module/class, numeric errno/status, and a fixed reason enum.

The private observation is create-only, mode 0600, bounded, fsynced, and identity-bound to the original journal/payload. Diagnostic failures cannot replace the original exception, change acceptance, cause retry, or grant release/resume/scientific execution. If private evidence cannot be written, a bounded secret-free stderr projection may report observation retention failure; it must not claim durable artifact custody.

The observer will not extract str/repr(exc), response bodies, authentication query values, headers, traceback locals, or private session capability values. Four PUT returns are recorded as returned calls, not proof that a complete remote archive persisted.

## Fixed finite regression plan

Prepare deterministic, synthetic, offline cases for one/four chunk success; four returned PUTs followed by local ENOSPC; GET OSError with/without errno; 404/503; malformed JSON after 200; temporary-directory create/stat/read/cleanup failures; equal-length wrong readback hash; diagnostic-sink failure and existing-output refusal; hostile exception text; inactive/foreign context privacy.

Fixtures use mock contents/HTTP boundaries, never a real provider or private scientific inputs. Freeze expected call counts, original exception identity, phase/status evidence, and forbidden-secret absence before execution. The test package remains unexecuted until separately admitted. Planned limits: wall at most 10 seconds, CPU 5/6 seconds, AS 256 MiB, bounded records and output.

## Pending work

Complete exact baseline byte bindings, implement the small observer and shadow adapter diff, independently review path/chunk/download evidence, and freeze fixtures and source. Installation, original cancellation, remote reconciliation, and science dispatch are outside this package.

