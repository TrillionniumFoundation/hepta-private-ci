# Distribution failure observation v1

## Problem and change

The published no-site alias science run ended at an HTTP 404 during the `google` module's distribution admission. Its old request log appended only after successful headers, and its rejection context omitted the owning distribution name/version. Therefore the exact failed owner and URL are unknown in that historical run. This patch records a request attempt before opening it, and records ordered namespace owners plus the active owner before each check. It does not infer a historical owner.

The original HTTPS host, redirect, response, complete body, whole-wheel digest, RECORD and loaded-file gates remain. All attempts now count toward the original 256-request cap; failures propagate their original exception. `body_complete` is set only after expected body size, EOF and deadline checks. A body read error leaves the preceding state, never a successful completion. The existing diagnostic byte cap still applies.

## Frozen offline validation

The three modules in `source/` and their exact bytes are closed by `SOURCE_FREEZE.json`. `validation/check_observer.py` checks its caller-pinned own digest and that source freeze before importing the modules; it checks all identities again afterward. The requested Python runs with `-I -S -B`, assertions enabled, a 30-second internal limit, a 45-second managed limit, 256 MiB memory and one CPU quota. The six cases are declared before execution:

1. HTTP 404: one attempt, exact URL/status/type, original exception object, zero received body bytes.
2. Transport reset: original exception object, bounded error text and recorded failed attempt.
3. The original 256-attempt cap rejects before another opener call.
4. Content-Encoding rejection retains the original admission error and closes its response.
5. Successful three-byte response retains exact bytes/cost and closes its response.
6. Two namespace owners: persist both exact name/version pairs and the active failing owner through the real rejection writer.

Declared totals: six cases, four synthetic opener calls, two synthetic distribution-owner calls, zero actual network/provider/model calls. Both standard urllib network entry points are replaced with fail-closed guards. The namespace path is a newly created owned fixture inside the fresh validation output. No package installation or real cloud work occurs.

## Execution and scope

Publish and read back all sources before sending the single fixed managed request in `VALIDATION_REQUEST.json`. Retain actual managed exit/stdout/stderr and the full RESULT. No result is asserted by this protocol. These tests concern error observation with synthetic network responses; they do not qualify a complete import closure, installed distribution, ABI, checkpoint or multimodal forward. A later full profile must separately freeze and qualify its assembled source. The unresolved existing metadata job is not resubmitted by this change.
