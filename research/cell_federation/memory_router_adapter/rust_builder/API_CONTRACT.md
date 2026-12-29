# Real Memory builder: source contract

This executable source calls the pinned public Rust API. It has not yet
been typechecked or used for a model-control experiment at this commit.
The caller/owner and finite acceptance protocol still need implementation
and independent review. Earlier arithmetic and HCSN runs are not evidence
for these new files.

## Invocation and bounded results

The binary takes exactly two absolute paths: a strict JSON request and a
previously absent result directory. The request uses wire.rs's explicit
initial or compare operation. No input is interpreted as a shell command.
Request parsing and execution-identity checks precede journal creation;
their failures therefore have no model calls, as established by this
specific control flow. The external caller must retain raw input/stderr.

Every loaded artifact and manifest is copied, create-only, into the new
directory before its corresponding public constructor is invoked. The
complete selected configuration, raw/encoded query, actual source set,
dimensions, artifact/head/profile identities and constructor call IDs are
bound into the result. These immutable bytes remain independently readable.

A raw origin contains the full real-head readout and value, four clipped
words, actual call/execution IDs and the full endpoint binding. Its identity
is Digest32 over the exact UTF-8 body_json bytes supplied with it. Receivers
retain these bytes and verify the digest; they do not silently reserialize
the object into different purported original bytes.

declared_api_source_commit identifies the required library source. It is
not proof of the build. The controlled caller must verify the complete
pinned library/build manifest and executable bytes, and bind that actual
build receipt into its owned origin. A caller-provided JSON assertion alone
cannot establish either build provenance or current source authority.

A zero process exit means a complete durable result, which may itself be
a refusal. A nonzero exit, malformed/missing result, changed file identity,
unmatched API request or inconsistent return prevents owner adoption.
No result grants publication or useful-work authority.

## Initial and comparison calls

For an ordinary successful initial operation, explicit computational calls
are one artifact constructor, one port constructor and one raw predict.
There is no head comparison or active-output reuse.

A compatible compare constructs two artifacts and two ports, then performs
one owned active-artifact head_edit_bound. Both modes enforce identical
dimensions/first-layer words through that real call and validate both
returned arithmetic/drive profile fields. At least four actual heads are
required; port padding is not used as head coverage.

uniform_same_query rejects changed actual raw query bytes before library
calls. With a compatible query, its selected-head raw bound is clipped to
the router projection's diameter 2Q. A bound exceeding the original H4/H2
budget refuses before candidate predict, with its real constructor/bound
work retained. There is no automatic mode fallback.

fixed_drive_pair also obtains the compatibility bound, but its admission
quantity is the difference between retained actual active drive and one
new candidate readout. It does not reuse the head bound as a changed-query
uniform guarantee. Neither mode reevaluates the active model. The owner
must supply active drive/config/query from its own immutable active record.

A passing uniform precheck and each fixed-pair attempt execute exactly one
candidate predict. The returned head count, integer range and bit projection
are checked. The candidate readout/origin is retained even if the measured
pair bound then refuses. For uniform mode the observed clipped difference
must also fit the actual owned head bound.

The scalar gate uses exact u128 cross multiplication:

    (3 * distance_q24) / (64 * Q) <= 3276775 / nu_denominator

nu_denominator is 12884901888 for serial H4 and 8589934592 for atomic-batch
H2. The distance is at most 2Q. These are the original function-drift
thresholds, not fixed-point distances. No float tolerance or budget
relaxation is introduced.

## Remaining owner obligations

Compare records both the complete active origin identity and full active
version identity. Their wire encoding is checked, but the CLI does not
authenticate a public caller. The owner must match its exact snapshot,
artifact/config/query bytes, retained readout and full parameters after
out-of-lock construction, then enforce its full-map budget and canonical
alias rules. A stale construction is refused with cost retained.

The new owner must also retain original evaluation provenance on pending
replay, preserve pending state on aliases/refusals, carry each executed
historical origin, and hold the approved authority guard across actual
model/Cell use and publication. The CLI's scalar result does not discharge
these duties. No old frozen owner is modified by this executable.
