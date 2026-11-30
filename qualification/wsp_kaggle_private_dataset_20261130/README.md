# Private whole-file Dataset mode

This is an uninstalled draft of a formal, source-bound account mode. It creates one private Dataset version containing complete original files, verifies its exact provider identity, and downloads every file from that version to verify complete bytes before a kernel may mount it.

The existing batch launcher, reservations, jobs and unknown operations are unchanged. The new entry loads the complete SHA-pinned original account launcher and reuses its account-selection, override-denial and isolated OAuth-refresh functions. Credentials remain in their existing host-local store. No caller account, credential path, state path or upload credential can override that guard.

A durable claim precedes the first blob operation. Blob-token acquisition, anonymous complete PUT and Create have distinct dispatch/ACK records. Same-key create never repeats a Dataset write. A lost Create response permits only source-bound read-only reconciliation of the original ref. An HTTP 401/403, transport error, or JSON error code 404 never establishes absence. Opaque provider URLs and tokens are retained only in the private journal.

## Whole inputs and resources

The manifest must name one fixed profile: Renewal permits eight files of at most 128 MiB each and 256 MiB total; the independent Laya profile permits eight complete files of at most 1 GiB each and 2 GiB total. The selected profile is in the immutable manifest and semantic identity. No original model, NumPy wheel or source object is split to evade a cap. Inputs are verified before provider use; space for the full readback plus 160 MiB of bounded journal is checked before upload.

The manifest preserves mounted flat name, original logical name, complete byte count and SHA. A renamed .bin remains the same complete input object. Raw versioned download, explicit HTTP Content-Length and whole SHA must pass. The later kernel must independently verify mounted complete files; Dataset creation is not evidence of model execution or numeric qualification.

The aggregate license is explicit and must fit the actual components. Public source notices and NumPy wheel licenses remain intact; this module does not assign CC0 or assert that an untested provider license identifier is accepted.

## Metadata and qualification

The read-only kernel command checks the exact original ref, version and complete source before reporting the raw presence/type/value of enableInternet. This is a provider configuration observation, not proof of DNS or successful outbound traffic.

The ten controls use manufactured files/responses, the pinned official SDK serialization, and the exact original pure guard functions. They make zero provider calls. The original guard reference is a control input only. The protocol remains DRAFT until those controls and independent source review complete. No installation or provider mutation is authorized by this draft itself.
