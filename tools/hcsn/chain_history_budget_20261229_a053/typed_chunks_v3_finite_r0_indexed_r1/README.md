# Typed chunks v3: exact archive representation and indexed reads

This isolated research package preserves supported stored-NPZ bytes, F32 parameters, F64 parameters and uint8 metadata without lowering precision. It is not connected to an ordinary Owner, consensus, a network provider or automatic adoption.

## Status at publication preparation

- **R0 has one completed finite qualification:** nine groups and 206 assertions passed, including two frozen models deserialized after exact archive reconstruction. No inference, training or adoption ran.
- **R1 completed a separate finite comparison:** six groups, 1,400 assertions, 36 constructions and 1,272 read attempts including 14 expected rejections. A complete original archive has been created and byte-checked in place; independent original-log reconciliation has completed. The complete 35-member archive is now saved in Library; its private Library identifier is excluded from this public package. Original small records are included. No production throughput result is claimed.
- Private model archives and host-specific controls are excluded. Complete original evidence is retained privately; source hashes do not replace unavailable model inputs.

## Files

The format module validates the pinned manifest and typed extent. The publisher splits full supplied stored NPZ bytes into scalar-aligned bodies, retaining original local headers and the central-directory tail.

The retained-r0 directory contains the original linear-scan reader. candidate/reader_v3.py contains the indexed reader. The qualifier explicitly binds both source buffers to the same format module; retained-r0 is a source artifact, not a normal Python import package.

The qualification tools, independent payload oracle and qualifier define the fixed author-only stdlib comparison. The unchanged mixed_npz_reference_v3.py is the R0 reference and is not imported by the R1 protocol.

## Representation and boundary

Supported arrays are nonempty rank 1–8, C-order NPY v1, with little-endian F32/F64 parameters and a one-dimensional uint8 member named metadata. NPZ entries must be unencrypted ZIP_STORED with bounded ordered extents. The archive cap is 256 MiB. Empty/scalar arrays, compressed NPZ, F16/BF16 and arbitrary large streaming are not supported.

Publication consumes the full archive. Slices fetch intersecting payload chunks. A receipt's pinned archive digest is an expected identity, not proof that unrequested archive bytes were read. Full materialization also verifies all payload/member/archive identities and ZIP structure.

Under validated positive contiguous chunks, R1 adds O(M) construction work and offset references. Nonempty metadata selection is O(log m+k); a non-tail query may inspect one extra sentinel. Empty slices inspect no chunk entries. Hashing, copying, transport and full materialization are separate costs.

Cache limits count retained body bytes, not process RAM. The provider owns its transport, allocation and timeout behavior. Content identities confer no training quality, actor authorization or adoption authority.

## Qualification access

Original evidence preserves expected rejections and the real terminal. R1 used three author sizes, 36 constructors, 1,272 read attempts and 1,258 returns. All nine timing pairs remain, including slower construction outcomes. There was no minimum-speedup gate. R0 baseline calls in this new comparison do not replay the original R0 qualification. See FINITE_RESULTS.md and INDEX_CORRECTNESS.md.

Host-specific wrappers, environment pins and one-use dispatch contracts stay in private evidence. Public source is not an execution authorization or a claim that another machine has the qualified runtime. No private model, host address, credential or deployment request is published.

The comparison's disk-accounting helper uses os.statvfs. The actual qualification was Linux-specific; the host-path-free public source is not a Windows qualification claim. COMPARISON_DESCRIPTION.json is a derived description, not the original execution supervisor or an invitation to replay the completed task.
