{
  "schema": "hepta.pred-count.combinatorial-oracle.independent-review.v1",
  "status": "source_and_frozen_buffer_review_no_blocker_found",
  "source": {
    "git_blob": "1daead962623885c5a1eb5903707aed85a69acd1",
    "bytes": 6513,
    "sha256": "9b5315453715be989bf808984b19f2875513e3112091a997e70d5bca49c6dcab"
  },
  "proof_blob": "99856055417490a6221d51b4e31a127079a3d830",
  "author_result_blob": "5879acea3382c00833d8b81c46a3743ec8d2ee17",
  "fixture_manifest_blob": "c2124adfdf1f45093018203ab030c8ebbf05263b",
  "complete_fixture_capsule": {
    "git_blob": "d972c188c74cc288bfe1d770a0b722b567918fcd",
    "bytes": 1429369,
    "sha256": "d8b06772203664aaf6139de22466b9b4112c2e6257f46d749f50e17b9bd00207"
  },
  "mathematical_review": [
    "For all-zero observations, f flips determine r=f+1 alternating nonempty runs. Starting sign is final sign XOR parity(f). Splitting c zero positions into r0 positive run lengths and t-c one positions into r1 lengths is a bijection; comp(0,0)=1 and impossible compositions return 0.",
    "XOR by a constant observation swaps endpoint only. XOR by an alternating base observation complements every transition indicator, yielding transformed flip count t-1-f and endpoint z XOR b_last. This transformation is a bijection on complete latent paths.",
    "If only the last observation is flipped, c_base=c_new+1 for z=b_last and c_base=c_new-1 otherwise. The code applies this shift to the composition oracle, including the off-pattern append to an alternating t63 prefix.",
    "Each fixed endpoint/flip marginal equals C(t-1,f); fixed endpoint/match equals C(t-1,c-I[x_last=z]); match total equals C(t,c). These count path choices and do not authenticate a caller-supplied history.",
    "t0 is handled separately with exactly two seeds and no flip trial. t1 first-symbol overwrite in the fixture factory correctly generates both first observations."
  ],
  "representation_review": [
    "Pascal entries, composition products, table values and u64 words use BigInt. Number conversions are limited to bounded indices, u32 header constants and byte values <=255.",
    "Layout matches PCT1/version1/commit1/t/payload66560/max64/signs2/width64, reserved bytes32..63, complete observation prefix64..127, and 8320 little-endian u64 words at offset128.",
    "Observation buffers match PCE1/version1/expected t/symbol/next t/operation0/reserved0.",
    "The 8 frozen examples cover genesis append0/1, all-zero t1 append0/1, real all-zero t63 append0/1 and real alternating t63 append0/1. They are valid positive cases; later rejection/alias/current-owner cases require separate frozen inputs."
  ],
  "independent_performed": {
    "full_source_and_proof_read": true,
    "manifest_and_capsule_read": true,
    "capsule_sha_checked": true,
    "buffers_base64_decoded": 24,
    "buffer_lengths_and_SHA_checked": 24,
    "all_headers_and_ordered_prefixes_checked": 24,
    "author_oracle_functions_reexecuted": 0,
    "latent_path_enumerations": 0,
    "HIA_parse": 0,
    "HIA_compile": 0,
    "CoreVM": 0,
    "native": 0,
    "owner": 0
  },
  "author_result_scope": "The root-author's exact BigInt enumeration and margin counts are retained in its result blob. This review did not rerun that qualification and does not reattribute its counts.",
  "conclusion": "The formulas and bit order are suitable as an independent complete-frame reference for a later separately authorized numerical gate. Neither this reference nor its frozen expected bytes establishes that the candidate HIA program has compiled or executed."
}
