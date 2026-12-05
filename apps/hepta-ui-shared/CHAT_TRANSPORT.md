# Agent conversation transport

`codex-hepta-matrixd::chat::AgentChatSession` connects ordinary App Server
conversation operations through the existing Agentd SessionIngress. Its client
identity is `hepta-ui-chat`. It uses the Agentd identity, spawn generation,
ready/unfenced health and exact initialized App Server home checks shared with
the Matrix bridge. Commands recheck health before dispatch; this observation
does not make revocation atomic with a later request.

## Scope and durable conversation ownership

Trusted host configuration fixes the project and workspace. Every thread read,
resume, send and cancellation checks those values and the persistent
`hepta-ui-chat` thread source. Listing filters are also revalidated. App Server
owns persistent history; this adapter does not rewrite model history.

Sending uses `thread/queue/reconcile`, a stable client message ID and the
canonical payload digest. After an uncertain response, reconciliation keeps the
same ID and text and uses `ReconcileOnly`. A missing result describes current
absence and cannot establish that an earlier request will never admit later.
The host must retain that operation identity. Queued and persisted responses do
not establish completion. Cancellation acknowledges the request; a later
observation must establish interruption. Creation is not automatically retried
after an uncertain response.

The presentation session generation and Agentd spawn generation are separate
namespaces. In-process hosts supply both explicitly. Neither is accepted as
agent, workspace or executable authority from an incoming chat command.

## Timeline and approvals

Timeline reads use bounded persistent item pages and the latest turn metadata.
Only an observed in-progress turn has an active turn ID. The connection-local
cache holds at most 50 live message observations, each bounded to 16 KiB.
Persistent rows and turn metadata take precedence over that cache.

A live row is inserted only when a separate, complete, bounded active-turn item
window proves its ID absent. That proof includes all raw item kinds, the exact
turn and unique item identities. Partial, oversized or duplicate windows
suppress insertion. Cached text never replaces or evicts persistent rows, and
older history pages receive no live insertions. Persistent polling continues
when live insertion is suppressed. Display truncation includes the visible
marker `[Display truncated: additional message content omitted]` within the
size bound; it does not invent a continuation cursor.

Tool approvals are rejected and exposed through `approvalRequired`. The caller
can direct the user to an authorized approval surface. Event lag or disconnect
fences the connection; reconnecting requires a fresh host session. Polling is
the implemented delivery mechanism.

## Local stdio executable

`hepta-agent-chat-host SOCKET AGENT GENERATION PROJECT WORKSPACE SESSION` is a
JSON-lines executable. It accepts bounded newline-terminated frames on stdin
and writes one result envelope per request. Local process and socket access
supply authority; `SESSION` is a correlation identifier. This executable uses
the supplied generation for both its Agentd connection and presentation
session. Embedders that need independent generations use the Rust API.

The executable opens no network listener and performs no login, credential
issuance or agent provisioning. Its caller owns process lifetime and must
preserve exact reconciliation identity after an uncertain mutation. Ending
stdio is not confirmation that a remote turn was interrupted.

This source tree does not implement a native GUI `--chat-config` option, an
installed sibling-executable launcher, or host-digest verification. Installing
or launching the stdio executable remains an explicit integration task.

## HTTP adapter and browser boundary

The existing browser DTO uses same-origin POST `chat/request` under the
ui-control base URL. The production HTTP deployment is external to this tree.
Its authenticated handler must select the configured `AgentChatSession`; it
must not derive agent, workspace, project or executable authority from JSON.

`AgentChatSession::into_http` requires a `ChatCookieAuthenticator`
implementation. There is no default authenticator. The verifier must check
session expiration and revocation on every request. The adapter checks the
configured principal, exact Origin, CSRF, method, media type, bounded frame,
schema and presentation session/generation before dispatch. It supplies no
HTTP listener or deployment credentials.

Presentation-session issuance must be independent of the console's
`runtime.read` permission if the deployment supports principals with chat
access alone. An unavailable endpoint remains unavailable; the adapter does
not infer connectivity from a successful runtime view or issue fallback
credentials.

## Qualification boundary

The owner suite exercises production `AgentChatSession`, `AgentdClient` and
`RemoteAppServerClient` through real local sockets against scripted Agentd and
App Server protocol peers. It also tests scoped timelines, bounded live text,
approval rejection and HTTP authentication boundaries. Shared wire tests run
in the current complete control-core package, preserving both inherited
contract checks and current presentation checks.

A separate fixed selection exercises the real durable queue and Core against
local HTTP response fixtures: exact admission, competing owners, caller abort,
post-start ambiguity, rollout recovery, payload and digest drift, raw-store
bypass prevention and persisted reconciliation. The qualification builds the
real CLI used by those fixtures and the stdio host from the same source.

The required workflow tests the exact source head and its deterministic merge
with an exact base, retaining immutable source identities, command exit status,
nonzero test counts and hashed logs. An earlier branch's test result does not
qualify a later source tree. These fixture layers establish neither live
provider acceptance nor external deployment, account access, release or
activation authority.
