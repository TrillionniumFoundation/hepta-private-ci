# New Flight019 preparation request budget

This candidate changes allocation for a newly constructed Ctrip user-10 `prepare`
request. It does not extend an already-issued request, the preparation owner, the
21,500 ms preparation deadline, the resource lease, or the task deadline.

The first request ceiling is 12,000 ms. Its effective cap is the smaller of that
ceiling and `min(preparationDeadline, resourceExpires) - now - 6,000`. A remainder
of at most 6,000 ms is refused before request construction. The existing caller
deadline, resource expiry, cancellation, overflow and response return checks still
apply. The transport ceiling is 12,500 ms, retaining the original 500 ms framing
margin; the unchanged socket transport clamps every read to the actual request
deadline and checks cancellation. No later response is accepted.

Other packages or users retain 9,500 ms for the first prepare request. Other
operations retain their original 7,000 ms cap and original transport behavior.
The full original 018 GeneralAppResource class is retained, with three exact
budget operands replaced in `start` and `permissionRpc`. A new small helper
contains the allocation rule. The original missing-source class is not rebuilt
or reconstructed. The verifier removes only those three declared hooks and
compares the entire original class, including all methods, fields, exception
regions and synthetic members. Five corrupted-class controls must be rejected.

No change is made to BackgroundDisplayBroker, ProfileOwnedTask,
PublicOwnGroupPhysicalReader, the preparation worker, protocol authentication,
launch count, main/cover display protection, or action authorization.

## Why the apparent read-elision alternative was rejected

Actual frozen018 bytecode, not mock fixtures, establishes that the physical
reader first calls ProfileOwnedTask.readPublicInitializationWithChainRetry,
which requires both the exact owned root and leaf before invoking its callback.
Removing the first initializationState read would fail
PROFILE_INITIALIZATION_LIVE_OWNER_REQUIRED. The existing public observe entry
is not a cheaper equivalent; it retains the full tree/history read and different
deadline/permission semantics. Both readings and their guards therefore remain.

## Evidence and limits

The original Flight018 request entered prepare at 760711603 and expired at
760721097. Its failure at 760721124 was 27 ms late. That historical failure is
unchanged. Its original preparation deadline was 760729482. Applying the new
allocation to those recorded input values would produce a cap of 11,879 ms,
deadline 760723482, and a remaining 6,000 ms. This is a bounded arithmetic
counterfactual, not proof that the unobserved response tail or subsequent
preparation stages would complete. New phone execution remains required.

HOST qualification uses the actual combined JAR helper, unchanged transport and
return-deadline functions, original protocol parser, full class preservation,
and the frozen JD019 regression runner. A deterministic clock and synthetic
request fields are test ports only. No phone, socket, launch, model execution,
signature, installation, or business success is performed or claimed.
