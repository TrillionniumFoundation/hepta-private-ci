# Independent static review of the receive boundary

The collaborating Chain auditor (`/root/chain_pouw_audit`) read the client helper, its worker and initialization call sites, the worker cleanup, and the bounded event sink. This was a source review, not an independent execution of this patch's tests.

The review checked the following properties in the proposed scope:

- A recognized critical lifecycle payload decoding failure yields a fixed InvalidData message without the payload.
- The worker delivers Disconnected and exits its receive loop. Pending requests are subsequently completed with the same error.
- If the bounded event queue is full, the fixed terminal reason is retained and becomes observable after queued events drain.
- Initialization uses the same fallible helper and cannot construct an observed connection after such a failure.
- Unknown method names retain the previous forward-compatible behavior.

The reviewer reported no bypass in this scope. They also explicitly retained the validation distinction: malformed-message WebSocket checks and the actual driver's synthetic failed-provider case are separate tests, not one malformed-message injection through the whole driver stack.

Our own adjacent source check found that outer JSON-RPC decoding failures already set InvalidData and break the worker. The new patch repairs the inner typed notification conversion that previously returned None. The native driver rejects Disconnected and Lagged in its original observe operation; it publishes a pending capture only from that original operation's successful terminal result. Its interrupt grace path does not substitute a new successful observation for an earlier failed result.

The review makes no assertion about production authority, training consent, payment eligibility, or notification kinds outside the explicitly selected lifecycle boundary.
