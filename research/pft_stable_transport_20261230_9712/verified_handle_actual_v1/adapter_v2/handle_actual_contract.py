"""Pinned historical identities and unchanged actual capacities; no numerical work."""
PRIVATE_ROLES = [
    "forward_input",
    "withdrawal_input",
    "expected_full",
    "expected_withdrawn"
]

PINS = {
    "forward_input": {
        "bytes": 792009,
        "sha256": "0794943f13a3967808999f60c4ddcac6e493c7485ea45b54c5e733eb29b81e4f"
    },
    "withdrawal_input": {
        "bytes": 995015,
        "sha256": "d0491dfbf0063a5f360d615019ff1d6e88ee84b38efd92583b35246911e73d44"
    },
    "expected_full": {
        "bytes": 800573,
        "sha256": "20c6d2a24fcf521ceb0fb07d9adfface375ccb26d3f586ff81ce474b5db41d18"
    },
    "expected_withdrawn": {
        "bytes": 790089,
        "sha256": "37a8cfebb14d6aef47639c26b58e65de62d93ac29da7dedcddb72d479ad7cdd9"
    },
    "context_metadata": {
        "bytes": 4265,
        "sha256": "10cce968608ca1507e18ea82f5a38a8ce8d643634c2eff5037e9156eb5911f72"
    },
    "wire_public": {
        "bytes": 106722,
        "sha256": "cdf59ce7f68085e414e7412144624a714a8e7f89322150caf119a17a56d01839"
    },
    "wire_seal": {
        "bytes": 1824,
        "sha256": "cbdb85862d7f7a7faa1c92deb8e4ec1760a2b7d622ca79b0c4733188f4ca8e7b"
    },
    "wire_operator": {
        "bytes": 22579,
        "sha256": "d9c03ce15b8ba04c403b0a728c766bfe28b845d348725a189b96c5ef46a59e7e"
    },
    "wire_source_freeze": {
        "bytes": 19868,
        "sha256": "178d12270a2ad48537a6e101bb77572e69a454eb212db70825bee7ff49d9ffec"
    },
    "ancestor_public": {
        "bytes": 114096,
        "sha256": "16abd9a0168df005284d9f1bd95811dde16fb61bacbb8a7b8f90ac4cd803a66c"
    },
    "package_manifest": {
        "bytes": 31461,
        "sha256": "e7235c463c6db94b9cf0cd5d334e81e2cbee0597e8fddb46b3d3df3db87b82dd"
    }
}

QUALIFIED_PINS = {
    "qualified_source_freeze": {
        "bytes": 2643,
        "sha256": "99835d6fcc4b8e3738a885a70a1f33b16a54cd0c9e132c033c3d1e6afb19c66c"
    },
    "qualified_controls": {
        "bytes": 345984,
        "sha256": "429eb6f7f20952e7d3efe13afd41b3d75945a44ad15f3eecfe1b9af3aa66cd5f"
    },
    "qualified_operator": {
        "bytes": 8313,
        "sha256": "61aed62fb66e725264350284bdcacac620ae52a8871d5e16dff43f7bc116bdb4"
    }
}

ARENA_LIMITS = {
    "max_states": 16,
    "max_additions": 16,
    "max_removals": 32,
    "max_payload_cache_bytes": 16777216,
    "max_state_charge_bytes": 67108864,
    "max_input_bytes": 8388608,
    "max_wrapper_units": 100000
}

CONTEXT_BUDGET = {
    "max_additions": 128,
    "max_batch_lines_per_column": 128,
    "max_batch_segments_per_column": 128,
    "max_columns": 768,
    "max_fraction_bits": 4096,
    "max_global_segments_per_column": 4096,
    "max_payload_bytes": 2097152,
    "max_raw_bytes": 8388608,
    "max_state_bytes": 4194304,
    "max_tag_bytes": 128,
    "max_tombstones": 256,
    "max_union_lines_per_column": 8192,
    "max_work_units": 5000000
}

CONTEXT_SHA = "77576561209f36f253376443fc6c0a832013119c7ca3aa104db60080fa39073d"
HISTORICAL_ARCHIVE_SHA = "6f361ed0c4c438beeb6bb14e357b026974e8b847894a8c405f23873520b1fa90"
INPUT_SCHEMA = "hepta.verified-handles.actual-inputs.v1"
ACTUAL_FREEZE_SCHEMA = "hepta.verified-handles.actual-freeze.v1"
REVIEW_FREEZE_SCHEMA = "hepta.verified-handles.actual-source-review.v1"
