#!/usr/bin/env python3
"""Remove byte-bound canonical and reviewed main source layers for admission.

This is a source composition proof.  It does not transfer either component's
native, Rust consumer, capacity, or full-product qualification.
"""

import copy
import hashlib
import json
from pathlib import Path
import sys

MANIFEST = "hia/memory_projection_digest_composition.json"
MANIFEST_SHA256 = "5998e9c1d407b0f62b2fbd44c6a16c1399d8ac0e1227f039a2efe04ba3901720"
PREDECESSOR = "d5c767efe11f76e024f3e34d2f54ee8a1cb03a00"
DIGEST_MODULE = "memory_projection_digest"
CANONICAL_MODULE = "memory_projection_canonicalize"
SOURCE_FIELDS = {"source_sha256", "source_git_blob"}
PRODUCTION_PATHS = {
    "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "codex-rs/hepta-memory/src/cognitive_store.rs",
    "codex-rs/hepta-memory/src/lib.rs",
    "codex-rs/hepta-memory/Cargo.toml",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
}


def identity(content):
    assert type(content) is bytes
    return {
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(content)).encode() + b"\0" + content
        ).hexdigest(),
    }


def exact(expected, content):
    assert type(expected) is dict
    assert set(expected) in (
        {"bytes", "sha256", "git_blob"},
        {"path", "bytes", "sha256", "git_blob"},
    )
    assert type(expected["bytes"]) is int and expected["bytes"] >= 0
    assert identity(content) == {
        key: expected[key] for key in ("bytes", "sha256", "git_blob")
    }, expected.get("path", "composition input")


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def source_fields(content):
    row = identity(content)
    return {"source_sha256": row["sha256"], "source_git_blob": row["git_blob"]}


# BEGIN EXACT GAUSSIAN192 REGISTRATION
GAUSSIAN_MODULE = "gaussian_pairwise_frame"
GAUSSIAN_PROFILE = "borrowed-buffers-u32-v1"
GAUSSIAN_ALLOCATOR = "libc-calloc-free-v1"
GAUSSIAN_SOURCE_LAYER = json.loads('{"schema": "hia.private.gaussian192.exact-source-inverse.v1", "previous_source": "b865e6d08159f7df8524ddf20c3c6cc28856f3f9", "incoming_source": "14e9b584625b0605da6a29a997350da7e1569824", "source_merge": "2b80a110d5908f1acb276641f7908c0e373107e1", "historical_qualification_transferred": false, "native_qualification_transferred": false, "performance_qualification_transferred": false, "role": {"module": "gaussian_pairwise_frame", "role": "current_opt_in_production", "production_protocol_superseded": false, "replacement": null, "entry_profile": "borrowed-buffers-u32-v1", "allocator_profile": "libc-calloc-free-v1", "hia_source": "hia/gaussian_pairwise_frame.hepta", "production_link_sites": ["codex-rs/utils/hia-native/build.rs"], "production_entry": "The explicit gaussian-pairwise-native Neuron feature selects its safe six-argument Gaussian frame bridge and the independently guarded gaussian-pairwise-frame owned linker. The fixed profile admits only the complete B3 seven-section object with its single export and calloc/free imports. Default and ordinary hia-native dispatch remain unchanged. This declares the local library opt-in, not typed business-owner adoption, allocator-failure recovery, historical qualification or whole-product qualification; each final source tuple must run its complete original build and consumer gates.", "consumer_packages": [{"package": "codex-hepta-neuron", "path": "codex-rs/hepta-neuron", "route_kind": "gaussian-pairwise-owned-opt-in-v1", "feature": "gaussian-pairwise-native", "link_feature": "gaussian-pairwise-frame"}], "source_git_blob": "4c21386b491a3f01dbed257f515b604cd71a163c", "source_sha256": "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4", "authored_from_revision": "14e9b584625b0605da6a29a997350da7e1569824", "production_source_revision": "14e9b584625b0605da6a29a997350da7e1569824", "historical_qualification_transferred": false, "performance_qualified": false, "production_owner_linked": false, "static_native_qualification_required": true, "owner_qualification_required": true, "whole_product_qualified": false, "allocator_failure_recovery_qualified": false}, "current_source_inputs": [{"path": "codex-rs/hepta-neuron/BUILD.bazel", "bytes": 2197, "sha256": "965c4fba28ec8ae07a5130bb6d7725ff661b14c8ccc2b2d2715ada3c5235eb70", "git_blob": "d7331578c19b4d3ab8a5d646b5a4309987f256ed"}, {"path": "codex-rs/hepta-neuron/Cargo.toml", "bytes": 2138, "sha256": "f0c8844945042f1da9e258a14f7b229af478025d2ee046e232c1aa44cbee3ef8", "git_blob": "62d6ca4e6c45ba40849093031affea9e603788e2"}, {"path": "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/model.bin", "bytes": 1712, "sha256": "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525", "git_blob": "ee654f4d0ab071fda1925f762a987d242ba570b2"}, {"path": "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_seed.bin", "bytes": 17584, "sha256": "606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5", "git_blob": "b29028ab0e0ec6fb7565cc638a3aa3ed2b0e2366"}, {"path": "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_t1.bin", "bytes": 17584, "sha256": "dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea", "git_blob": "97fbb6d518d28109aed5458f4aecc06fbaf3efef"}, {"path": "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_t64.bin", "bytes": 17584, "sha256": "3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273", "git_blob": "c98ae56b2c228a73589a67bbcb4fc4b5a5086a57"}, {"path": "codex-rs/hepta-neuron/src/gaussian_pairwise_frame.rs", "bytes": 11984, "sha256": "98617b637f9c4b386f26f369ba722ce58d3cfb8ceddfd6471c2615ce2f5e08be", "git_blob": "f4169e0e8bbce48558e8bcbd9e3a9182860ab810"}, {"path": "codex-rs/hepta-neuron/src/gaussian_pairwise_frame_tests.rs", "bytes": 7426, "sha256": "def7634f00cd4223e713aaf55c18ed022109329e8a2df4615e02d4db34e2f785", "git_blob": "7c6ea8ba35e023443a99a3b4d78d9b01068e0c63"}, {"path": "codex-rs/hepta-neuron/src/gaussian_pairwise_native.rs", "bytes": 3289, "sha256": "3b4ad9eb54b02b03ca5d5d405969eaeb60001879cfd47965658cd3040baebbb6", "git_blob": "a089c2381fcfa859abe04d5b3e64c473aea1bd95"}, {"path": "codex-rs/hepta-neuron/src/gaussian_pairwise_native_tests.rs", "bytes": 5157, "sha256": "1af8653104dfb8a0100f0ccdc37e4b9977e9301f4f25a6f5b464ab2bf4d7d7d4", "git_blob": "d0f692cbe29cafcb3227e817e9a548cabe87e0ba"}, {"path": "codex-rs/hepta-neuron/src/lib.rs", "bytes": 22403, "sha256": "76a52daf8ac9d600c9dc422479bb2d610ed811ac00a6f51e58c58a9993d5442d", "git_blob": "01d7637a528aa268484d70d1714c9035c9690a9c"}, {"path": "codex-rs/utils/hia-native/BUILD.bazel", "bytes": 792, "sha256": "1aef7f70140987b9e9e16099820ef903b03adf3cad0edd071991d58d1f48c5a3", "git_blob": "9304d70b8bdc4d45190a8ac36583b17b9f2a977a"}, {"path": "codex-rs/utils/hia-native/Cargo.toml", "bytes": 6076, "sha256": "7b734193c21bb39357c5055ddfc3989f69540b20ffa54bc16c6d59a14f628ea4", "git_blob": "04f1f749d66a436e946e3b505649bf5c53f77c40"}, {"path": "codex-rs/utils/hia-native/build.rs", "bytes": 19829, "sha256": "364a9d9b8cd5fffa54c05c430f1583147227d3503a12e5560a3f92285d96d2ff", "git_blob": "a041ef0d393a3e96349ee65e218a8b1599eaea73"}, {"path": "codex-rs/utils/hia-native/src/gaussian_pairwise_frame.rs", "bytes": 1023, "sha256": "103e94f317c4aefa8d4318135d11eb39644a6d157405d68e22a5838dd16415f4", "git_blob": "67831a469a6cd27890d1bb3a8d93a9da08aaccc6"}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "bytes": 32970, "sha256": "09497ce62709175b800b99c79a482c21662ea96965be375503209c1b95643ddf", "git_blob": "8124ace1a61a5a86b37e13da9e404b9fc036c312"}, {"path": "codex-rs/utils/hia-native/src/owned_allocator_object_tests.rs", "bytes": 4662, "sha256": "bbd76f70a21f0c4bfc7a1a837bec22072a53a77200ac0447a5d5033ef9c78283", "git_blob": "76e22ac214ec6ad1093af2a30dff257c90f27993"}, {"path": "hia/BUILD.bazel", "bytes": 24680, "sha256": "0a53f92e778a167c120d4201e32a3bc02faba80a73eee103035c23db0b06e79a", "git_blob": "4f2ae815af0f45a4d1e461ff97973037cc27891c"}, {"path": "hia/build.py", "bytes": 47510, "sha256": "ec6e355a7ae419e85950e8782e389fa522b68cf453eb23bedeaf6a3011a4af9a", "git_blob": "d21ceb616a1c69807e9ee187c73e7481fbf954bc"}, {"path": "hia/cargo_owned_build.rs", "bytes": 6925, "sha256": "e672b826587b2e61eddfd6a903809fb09cb7a36be3d04455e16b1bd7fcb769bb", "git_blob": "e91242f634e9e7d545854517f400ca4451b881be"}, {"path": "hia/cargo_owned_object.rs", "bytes": 8295, "sha256": "439e013779cb242ed7071756bfef8173a24a5785ddf651e6ef4c9365f637c728", "git_blob": "ae1a5318bc0e4a6f5b2f24a81c4b61cd3fbe7fc2"}, {"path": "hia/consumer_manifest.py", "bytes": 17532, "sha256": "8337c6c805987d9f2b9192c7e833fe5d65a4a9720c636abf98f403d926f93310", "git_blob": "c166710fd3296f3238a6f8bd499b26166d84c2b4"}, {"path": "hia/gaussian_pairwise_frame.hepta", "bytes": 68108, "sha256": "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4", "git_blob": "4c21386b491a3f01dbed257f515b604cd71a163c"}, {"path": "hia/owned_allocator_backend.py", "bytes": 8642, "sha256": "9d429e6da1083e18fdb0d50616bcd922c5395e042ecd5b18900c3bf33a2b3eab", "git_blob": "8e0fb4387f125154170a6af1b4d877d7b755422c"}, {"path": "hia/platform_manifest.py", "bytes": 2593, "sha256": "5448cad6f97c09582e6d33bcdd535668940456cb7859aed28108aab4d5eb9944", "git_blob": "39d02e9b349bb2009d951725f1e8d530800727a8"}, {"path": "hia/tests/test_network_host_abi.py", "bytes": 35853, "sha256": "4effeb4282e58c3f224a1103704ab1c0983b3cbcb7444832c4627c0ded9be33e", "git_blob": "2a095f40cdce8cb67cff67915f90ab2eded7e0a3"}, {"path": "hia/validate.py", "bytes": 162572, "sha256": "ecd3b454dcf871ab3dd75fc492475584bf96df40163dade7125bb8df51871050", "git_blob": "b4b4b211826e8ac7e86d63b4c5470d90265f7b48"}], "previous_registration_inputs": {"hia/toolchain.json": {"bytes": 6485, "sha256": "b7428f551ca9fe8022b9e2d7f0d3bf9e9b799ed4f0576805f133a7fa1aaa1bb7", "git_blob": "4d900f355baefbdb368e5e1e2e68c3715b50240a"}, "hia/joint_module_roles.json": {"bytes": 313833, "sha256": "2be37edd2723332d2d2719a0384488696e437c8117e09085b997ede4e4e1746e", "git_blob": "b68ce703da647dad0f4a0004beed645dc39927f5"}}, "sources": [{"path": "codex-rs/hepta-neuron/BUILD.bazel", "current_identity": {"bytes": 2197, "sha256": "965c4fba28ec8ae07a5130bb6d7725ff661b14c8ccc2b2d2715ada3c5235eb70", "git_blob": "d7331578c19b4d3ab8a5d646b5a4309987f256ed"}, "previous_identity": {"bytes": 1825, "sha256": "5e93f6ffeddada86af817a7a25756ef539c3728242cbeca0c161299c772699f3", "git_blob": "56c582c2e1c3ff6cff1349c073da1ab2fea0371b"}, "operations": [{"occurrences": 1, "current_text": "        \\"fixtures/phase_pair_numeric_v1.json\\",\\n        \\"fixtures/phase_pair_gate_value_v1.json\\",\\n        \\"fixtures/phase_pair_program_selector_v1.json\\",\\n", "previous_text": ""}, {"occurrences": 1, "current_text": "codex_rust_crate(\\n    name = \\"hepta-neuron\\",\\n    compile_data = [\\n        \\"fixtures/gaussian_pairwise_v1/model.bin\\",\\n        \\"fixtures/gaussian_pairwise_v1/native_seed.bin\\",\\n        \\"fixtures/gaussian_pairwise_v1/native_t1.bin\\",\\n        \\"fixtures/gaussian_pairwise_v1/native_t64.bin\\",\\n        \\"fixtures/phase_belief_numeric_v1.json\\",\\n        \\"//codex-rs/utils/hia-native:fixtures/phase_belief_oracle_v1.tsv\\",\\n        \\"fixtures/phase_forecast_now_v1.json\\",\\n", "previous_text": "codex_rust_crate(\\n    name = \\"hepta-neuron\\",\\n    compile_data = [\\n        \\"fixtures/phase_belief_numeric_v1.json\\",\\n        \\"//codex-rs/utils/hia-native:fixtures/phase_belief_oracle_v1.tsv\\",\\n        \\"fixtures/phase_forecast_now_v1.json\\",\\n"}]}, {"path": "codex-rs/hepta-neuron/Cargo.toml", "current_identity": {"bytes": 2138, "sha256": "f0c8844945042f1da9e258a14f7b229af478025d2ee046e232c1aa44cbee3ef8", "git_blob": "62d6ca4e6c45ba40849093031affea9e603788e2"}, "previous_identity": {"bytes": 1940, "sha256": "e47b6ea10168f4ff6159e71586f2a2d87c49c16ed4053f50e87844d8072f4756", "git_blob": "2679a3e34d1f2aae31196fdeafe9856c46ba5f53"}, "operations": [{"occurrences": 1, "current_text": "default = []\\n# Local qualification only; ordinary product dispatch uses inference.control.\\nmemory-cell-qualification = []\\n# Separate local full-state profile; never enabled by ordinary model dispatch.\\ngaussian-pairwise-native = [\\n    \\"dep:codex-utils-hia-native\\",\\n    \\"codex-utils-hia-native/gaussian-pairwise-frame\\",\\n]\\nhia-native = [\\n    \\"codex-hepta-types/hia-native\\",\\n    \\"dep:codex-utils-hia-native\\",\\n", "previous_text": "default = []\\n# Local qualification only; ordinary product dispatch uses inference.control.\\nmemory-cell-qualification = []\\nhia-native = [\\n    \\"codex-hepta-types/hia-native\\",\\n    \\"dep:codex-utils-hia-native\\",\\n"}]}, {"path": "codex-rs/hepta-neuron/src/lib.rs", "current_identity": {"bytes": 22403, "sha256": "76a52daf8ac9d600c9dc422479bb2d610ed811ac00a6f51e58c58a9993d5442d", "git_blob": "01d7637a528aa268484d70d1714c9035c9690a9c"}, "previous_identity": {"bytes": 21012, "sha256": "aa01b5eec928675293487c04c026c00d7b66cc8b412593c6ba320c73bd20d6cb", "git_blob": "14934b95aea638a831929f9d2b19b787ad6e4cb8"}, "operations": [{"occurrences": 1, "current_text": "mod phase_pair_gate_value;\\nmod phase_pair_program;\\n", "previous_text": ""}, {"occurrences": 1, "current_text": "pub use phase_pair_gate_value::PhasePairGateAdviceV1;\\npub use phase_pair_gate_value::PhasePairGateChoiceV1;\\npub use phase_pair_gate_value::PhasePairGateValueHeadV1;\\npub use phase_pair_program::PhasePairProgramCheckpointV1;\\npub use phase_pair_program::PhasePairProgramConfigV1;\\npub use phase_pair_program::exact_clone::CellPhasePairCloneGenesisV1;\\npub use phase_pair_program::exact_clone::CellPhasePairCloneReceiptV1;\\n", "previous_text": ""}, {"occurrences": 1, "current_text": "mod temporal_trace_v2;\\nmod weight_edit;\\nmod witness;\\n\\npub use gaussian_pairwise_frame::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;\\npub use gaussian_pairwise_frame::GAUSSIAN_PAIRWISE_MASS_COUNT_V1;\\npub use gaussian_pairwise_frame::GaussianPairwiseFrameErrorV1;\\npub use gaussian_pairwise_frame::GaussianPairwiseFrameV1;\\npub use gaussian_pairwise_frame::GaussianPairwiseObservationV1;\\npub use gaussian_pairwise_frame::GaussianPairwiseRequestV1;\\n#[cfg(feature = \\"gaussian-pairwise-native\\")]\\npub use gaussian_pairwise_native::GaussianPairwiseLocalAttemptV1;\\n#[cfg(feature = \\"gaussian-pairwise-native\\")]\\npub use gaussian_pairwise_native::GaussianPairwiseLocalCostV1;\\n#[cfg(feature = \\"gaussian-pairwise-native\\")]\\npub use gaussian_pairwise_native::GaussianPairwiseLocalPurposeV1;\\n#[cfg(feature = \\"gaussian-pairwise-native\\")]\\npub use gaussian_pairwise_native::GaussianPairwiseNativeErrorV1;\\n\\npub use cell::commit_cell_step;\\npub use cell::decide_cell;\\n", "previous_text": "mod temporal_trace_v2;\\nmod weight_edit;\\nmod witness;\\n\\npub use cell::commit_cell_step;\\npub use cell::decide_cell;\\n"}, {"occurrences": 1, "current_text": "mod continuous_time;\\nmod deletion;\\nmod f32_q24_input;\\nmod gaussian_pairwise_frame;\\n#[cfg(feature = \\"gaussian-pairwise-native\\")]\\nmod gaussian_pairwise_native;\\nmod hcsn_lattice_stopping;\\nmod hcsn_pen_phase;\\npub mod hcsn_qvi;\\n", "previous_text": "mod continuous_time;\\nmod deletion;\\nmod f32_q24_input;\\nmod hcsn_lattice_stopping;\\nmod hcsn_pen_phase;\\npub mod hcsn_qvi;\\n"}]}, {"path": "codex-rs/utils/hia-native/BUILD.bazel", "current_identity": {"bytes": 792, "sha256": "1aef7f70140987b9e9e16099820ef903b03adf3cad0edd071991d58d1f48c5a3", "git_blob": "9304d70b8bdc4d45190a8ac36583b17b9f2a977a"}, "previous_identity": {"bytes": 738, "sha256": "0f90c99a4ec92ea8b319d0298fed3c38c6e37775c8ab7690a70b998fe1d52424", "git_blob": "38c0a1a0fcd91165a38fea68a8425e25df2a4d61"}, "operations": [{"occurrences": 1, "current_text": "    build_script_env = {\\n        \\"CODEX_HIA_TOOLCHAIN_JSON\\": \\"$(execpath //hia:toolchain.json)\\",\\n    },\\n    compile_data = [\\n        \\"//hia:cargo_owned_object.rs\\",\\n        \\"fixtures/phase_belief_oracle_v1.tsv\\",\\n    ],\\n    crate_name = \\"codex_utils_hia_native\\",\\n)\\n\\n", "previous_text": "    build_script_env = {\\n        \\"CODEX_HIA_TOOLCHAIN_JSON\\": \\"$(execpath //hia:toolchain.json)\\",\\n    },\\n    compile_data = [\\"fixtures/phase_belief_oracle_v1.tsv\\"],\\n    crate_name = \\"codex_utils_hia_native\\",\\n)\\n\\n"}]}, {"path": "codex-rs/utils/hia-native/Cargo.toml", "current_identity": {"bytes": 6076, "sha256": "7b734193c21bb39357c5055ddfc3989f69540b20ffa54bc16c6d59a14f628ea4", "git_blob": "04f1f749d66a436e946e3b505649bf5c53f77c40"}, "previous_identity": {"bytes": 6035, "sha256": "b529511e6eecd32d544bb21bebb2281a9f3b9a5132ef054875a9ddd2bf431cf1", "git_blob": "3be44e41cb89c9b477d5478ffba055b79f58f66e"}, "operations": [{"occurrences": 1, "current_text": "neuron-calibration-profile = [\\"hia-native\\"]\\nneuron-tick-input = [\\"hia-native\\"]\\nbinary64-affine = [\\"hia-native\\"]\\ngaussian-pairwise-frame = [\\"hia-native\\"]\\nmemory-cell-q12 = [\\"hia-native\\"]\\nsupervisor-restart = [\\"hia-native\\"]\\nsupervisor-lifecycle = [\\"hia-native\\"]\\n", "previous_text": "neuron-calibration-profile = [\\"hia-native\\"]\\nneuron-tick-input = [\\"hia-native\\"]\\nbinary64-affine = [\\"hia-native\\"]\\nmemory-cell-q12 = [\\"hia-native\\"]\\nsupervisor-restart = [\\"hia-native\\"]\\nsupervisor-lifecycle = [\\"hia-native\\"]\\n"}]}, {"path": "codex-rs/utils/hia-native/build.rs", "current_identity": {"bytes": 19829, "sha256": "364a9d9b8cd5fffa54c05c430f1583147227d3503a12e5560a3f92285d96d2ff", "git_blob": "a041ef0d393a3e96349ee65e218a8b1599eaea73"}, "previous_identity": {"bytes": 19596, "sha256": "6363e61bd80a8aa4332066e1875c2f8b2df7c8e292a49b69a9e8115d98bf15b7", "git_blob": "15d5340c894dc609006e093303c11d56822fd721"}, "operations": [{"occurrences": 1, "current_text": "            hia_sha256(&archive)\\n        );\\n    }\\n    #[cfg(feature = \\"gaussian-pairwise-frame\\")]\\n    gaussian_owned::link_owned_native(\\"gaussian_pairwise_frame\\");\\n    if std::env::var_os(\\"CARGO_FEATURE_NATIVE_TURN_CAPTURE_STATE\\").is_some() {\\n        link_native(\\"native_turn_capture_state\\");\\n    }\\n", "previous_text": "            hia_sha256(&archive)\\n        );\\n    }\\n    if std::env::var_os(\\"CARGO_FEATURE_NATIVE_TURN_CAPTURE_STATE\\").is_some() {\\n        link_native(\\"native_turn_capture_state\\");\\n    }\\n"}, {"occurrences": 1, "current_text": "include!(\\"../../../hia/cargo_fd_build.rs\\");\\ninclude!(\\"../../../hia/cargo_sqlite_durable_session_v6.rs\\");\\ninclude!(\\"../../../hia/cargo_sqlite_owned_resource_v7.rs\\");\\n\\n#[cfg(feature = \\"gaussian-pairwise-frame\\")]\\nmod gaussian_owned {\\n    include!(\\"../../../hia/cargo_owned_build.rs\\");\\n}\\n\\nfn main() -> Result<(), Box<dyn std::error::Error>> {\\n    if std::env::var_os(\\"CARGO_FEATURE_NEURON_PHASE_BELIEF\\").is_some() {\\n", "previous_text": "include!(\\"../../../hia/cargo_fd_build.rs\\");\\ninclude!(\\"../../../hia/cargo_sqlite_durable_session_v6.rs\\");\\ninclude!(\\"../../../hia/cargo_sqlite_owned_resource_v7.rs\\");\\n\\nfn main() -> Result<(), Box<dyn std::error::Error>> {\\n    if std::env::var_os(\\"CARGO_FEATURE_NEURON_PHASE_BELIEF\\").is_some() {\\n"}]}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "current_identity": {"bytes": 32970, "sha256": "09497ce62709175b800b99c79a482c21662ea96965be375503209c1b95643ddf", "git_blob": "8124ace1a61a5a86b37e13da9e404b9fc036c312"}, "previous_identity": {"bytes": 32557, "sha256": "32710ba02df654c383ed869dc6f1a789cc622459a707de964f4b17e9adcc39f3", "git_blob": "7e2b45f1fa3541617e93c74f73b5da39da864c54"}, "operations": [{"occurrences": 1, "current_text": "pub use memory_projection_canonicalize::MemoryProjectionCanonicalizeAbiError;\\n#[cfg(feature = \\"memory-projection-canonicalize\\")]\\npub use memory_projection_canonicalize::memory_projection_canonicalize;\\n\\n#[cfg(all(\\n    test,\\n    feature = \\"gaussian-pairwise-frame\\",\\n    target_os = \\"linux\\",\\n    target_arch = \\"x86_64\\"\\n))]\\n#[path = \\"owned_allocator_object_tests.rs\\"]\\nmod owned_allocator_object_tests;\\n", "previous_text": "pub use memory_projection_canonicalize::MemoryProjectionCanonicalizeAbiError;\\n#[cfg(feature = \\"memory-projection-canonicalize\\")]\\npub use memory_projection_canonicalize::memory_projection_canonicalize;\\n"}, {"occurrences": 1, "current_text": "mod binary64_affine;\\n#[cfg(feature = \\"binary64-affine\\")]\\npub use binary64_affine::binary64_affine;\\n#[cfg(feature = \\"gaussian-pairwise-frame\\")]\\nmod gaussian_pairwise_frame;\\n#[cfg(feature = \\"gaussian-pairwise-frame\\")]\\npub use gaussian_pairwise_frame::gaussian_pairwise_frame;\\n\\n#[cfg(feature = \\"inference-admission\\")]\\nmod inference_admission;\\n", "previous_text": "mod binary64_affine;\\n#[cfg(feature = \\"binary64-affine\\")]\\npub use binary64_affine::binary64_affine;\\n\\n#[cfg(feature = \\"inference-admission\\")]\\nmod inference_admission;\\n"}, {"occurrences": 1, "current_text": "    feature = \\"neuron-multimodal-affine\\",\\n    feature = \\"binary64-affine\\",\\n    feature = \\"neuron-phase-belief\\",\\n    feature = \\"gaussian-pairwise-frame\\",\\n    feature = \\"memory-cell-q12\\",\\n    feature = \\"supervisor-restart\\",\\n    feature = \\"supervisor-lifecycle\\",\\n", "previous_text": "    feature = \\"neuron-multimodal-affine\\",\\n    feature = \\"binary64-affine\\",\\n    feature = \\"neuron-phase-belief\\",\\n    feature = \\"memory-cell-q12\\",\\n    feature = \\"supervisor-restart\\",\\n    feature = \\"supervisor-lifecycle\\",\\n"}]}, {"path": "hia/BUILD.bazel", "current_identity": {"bytes": 24680, "sha256": "0a53f92e778a167c120d4201e32a3bc02faba80a73eee103035c23db0b06e79a", "git_blob": "4f2ae815af0f45a4d1e461ff97973037cc27891c"}, "previous_identity": {"bytes": 24455, "sha256": "f1c2cf7fdb3e99e2aed48799c294438cd17445c8eb9a9e0709ecf47b77a4908e", "git_blob": "e6a82b6518008054c5ef6e4ba653d24aa09cdaca"}, "operations": [{"occurrences": 1, "current_text": "    \\"cargo_native_elf_shared.rs\\",\\n    \\"cargo_native_elf_shared_fd.rs\\",\\n    \\"cargo_build.rs\\",\\n    \\"cargo_owned_build.rs\\",\\n    \\"cargo_owned_object.rs\\",\\n    \\"cargo_native_producer.rs\\",\\n    \\"cargo_native_source_batches.rs\\",\\n    \\"cargo_native_source_transport.rs\\",\\n", "previous_text": "    \\"cargo_native_elf_shared.rs\\",\\n    \\"cargo_native_elf_shared_fd.rs\\",\\n    \\"cargo_build.rs\\",\\n    \\"cargo_native_producer.rs\\",\\n    \\"cargo_native_source_batches.rs\\",\\n    \\"cargo_native_source_transport.rs\\",\\n"}, {"occurrences": 1, "current_text": "        \\"cargo_native_producer.rs\\",\\n        \\"cargo_native_source_batches.rs\\",\\n        \\"cargo_native_source_transport.rs\\",\\n        \\"cargo_owned_build.rs\\",\\n        \\"cargo_owned_object.rs\\",\\n        \\"cargo_sqlite_durable_session_v6.rs\\",\\n        \\"cargo_sqlite_owned_resource_v7.rs\\",\\n    ],\\n", "previous_text": "        \\"cargo_native_producer.rs\\",\\n        \\"cargo_native_source_batches.rs\\",\\n        \\"cargo_native_source_transport.rs\\",\\n        \\"cargo_sqlite_durable_session_v6.rs\\",\\n        \\"cargo_sqlite_owned_resource_v7.rs\\",\\n    ],\\n"}, {"occurrences": 1, "current_text": "        \\"native_source_producer.py\\",\\n        \\"native_source_startup.py\\",\\n        \\"native_source_transport_admission.py\\",\\n        \\"owned_allocator_backend.py\\",\\n        \\"sqlite_durable_session_v6_ci.py\\",\\n        \\"sqlite_durable_session_v6_toolchain.Dockerfile\\",\\n        \\"toolchain.json\\",\\n", "previous_text": "        \\"native_source_producer.py\\",\\n        \\"native_source_startup.py\\",\\n        \\"native_source_transport_admission.py\\",\\n        \\"sqlite_durable_session_v6_ci.py\\",\\n        \\"sqlite_durable_session_v6_toolchain.Dockerfile\\",\\n        \\"toolchain.json\\",\\n"}, {"occurrences": 1, "current_text": "        \\"cargo_native_producer.rs\\",\\n        \\"cargo_native_source_batches.rs\\",\\n        \\"cargo_native_source_transport.rs\\",\\n        \\"cargo_owned_build.rs\\",\\n        \\"cargo_owned_object.rs\\",\\n        \\"cargo_sqlite_durable_session_v6.rs\\",\\n        \\"cargo_sqlite_owned_resource_v7.rs\\",\\n        \\"experimental/native_archive/archive_emit.hepta\\",\\n", "previous_text": "        \\"cargo_native_producer.rs\\",\\n        \\"cargo_native_source_batches.rs\\",\\n        \\"cargo_native_source_transport.rs\\",\\n        \\"cargo_sqlite_durable_session_v6.rs\\",\\n        \\"cargo_sqlite_owned_resource_v7.rs\\",\\n        \\"experimental/native_archive/archive_emit.hepta\\",\\n"}]}, {"path": "hia/build.py", "current_identity": {"bytes": 47510, "sha256": "ec6e355a7ae419e85950e8782e389fa522b68cf453eb23bedeaf6a3011a4af9a", "git_blob": "d21ceb616a1c69807e9ee187c73e7481fbf954bc"}, "previous_identity": {"bytes": 44993, "sha256": "0e98dceacb4202534bd09946b4740b7382fada2d2ca8901d6b41daf9aceca55b", "git_blob": "6085e6bad0beb600782d81b2a443fca8ac3a6765"}, "operations": [{"occurrences": 1, "current_text": "        report_hash = digest(report)\\n        try:\\n            for name, row in record[\\"modules\\"].items():\\n                if row.get(\\"allocator_profile\\"):\\n                    owned_backend.write_receipt(output, name, row, record, report_hash, LINK_FIELDS)\\n                else:\\n                    write_link_receipt(output, name, row, record, report_hash, emitter=receipt_engine)\\n            fd_build.write_receipt(output, record, report_hash, emitter=fd_receipt_engine)\\n            if fd_receipt_engine is not None:\\n                fd_receipt_engine.finish(lock.get(\\"platform_components\\", []), report_hash)\\n", "previous_text": "        report_hash = digest(report)\\n        try:\\n            for name, row in record[\\"modules\\"].items():\\n                write_link_receipt(output, name, row, record, report_hash, emitter=receipt_engine)\\n            fd_build.write_receipt(output, record, report_hash, emitter=fd_receipt_engine)\\n            if fd_receipt_engine is not None:\\n                fd_receipt_engine.finish(lock.get(\\"platform_components\\", []), report_hash)\\n"}, {"occurrences": 1, "current_text": "                    \\"archive_member\\": \\"hia.o\\", \\"archive_bytes\\": len(archive_bytes),\\n                    \\"archive_sha256\\": hashlib.sha256(archive_bytes).hexdigest(),\\n                    \\"text_sha256\\": hashlib.sha256(named_text).hexdigest(),\\n                    \\"defined_symbols\\": sorted(symbols[\\"defined\\"]), \\"undefined_symbols\\": sorted(symbols[\\"undefined\\"]),\\n                    \\"object_sha256\\": digest(named_obj),\\n                    \\"library_sha256\\": digest(named_library),\\n                    \\"naming_backend\\": record[\\"object_naming\\"],\\n", "previous_text": "                    \\"archive_member\\": \\"hia.o\\", \\"archive_bytes\\": len(archive_bytes),\\n                    \\"archive_sha256\\": hashlib.sha256(archive_bytes).hexdigest(),\\n                    \\"text_sha256\\": hashlib.sha256(named_text).hexdigest(),\\n                    \\"defined_symbols\\": sorted(symbols[\\"defined\\"]), \\"undefined_symbols\\": [],\\n                    \\"object_sha256\\": digest(named_obj),\\n                    \\"library_sha256\\": digest(named_library),\\n                    \\"naming_backend\\": record[\\"object_naming\\"],\\n"}, {"occurrences": 1, "current_text": "                        \\"ld\\", \\"-m\\", \\"elf_x86_64\\", \\"-shared\\", \\"-z\\", \\"defs\\", \\"-z\\",\\n                        \\"noexecstack\\", \\"-z\\", \\"relro\\", \\"-z\\", \\"now\\", \\"--build-id=none\\", \\"--hash-style=gnu\\",\\n                        *([\\"--undefined=\\" + public_symbol, str(archive)] if archive_engine is not None else [str(named_obj)]),\\n                        *([\\"-lc\\"] if owned else []), \\"-o\\", str(named_library),\\n                    ]\\n                    subprocess.run(named_link_command, check=True, capture_output=True, timeout=60)\\n                else:\\n", "previous_text": "                        \\"ld\\", \\"-m\\", \\"elf_x86_64\\", \\"-shared\\", \\"-z\\", \\"defs\\", \\"-z\\",\\n                        \\"noexecstack\\", \\"-z\\", \\"relro\\", \\"-z\\", \\"now\\", \\"--build-id=none\\", \\"--hash-style=gnu\\",\\n                        *([\\"--undefined=\\" + public_symbol, str(archive)] if archive_engine is not None else [str(named_obj)]),\\n                        \\"-o\\", str(named_library),\\n                    ]\\n                    subprocess.run(named_link_command, check=True, capture_output=True, timeout=60)\\n                else:\\n"}, {"occurrences": 1, "current_text": "                        name, named_obj, obj, public_symbol, profile)\\n                original_bytes, named_bytes = obj.read_bytes(), named_obj.read_bytes()\\n                symbols = inspect_object_symbols(named_bytes, \\"ELF64\\", 62)\\n                if symbols != {\\"defined\\": frozenset({public_symbol}),\\n                               \\"undefined\\": frozenset({\\"calloc\\", \\"free\\"}) if owned else frozenset()}:\\n                    raise ValueError(\\"namespaced object has unexpected exports or imports\\")\\n                original_text, named_text = text_section(original_bytes), text_section(named_bytes)\\n                if original_text != named_text:\\n                    raise ValueError(\\"ELF symbol renaming changed HIA machine code\\")\\n                if owned:\\n                    row[\\"named_owned_inventory\\"] = owned_backend.inspect_named_object(named_bytes, public_symbol)\\n                    owned_backend.require_same_relocations(row[\\"object_inventory\\"], row[\\"named_owned_inventory\\"])\\n                if profile == \\"u64-pair-to-u64-v1\\":\\n                    if struct.unpack_from(\\"<H\\", named_bytes, 60)[0] != 6:\\n                        raise ValueError(\\"scalar ELF normalization must retain six sections\\")\\n", "previous_text": "                        name, named_obj, obj, public_symbol, profile)\\n                original_bytes, named_bytes = obj.read_bytes(), named_obj.read_bytes()\\n                symbols = inspect_object_symbols(named_bytes, \\"ELF64\\", 62)\\n                if symbols != {\\"defined\\": frozenset({public_symbol}), \\"undefined\\": frozenset()}:\\n                    raise ValueError(\\"namespaced object has unexpected exports or imports\\")\\n                original_text, named_text = text_section(original_bytes), text_section(named_bytes)\\n                if original_text != named_text:\\n                    raise ValueError(\\"ELF symbol renaming changed HIA machine code\\")\\n                if profile == \\"u64-pair-to-u64-v1\\":\\n                    if struct.unpack_from(\\"<H\\", named_bytes, 60)[0] != 6:\\n                        raise ValueError(\\"scalar ELF normalization must retain six sections\\")\\n"}, {"occurrences": 1, "current_text": "                obj, receipt = component_compile(output, name, compiler, object_source,\\n                                             output_extension=\\".o\\")\\n                row[\\"compilation\\"] = receipt\\n                if owned:\\n                    row[\\"object_inventory\\"] = inspect_owned_object(obj.read_bytes())\\n                    row[\\"allocator_profile\\"] = owned_profile\\n                    row[\\"allocation_domain\\"] = {\\"maximum_live_payload_bytes\\": 62984,\\n                        \\"maximum_seed_allocations\\": 3, \\"maximum_step_allocations\\": 4,\\n                        \\"scope\\": \\"source bound; allocator bookkeeping and call time measured separately\\"}\\n                else:\\n                    row[\\"object_inventory\\"] = (inspect_scalar_object(obj.read_bytes())\\n                                               if profile == \\"u64-pair-to-u64-v1\\"\\n                                               else inspect_selfhost_object(obj.read_bytes()))\\n                if shared_engine is None:\\n                    command = [\\"ld\\", \\"-m\\", \\"elf_x86_64\\", \\"-shared\\", \\"-z\\", \\"defs\\", \\"-z\\", \\"noexecstack\\",\\n                               \\"-z\\", \\"relro\\", \\"-z\\", \\"now\\", \\"--build-id=none\\", \\"--hash-style=gnu\\",\\n                               str(obj), *([\\"-lc\\"] if owned else []), \\"-o\\", str(library)]\\n                    subprocess.run(command, check=True, capture_output=True, timeout=60)\\n                    row[\\"link_command\\"] = command\\n                    row[\\"linker_role\\"] = \\"links HIA-emitted object; no C/Rust code generation\\"\\n", "previous_text": "                obj, receipt = component_compile(output, name, compiler, object_source,\\n                                             output_extension=\\".o\\")\\n                row[\\"compilation\\"] = receipt\\n                row[\\"object_inventory\\"] = (inspect_scalar_object(obj.read_bytes())\\n                                           if profile == \\"u64-pair-to-u64-v1\\"\\n                                           else inspect_selfhost_object(obj.read_bytes()))\\n                if shared_engine is None:\\n                    command = [\\"ld\\", \\"-m\\", \\"elf_x86_64\\", \\"-shared\\", \\"-z\\", \\"defs\\", \\"-z\\", \\"noexecstack\\",\\n                               \\"-z\\", \\"relro\\", \\"-z\\", \\"now\\", \\"--build-id=none\\", \\"--hash-style=gnu\\", str(obj), \\"-o\\", str(library)]\\n                    subprocess.run(command, check=True, capture_output=True, timeout=60)\\n                    row[\\"link_command\\"] = command\\n                    row[\\"linker_role\\"] = \\"links HIA-emitted object; no C/Rust code generation\\"\\n"}, {"occurrences": 1, "current_text": "            source_inputs[source_path] = source\\n            checked = assemble_program(source)\\n            profile = entry_profile(lock, name, checked.as_dict())\\n            owned = owned_profile and name == owned_backend.MODULE\\n            library = output / f\\"{name}.so\\"\\n            row = {\\"source_sha256\\": hashlib.sha256(source).hexdigest(), \\"core_sha256\\": checked.sha256,\\n                   \\"entry_profile\\": profile}\\n", "previous_text": "            source_inputs[source_path] = source\\n            checked = assemble_program(source)\\n            profile = entry_profile(lock, name, checked.as_dict())\\n            library = output / f\\"{name}.so\\"\\n            row = {\\"source_sha256\\": hashlib.sha256(source).hexdigest(), \\"core_sha256\\": checked.sha256,\\n                   \\"entry_profile\\": profile}\\n"}, {"occurrences": 1, "current_text": "                raise RuntimeError(\\"native compiler differs from the locked bootstrap SHA256\\")\\n            record[\\"compiler_qualification_scope\\"] = \\"three generation rebuild; component differential tests separate\\"\\n        source_inputs = dict(platform_inputs)\\n        source_inputs.update(owned_inputs)\\n        source_inputs[receipt_helper_path] = receipt_helper_bytes\\n        source_inputs[fd_receipt_helper_path] = fd_receipt_helper_bytes\\n        source_inputs[producer_helper_path] = producer_helper_bytes\\n", "previous_text": "                raise RuntimeError(\\"native compiler differs from the locked bootstrap SHA256\\")\\n            record[\\"compiler_qualification_scope\\"] = \\"three generation rebuild; component differential tests separate\\"\\n        source_inputs = dict(platform_inputs)\\n        source_inputs[receipt_helper_path] = receipt_helper_bytes\\n        source_inputs[fd_receipt_helper_path] = fd_receipt_helper_bytes\\n        source_inputs[producer_helper_path] = producer_helper_bytes\\n"}, {"occurrences": 1, "current_text": "        \\"bootstrap_generations\\": [], \\"modules\\": {},\\n        \\"whole_codex_rewritten\\": False, \\"production_dispatch_migrated\\": False,\\n    }\\n    if owned_profile:\\n        record.update(gaussian_pairwise_allocator_profile=owned_profile,\\n                      owned_build_helper_sha256=hashlib.sha256(owned_inputs[ROOT / \\"owned_allocator_backend.py\\"]).hexdigest(),\\n                      owned_cargo_helper_sha256=hashlib.sha256(owned_inputs[ROOT / \\"cargo_owned_build.rs\\"]).hexdigest(),\\n                      owned_object_helper_sha256=hashlib.sha256(owned_inputs[ROOT / \\"cargo_owned_object.rs\\"]).hexdigest())\\n    record[\\"platform_components\\"] = {}\\n    record.update({key: hashlib.sha256(platform_inputs[ROOT / name]).hexdigest()\\n                   for key, name in fd_build.record_inputs(lock).items() if ROOT / name in platform_inputs})\\n", "previous_text": "        \\"bootstrap_generations\\": [], \\"modules\\": {},\\n        \\"whole_codex_rewritten\\": False, \\"production_dispatch_migrated\\": False,\\n    }\\n    record[\\"platform_components\\"] = {}\\n    record.update({key: hashlib.sha256(platform_inputs[ROOT / name]).hexdigest()\\n                   for key, name in fd_build.record_inputs(lock).items() if ROOT / name in platform_inputs})\\n"}, {"occurrences": 1, "current_text": "    from hepta.hia_program_native import build_program_machine\\n    from tools.qualify_hia_selfhost import build_seed, compile_stage, inspect_selfhost_object, invoke\\n    from hepta.object_symbols import inspect_object_symbols\\n    from tools.qualify_hia_selfhost_owned_elf import inspect_owned_object\\n\\n    record = {\\n        \\"schema\\": (shared_backend.SCHEMA if args.native_elf_shared else\\n", "previous_text": "    from hepta.hia_program_native import build_program_machine\\n    from tools.qualify_hia_selfhost import build_seed, compile_stage, inspect_selfhost_object, invoke\\n    from hepta.object_symbols import inspect_object_symbols\\n\\n    record = {\\n        \\"schema\\": (shared_backend.SCHEMA if args.native_elf_shared else\\n"}, {"occurrences": 1, "current_text": "            parser.error(str(error))\\n    try:\\n        memory_profiles = admitted_memory_profiles(lock, seed_only=args.seed_only)\\n        owned_profile = owned_backend.admitted_profile(lock, seed_only=args.seed_only)\\n    except ValueError as error:\\n        parser.error(str(error))\\n    if owned_profile and any((args.native_source_producer, args.native_archive,\\n                              args.native_elf_naming, args.native_elf_shared,\\n                              args.native_source_layout, args.native_link_receipt,\\n                              args.native_fd_link_receipt)):\\n        parser.error(\\"the allocator profile v1 requires native-selfhost and explicit GNU postprocessing\\")\\n    owned_inputs = ({ROOT / name: (ROOT / name).read_bytes()\\n                     for name in (\\"owned_allocator_backend.py\\", \\"cargo_owned_build.rs\\", \\"cargo_owned_object.rs\\")}\\n                    if owned_profile else {})\\n    driver_path = Path(__file__)\\n    driver_bytes = driver_path.read_bytes()\\n    helper_path = ROOT / \\"cargo_build.rs\\"\\n", "previous_text": "            parser.error(str(error))\\n    try:\\n        memory_profiles = admitted_memory_profiles(lock, seed_only=args.seed_only)\\n    except ValueError as error:\\n        parser.error(str(error))\\n    driver_path = Path(__file__)\\n    driver_bytes = driver_path.read_bytes()\\n    helper_path = ROOT / \\"cargo_build.rs\\"\\n"}, {"occurrences": 1, "current_text": "import native_source_layout_backend as layout_backend\\nimport native_link_receipt_backend as receipt_backend\\nimport native_fd_link_receipt_backend as fd_receipt_backend\\nimport owned_allocator_backend as owned_backend\\n\\n\\nROOT = Path(__file__).resolve().parent\\n", "previous_text": "import native_source_layout_backend as layout_backend\\nimport native_link_receipt_backend as receipt_backend\\nimport native_fd_link_receipt_backend as fd_receipt_backend\\n\\n\\nROOT = Path(__file__).resolve().parent\\n"}]}, {"path": "hia/platform_manifest.py", "current_identity": {"bytes": 2593, "sha256": "5448cad6f97c09582e6d33bcdd535668940456cb7859aed28108aab4d5eb9944", "git_blob": "39d02e9b349bb2009d951725f1e8d530800727a8"}, "previous_identity": {"bytes": 2158, "sha256": "4299dbd320e8a9660d3e11db94c1a9f89a73a271eb09439a92ea39901c962548", "git_blob": "0a194b7793a1d412c90c69d62516c4959a700124"}, "operations": [{"occurrences": 1, "current_text": "\\ndef native_links(text, platforms):\\n    import re\\n    pairs = re.findall(\\n        r\'((?<![\\\\w:#])(?:::)?(?:(?:r#)?[^\\\\W\\\\d]\\\\w*\\\\s*::\\\\s*)*link_owned_native\'\\n        r\'|\\\\blink_native(?:_fd)?)\'\\n        r\'\\\\s*\\\\(\\\\s*\\"([a-z0-9_]+)\\"\\\\s*\\\\)\', text)\\n    for function, name in pairs:\\n        if function.endswith(\\"link_owned_native\\") or name == \\"gaussian_pairwise_frame\\":\\n            require(function == \\"gaussian_owned::link_owned_native\\"\\n                    and name == \\"gaussian_pairwise_frame\\" and name not in platforms,\\n                    \\"only the explicit Gaussian owned link is admitted\\")\\n        else:\\n            require((function == \\"link_native_fd\\") == (name in platforms),\\n                    \\"platform and pure HIA link profiles must stay separate\\")\\n    return [name for _, name in pairs]\\n", "previous_text": "\\ndef native_links(text, platforms):\\n    import re\\n    pairs = re.findall(r\'\\\\b(link_native(?:_fd)?)\\\\s*\\\\(\\\\s*\\"([a-z0-9_]+)\\"\\\\s*\\\\)\', text)\\n    for function, name in pairs:\\n        require((function == \\"link_native_fd\\") == (name in platforms),\\n                \\"platform and pure HIA link profiles must stay separate\\")\\n    return [name for _, name in pairs]\\n"}]}, {"path": "hia/consumer_manifest.py", "current_identity": {"bytes": 17532, "sha256": "8337c6c805987d9f2b9192c7e833fe5d65a4a9720c636abf98f403d926f93310", "git_blob": "c166710fd3296f3238a6f8bd499b26166d84c2b4"}, "previous_identity": {"bytes": 12708, "sha256": "eea04aefa9c4fef21e2617fd5e810c3caec8e0d9989b1821491cc96162898b45", "git_blob": "db4ac91bcc8713740564cf47432277c709468448"}, "operations": [{"occurrences": 1, "current_text": "                                                      \\"modules\\": []})\\n            require(existing[\\"path\\"] == relative, \\"consumer has multiple source paths\\")\\n            existing[\\"modules\\"].append(row[\\"module\\"])\\n            if kind == GAUSSIAN_OWNED_ROUTE:\\n                require(\\"additional_native_features\\" not in existing,\\n                        \\"duplicate Gaussian opt-in declaration\\")\\n                existing[\\"additional_native_features\\"] = [\\"gaussian-pairwise-native\\"]\\n    for consumer in selected.values():\\n        consumer[\\"modules\\"] = sorted(set(consumer[\\"modules\\"]))\\n    require(selected, \\"manifest has no real production consumers\\")\\n", "previous_text": "                                                      \\"modules\\": []})\\n            require(existing[\\"path\\"] == relative, \\"consumer has multiple source paths\\")\\n            existing[\\"modules\\"].append(row[\\"module\\"])\\n    for consumer in selected.values():\\n        consumer[\\"modules\\"] = sorted(set(consumer[\\"modules\\"]))\\n    require(selected, \\"manifest has no real production consumers\\")\\n"}, {"occurrences": 1, "current_text": "        seen = set()\\n        for consumer in consumers:\\n            kind = consumer.get(\\"route_kind\\", OPTIONAL_BRIDGE_ROUTE)\\n            require(kind in (OPTIONAL_BRIDGE_ROUTE, DIRECT_UTILITY_ROUTE, GAUSSIAN_OWNED_ROUTE),\\n                    \\"unknown native consumer route kind\\")\\n            package, relative = consumer[\\"package\\"], consumer[\\"path\\"]\\n            package_source(repo, consumer)\\n", "previous_text": "        seen = set()\\n        for consumer in consumers:\\n            kind = consumer.get(\\"route_kind\\", OPTIONAL_BRIDGE_ROUTE)\\n            require(kind in (OPTIONAL_BRIDGE_ROUTE, DIRECT_UTILITY_ROUTE),\\n                    \\"unknown native consumer route kind\\")\\n            package, relative = consumer[\\"package\\"], consumer[\\"path\\"]\\n            package_source(repo, consumer)\\n"}, {"occurrences": 1, "current_text": "            \\"direct utility shared builder identity differs\\")\\n\\n\\n# BEGIN EXACT GAUSSIAN OWNED CONSUMER ROUTE\\nGAUSSIAN_OWNED_ROUTE = \\"gaussian-pairwise-owned-opt-in-v1\\"\\nGAUSSIAN_CONSUMER = {\\n    \\"package\\": \\"codex-hepta-neuron\\",\\n    \\"path\\": \\"codex-rs/hepta-neuron\\",\\n    \\"route_kind\\": GAUSSIAN_OWNED_ROUTE,\\n    \\"feature\\": \\"gaussian-pairwise-native\\",\\n    \\"link_feature\\": \\"gaussian-pairwise-frame\\",\\n}\\n\\n\\ndef gaussian_owned_route(repo, workspace, consumer, owner, row):\\n    require(consumer == GAUSSIAN_CONSUMER,\\n            \\"Gaussian consumer must use its exact independent opt-in route\\")\\n    require(owner[\\"package\\"] == \\"codex-utils-hia-native\\"\\n            and owner[\\"path\\"] == \\"codex-rs/utils/hia-native\\",\\n            \\"Gaussian owned route has an unexpected bridge\\")\\n    require(row[\\"module\\"] == \\"gaussian_pairwise_frame\\"\\n            and row[\\"entry_profile\\"] == \\"borrowed-buffers-u32-v1\\"\\n            and row[\\"role\\"] == \\"current_opt_in_production\\"\\n            and row[\\"production_link_sites\\"] == [\\"codex-rs/utils/hia-native/build.rs\\"]\\n            and row[\\"allocator_profile\\"] == \\"libc-calloc-free-v1\\",\\n            \\"Gaussian owned role and profile differ\\")\\n    import json\\n    lock = json.loads((repo / \\"hia/toolchain.json\\").read_bytes())\\n    require(lock[\\"modules\\"].count(row[\\"module\\"]) == 1\\n            and lock.get(\\"gaussian_pairwise_allocator_profile\\") == \\"libc-calloc-free-v1\\"\\n            and lock.get(\\"entry_profiles\\", {}).get(row[\\"module\\"]) == row[\\"entry_profile\\"],\\n            \\"Gaussian owned lock and role differ\\")\\n    _, cargo = package_source(repo, consumer)\\n    bridge_root, bridge = package_source(repo, owner)\\n    expected = {\\"dep:codex-utils-hia-native\\",\\n                \\"codex-utils-hia-native/gaussian-pairwise-frame\\"}\\n    require(feature_closure(cargo, consumer[\\"feature\\"]) == expected,\\n            \\"Gaussian opt-in must enable exactly its optional native dependency\\")\\n    native = feature_closure(cargo, \\"hia-native\\")\\n    defaults = feature_closure(cargo, \\"default\\")\\n    require(not expected.intersection(defaults)\\n            and \\"codex-utils-hia-native/gaussian-pairwise-frame\\" not in native,\\n            \\"Gaussian local profile must remain separate from default and ordinary native dispatch\\")\\n    dependency_edge(repo, workspace, consumer, owner, consumer[\\"link_feature\\"],\\n                    bridge=True, source_feature=consumer[\\"feature\\"])\\n    require(bridge[\\"features\\"][consumer[\\"link_feature\\"]] == [\\"hia-native\\"],\\n            \\"Gaussian bridge feature must enable exactly native linking\\")\\n    build = (bridge_root / \\"build.rs\\").read_text()\\n    declaration = (\'#[cfg(feature = \\"gaussian-pairwise-frame\\")]\\\\n\'\\n                   \'mod gaussian_owned {\\\\n\'\\n                   \'    include!(\\"../../../hia/cargo_owned_build.rs\\");\\\\n\'\\n                   \'}\\\\n\')\\n    call = (\'    #[cfg(feature = \\"gaussian-pairwise-frame\\")]\\\\n\'\\n            \'    gaussian_owned::link_owned_native(\\"gaussian_pairwise_frame\\");\\\\n\')\\n    require(build.count(declaration) == build.count(call) == 1,\\n            \\"Gaussian bridge lacks its exact cfg, owned helper include or call\\")\\n    helper = repo / \\"hia/cargo_owned_build.rs\\"\\n    require(helper.is_file() and not helper.is_symlink()\\n            and (bridge_root / \\"../../../hia/cargo_owned_build.rs\\").resolve(strict=True)\\n            == helper.resolve(strict=True),\\n            \\"Gaussian owned helper path differs\\")\\n\\n\\ndef selected_native_command(owner, native, command):\\n    \\"\\"\\"Apply only the separately admitted Gaussian opt-in to complete commands.\\"\\"\\"\\n    extras = owner.get(\\"additional_native_features\\")\\n    if extras is None:\\n        return command\\n    require(owner[\\"package\\"] == \\"codex-hepta-neuron\\"\\n            and owner[\\"path\\"] == \\"codex-rs/hepta-neuron\\"\\n            and owner[\\"modules\\"].count(\\"gaussian_pairwise_frame\\") == 1\\n            and type(extras) is list and extras == [\\"gaussian-pairwise-native\\"],\\n            \\"unexpected additional native consumer feature\\")\\n    if not native:\\n        return command\\n    require(type(command) is list and command.count(\\"--features\\") == 1,\\n            \\"Gaussian complete command must retain one original feature option\\")\\n    index = command.index(\\"--features\\") + 1\\n    require(index < len(command)\\n            and command[index] == \\"codex-hepta-neuron/hia-native\\",\\n            \\"Gaussian opt-in cannot replace or widen the original native feature set\\")\\n    result = command[:]\\n    result[index] += \\",codex-hepta-neuron/gaussian-pairwise-native\\"\\n    return result\\n# END EXACT GAUSSIAN OWNED CONSUMER ROUTE\\n\\n\\ndef native_route(repo, workspace, consumer, owner, row):\\n    kind = consumer.get(\\"route_kind\\", OPTIONAL_BRIDGE_ROUTE)\\n    if kind == GAUSSIAN_OWNED_ROUTE:\\n        return gaussian_owned_route(repo, workspace, consumer, owner, row)\\n    if kind == DIRECT_UTILITY_ROUTE:\\n        return direct_utility_route(repo, workspace, consumer, owner, row)\\n    require(kind == OPTIONAL_BRIDGE_ROUTE, \\"unknown native consumer route kind\\")\\n", "previous_text": "            \\"direct utility shared builder identity differs\\")\\n\\n\\ndef native_route(repo, workspace, consumer, owner, row):\\n    kind = consumer.get(\\"route_kind\\", OPTIONAL_BRIDGE_ROUTE)\\n    if kind == DIRECT_UTILITY_ROUTE:\\n        return direct_utility_route(repo, workspace, consumer, owner, row)\\n    require(kind == OPTIONAL_BRIDGE_ROUTE, \\"unknown native consumer route kind\\")\\n"}]}, {"path": "hia/validate.py", "current_identity": {"bytes": 162572, "sha256": "ecd3b454dcf871ab3dd75fc492475584bf96df40163dade7125bb8df51871050", "git_blob": "b4b4b211826e8ac7e86d63b4c5470d90265f7b48"}, "previous_identity": {"bytes": 162176, "sha256": "5e9727fc3f56d8b33a02c3613b37b2426c8bb28301edf10d5bc209d9618707dc", "git_blob": "6325b9738b5b5f2010ed6244207e3c18a21a53cd"}, "operations": [{"occurrences": 1, "current_text": "                        repo, retained, selection[\\"result\\"], saved, item[\\"stderr\\"])\\n            return actual\\n        command = owner_command(owner[\\"package\\"], native, owner_config)\\n        command = selected_native_command(owner, native, command)\\n        if runtime_state is not None and runtime_state.get(\\"ready\\") is True:\\n            command = core_workspace.execution_command(command, runtime_state)\\n        if complete and owner[\\"package\\"] == \\"codex-hepta-infer-worker-host\\":\\n", "previous_text": "                        repo, retained, selection[\\"result\\"], saved, item[\\"stderr\\"])\\n            return actual\\n        command = owner_command(owner[\\"package\\"], native, owner_config)\\n        if runtime_state is not None and runtime_state.get(\\"ready\\") is True:\\n            command = core_workspace.execution_command(command, runtime_state)\\n        if complete and owner[\\"package\\"] == \\"codex-hepta-infer-worker-host\\":\\n"}, {"occurrences": 1, "current_text": "        retained = None\\n        current_custody = complete or support_module is core_test_support\\n        if current_custody:\\n            inventory_command = None\\n            if owner.get(\\"additional_native_features\\") is not None:\\n                inventory_command = selected_native_command(owner, native,\\n                    qualification.full_inventory_command(owner[\\"package\\"], native, owner_config))\\n            retained = qualification.capture_stage(run, repo, owner[\\"package\\"], native, owner_config,\\n                env, deps, name, command=inventory_command)\\n            deps += (retained,)\\n            if selection is not None:\\n                checked_selection = run.stage(name + \\"-current-selection-custody\\", depends=deps,\\n", "previous_text": "        retained = None\\n        current_custody = complete or support_module is core_test_support\\n        if current_custody:\\n            retained = qualification.capture_stage(run, repo, owner[\\"package\\"], native, owner_config,\\n                env, deps, name)\\n            deps += (retained,)\\n            if selection is not None:\\n                checked_selection = run.stage(name + \\"-current-selection-custody\\", depends=deps,\\n"}, {"occurrences": 1, "current_text": "import core_runtime_workspace as core_workspace\\nimport artifact_fixture_policy\\nimport exec_server_version_support\\nfrom consumer_manifest import select_consumers, selected_native_command\\nfrom python_consumer_manifest import python_consumer\\nfrom crash_fixture_policy import admit_result, has_fixture, native_feature_arguments, prepare_selection\\nimport memory_fixture_policy\\n", "previous_text": "import core_runtime_workspace as core_workspace\\nimport artifact_fixture_policy\\nimport exec_server_version_support\\nfrom consumer_manifest import select_consumers\\nfrom python_consumer_manifest import python_consumer\\nfrom crash_fixture_policy import admit_result, has_fixture, native_feature_arguments, prepare_selection\\nimport memory_fixture_policy\\n"}]}, {"path": "hia/tests/test_network_host_abi.py", "current_identity": {"bytes": 35853, "sha256": "4effeb4282e58c3f224a1103704ab1c0983b3cbcb7444832c4627c0ded9be33e", "git_blob": "2a095f40cdce8cb67cff67915f90ab2eded7e0a3"}, "previous_identity": {"bytes": 30924, "sha256": "780acce5444816413a3cb1350d32f73661050d51a9c316d43a91b1fcd3e5b86f", "git_blob": "ec6dd387b14db878c0c464c9d81d83731cd39285"}, "operations": [{"occurrences": 1, "current_text": "            }\\n            # Exact field order from the unchanged builder and Cargo helper.\\n            fields.update(archive_link_fields(build, module))\\n            if owned:\\n                expected_link, receipt = gaussian_owned_link(\\n                    owned_api, directory, name, module, build, fields, bind)\\n            else:\\n                if module.get(\'allocator_profile\') is not None:\\n                    raise RuntimeError(\'allocator profile on an ordinary module\')\\n                version = build[\'schema\'].rsplit(\'.\', 1)[1]\\n                expected_link = (f\'codex.hia.static-link.{version}\\\\n\'\\n                                 + \'\'.join(f\'{key}={value}\\\\n\' for key, value in fields.items()))\\n                receipt = directory / f\'{name}.link\'\\n            bind(receipt)\\n            if receipt.read_bytes() != expected_link.encode(\'ascii\'):\\n                raise RuntimeError(f\'{profile} actual static-link receipt mismatch: {name}\')\\n", "previous_text": "            }\\n            # Exact field order from the unchanged builder and Cargo helper.\\n            fields.update(archive_link_fields(build, module))\\n            version = build[\'schema\'].rsplit(\'.\', 1)[1]\\n            expected_link = (f\'codex.hia.static-link.{version}\\\\n\'\\n                             + \'\'.join(f\'{key}={value}\\\\n\' for key, value in fields.items()))\\n            receipt = directory / f\'{name}.link\'\\n            bind(receipt)\\n            if receipt.read_bytes() != expected_link.encode(\'ascii\'):\\n                raise RuntimeError(f\'{profile} actual static-link receipt mismatch: {name}\')\\n"}, {"occurrences": 1, "current_text": "                        or module[\'compilation\'][\'image_sha256\'] != compiler_sha\\n                        or module[\'compilation\'][\'source_unchanged\'] is not True))\\n                    or link[\'symbol\'] != symbol or link[\'defined_symbols\'] != [symbol]\\n                    or (link[\'undefined_symbols\'] != [\'calloc\', \'free\']\\n                        if owned else link[\'undefined_symbols\'])\\n                    or link[\'archive_member\'] != \'hia.o\'\\n                    or link[\'archive\'] != f\'lib{symbol}.a\'\\n                    or link[\'library\'] != f\'lib{symbol}.so\'\\n                    or link[\'object\'] != f\'{name}.namespaced.o\'):\\n", "previous_text": "                        or module[\'compilation\'][\'image_sha256\'] != compiler_sha\\n                        or module[\'compilation\'][\'source_unchanged\'] is not True))\\n                    or link[\'symbol\'] != symbol or link[\'defined_symbols\'] != [symbol]\\n                    or link[\'undefined_symbols\'] or link[\'archive_member\'] != \'hia.o\'\\n                    or link[\'archive\'] != f\'lib{symbol}.a\'\\n                    or link[\'library\'] != f\'lib{symbol}.so\'\\n                    or link[\'object\'] != f\'{name}.namespaced.o\'):\\n"}, {"occurrences": 1, "current_text": "        for name in modules:\\n            module = build[\'modules\'][name]\\n            link = module[\'codex_link_abi\']\\n            owned = owned_api is not None and name == owned_api.MODULE\\n            symbol = \'codex_hia_\' + name\\n            profile_name = \'u64-pair-to-u64-v1\' if name in (\'prefix_admission\', \'token_budget\') else \'borrowed-buffers-u32-v1\'\\n            if (module[\'entry_profile\'] != profile_name\\n", "previous_text": "        for name in modules:\\n            module = build[\'modules\'][name]\\n            link = module[\'codex_link_abi\']\\n            symbol = \'codex_hia_\' + name\\n            profile_name = \'u64-pair-to-u64-v1\' if name in (\'prefix_admission\', \'token_budget\') else \'borrowed-buffers-u32-v1\'\\n            if (module[\'entry_profile\'] != profile_name\\n"}, {"occurrences": 1, "current_text": "        bind(lock_path, build[\'toolchain_lock_sha256\'])\\n        bind(source.parent / \'build.py\', build[\'build_driver_sha256\'])\\n        bind(source.parent / \'cargo_build.rs\', build[\'cargo_helper_sha256\'])\\n        owned_api = (gaussian_owned_inputs(source, lock, build, bind)\\n                     if profile == \'current-locked\' else None)\\n        if source_producer:\\n            for path, expected in admit_source_producer(directory, build, source.parent).items():\\n                bind(path, expected)\\n", "previous_text": "        bind(lock_path, build[\'toolchain_lock_sha256\'])\\n        bind(source.parent / \'build.py\', build[\'build_driver_sha256\'])\\n        bind(source.parent / \'cargo_build.rs\', build[\'cargo_helper_sha256\'])\\n        if source_producer:\\n            for path, expected in admit_source_producer(directory, build, source.parent).items():\\n                bind(path, expected)\\n"}, {"occurrences": 1, "current_text": "        entry_profiles = {\'token_budget\': \'u64-pair-to-u64-v1\', \'prefix_admission\': \'u64-pair-to-u64-v1\'}\\n        if profile == \'current-locked\' and \'neuron_phase_belief\' in modules:\\n            entry_profiles[\'neuron_phase_belief\'] = \'borrowed-buffers-u32-v1\'\\n        if profile == \'current-locked\' and \'gaussian_pairwise_frame\' in modules:\\n            entry_profiles[\'gaussian_pairwise_frame\'] = \'borrowed-buffers-u32-v1\'\\n        if (build.get(\'status\') != \'built\'\\n                or (not source_producer and build.get(\'build_mode\') != \'native-selfhost\')\\n                or build.get(\'compiler_fixed_point\') is not True\\n", "previous_text": "        entry_profiles = {\'token_budget\': \'u64-pair-to-u64-v1\', \'prefix_admission\': \'u64-pair-to-u64-v1\'}\\n        if profile == \'current-locked\' and \'neuron_phase_belief\' in modules:\\n            entry_profiles[\'neuron_phase_belief\'] = \'borrowed-buffers-u32-v1\'\\n        if (build.get(\'status\') != \'built\'\\n                or (not source_producer and build.get(\'build_mode\') != \'native-selfhost\')\\n                or build.get(\'compiler_fixed_point\') is not True\\n"}, {"occurrences": 1, "current_text": "    return len(modules)\\n\\n\\n# BEGIN EXACT GAUSSIAN OWNED ARTIFACT ADMISSION\\ndef gaussian_owned_inputs(source, lock, build, bind):\\n    \\"\\"\\"Bind the one owned profile without changing the pure-module admission.\\"\\"\\"\\n    import importlib.util\\n    module = \\"gaussian_pairwise_frame\\"\\n    field = \\"gaussian_pairwise_allocator_profile\\"\\n    if module not in lock[\\"modules\\"]:\\n        if field in lock or field in build:\\n            raise RuntimeError(\\"orphan Gaussian allocator profile\\")\\n        return None\\n    if (lock.get(field) != \\"libc-calloc-free-v1\\"\\n            or build.get(field) != \\"libc-calloc-free-v1\\"\\n            or build.get(\\"schema\\") != \\"codex.hia.native-build.v1\\"\\n            or build.get(\\"build_mode\\") != \\"native-selfhost\\"):\\n        raise RuntimeError(\\"Gaussian allocator requires the exact complete native-selfhost profile\\")\\n    for path, key in (\\n            (\\"owned_allocator_backend.py\\", \\"owned_build_helper_sha256\\"),\\n            (\\"cargo_owned_build.rs\\", \\"owned_cargo_helper_sha256\\"),\\n            (\\"cargo_owned_object.rs\\", \\"owned_object_helper_sha256\\")):\\n        bind(source.parent / path, build[key])\\n    path = source.parent / \\"owned_allocator_backend.py\\"\\n    spec = importlib.util.spec_from_file_location(\\"current_gaussian_owned_admission\\", path)\\n    if spec is None or spec.loader is None:\\n        raise RuntimeError(\\"cannot load the bound Gaussian object admission\\")\\n    api = importlib.util.module_from_spec(spec)\\n    spec.loader.exec_module(api)\\n    if (api.MODULE != module or api.PROFILE != \\"libc-calloc-free-v1\\"\\n            or api.admitted_profile(lock, seed_only=False) != api.PROFILE\\n            or api.PROFILE_FIELDS != (\\n                \\"allocator_profile\\", \\"owned_build_helper_sha256\\",\\n                \\"owned_cargo_helper_sha256\\", \\"owned_object_helper_sha256\\")):\\n        raise RuntimeError(\\"bound Gaussian allocator helper contract differs\\")\\n    return api\\n\\n\\ndef gaussian_owned_link(api, directory, name, module, build, fields, bind):\\n    \\"\\"\\"Verify the complete named object and the distinct canonical owned receipt.\\"\\"\\"\\n    if name != api.MODULE or module.get(\\"allocator_profile\\") != api.PROFILE:\\n        raise RuntimeError(\\"allocator artifacts require their sole explicit module\\")\\n    original_fields = (\\n        \\"module\\", \\"target\\", \\"mode\\", \\"revision\\", \\"symbol\\", \\"object\\", \\"archive\\",\\n        \\"archive_member\\", \\"source_sha256\\", \\"toolchain_lock_sha256\\",\\n        \\"build_driver_sha256\\", \\"cargo_helper_sha256\\", \\"object_sha256\\",\\n        \\"text_sha256\\", \\"archive_sha256\\", \\"compiler_sha256\\", \\"build_report_sha256\\",\\n    )\\n    if tuple(fields) != original_fields:\\n        raise RuntimeError(\\"Gaussian owned receipt lost original field order\\")\\n    domain = {\\n        \\"maximum_live_payload_bytes\\": 62984,\\n        \\"maximum_seed_allocations\\": 3,\\n        \\"maximum_step_allocations\\": 4,\\n        \\"scope\\": \\"source bound; allocator bookkeeping and call time measured separately\\",\\n    }\\n    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False)\\n    if canonical(module.get(\\"allocation_domain\\")) != canonical(domain):\\n        raise RuntimeError(\\"Gaussian allocation domain differs\\")\\n    link = module[\\"codex_link_abi\\"]\\n    named_path = directory / link[\\"object\\"]\\n    bind(named_path, link[\\"object_sha256\\"])\\n    actual = api.inspect_named_object(named_path.read_bytes(), fields[\\"symbol\\"])\\n    if (canonical(actual) != canonical(module.get(\\"named_owned_inventory\\"))\\n            or actual[\\"text_sha256\\"] != link[\\"text_sha256\\"]):\\n        raise RuntimeError(\\"Gaussian named object inventory differs\\")\\n    api.require_same_relocations(module[\\"object_inventory\\"], actual)\\n    values = dict(fields)\\n    values.update(allocator_profile=api.PROFILE,\\n                  owned_build_helper_sha256=build[\\"owned_build_helper_sha256\\"],\\n                  owned_cargo_helper_sha256=build[\\"owned_cargo_helper_sha256\\"],\\n                  owned_object_helper_sha256=build[\\"owned_object_helper_sha256\\"])\\n    expected = (\\"codex.hia.owned-static-link.v1\\\\n\\"\\n                + \\"\\".join(f\\"{key}={value}\\\\n\\" for key, value in values.items()))\\n    return expected, directory / f\\"{name}.owned.link\\"\\n# END EXACT GAUSSIAN OWNED ARTIFACT ADMISSION\\n\\n\\ndef native_inputs(library, source, profile, report):\\n    \\"\\"\\"Bind existing artifacts only; never load or execute native code here.\\"\\"\\"\\n    compiler_sha = COMPILER_SHA\\n", "previous_text": "    return len(modules)\\n\\n\\ndef native_inputs(library, source, profile, report):\\n    \\"\\"\\"Bind existing artifacts only; never load or execute native code here.\\"\\"\\"\\n    compiler_sha = COMPILER_SHA\\n"}]}], "adjacent_source_inverses": [{"path": "codex-rs/hepta-neuron/src/phase_belief_cell.rs", "current_identity": {"bytes": 16057, "sha256": "2d3aca264d7ec16e4422f0601e4f57a1d4a2b2ce09cb2e71d672e19bdc81cc93", "git_blob": "fd9fa7667f56a1ad99adf8a1506c97b0f563a49a"}, "previous_identity": {"bytes": 16031, "sha256": "3cee37e3b1b292e9f6fe74d6729aab0ddd4c87027f8ca9d6fcafaecdf8bb20f9", "git_blob": "3a7ac8d9c1a4e0000cef19d6ab06606822027c11"}, "operations": [{"occurrences": 1, "current_text": "pub(crate) fn propagate(\\n    prior: [f64; 4],\\n    rate: f64,\\n    micros: u64,\\n) -> Result<[f64; 4], CellExecutionError> {\\n", "previous_text": "fn propagate(prior: [f64; 4], rate: f64, micros: u64) -> Result<[f64; 4], CellExecutionError> {\\n"}]}]}')
GAUSSIAN_SOURCE_LAYER_SHA256 = '1ac2d339f844c2ce42a73933430292c1e63a4cd3aca09436a8b7b48e2a98806b'
GAUSSIAN_ROLE = GAUSSIAN_SOURCE_LAYER["role"]


def validated_gaussian_source_layer(value):
    if sys.flags.optimize:
        raise RuntimeError("Gaussian source composition requires active assertions")
    assert type(value) is dict
    for key in (
        "historical_qualification_transferred",
        "native_qualification_transferred",
        "performance_qualification_transferred",
    ):
        assert value[key] is False
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    assert hashlib.sha256(raw).hexdigest() == GAUSSIAN_SOURCE_LAYER_SHA256
    return value


def project_gaussian_source(path, content):
    """Remove only the reviewed current Gaussian source increment."""
    assert type(path) is str and type(content) is bytes
    layer = validated_gaussian_source_layer(GAUSSIAN_SOURCE_LAYER)
    rows = [row for row in layer["sources"] + layer["adjacent_source_inverses"]
            if row["path"] == path]
    if not rows:
        return content
    assert len(rows) == 1
    row = rows[0]
    exact(row["current_identity"], content)
    text = content.decode("utf-8")
    for operation in row["operations"]:
        assert set(operation) == {"occurrences", "current_text", "previous_text"}
        assert type(operation["occurrences"]) is int and operation["occurrences"] == 1
        assert type(operation["current_text"]) is str and operation["current_text"]
        assert type(operation["previous_text"]) is str
        assert text.count(operation["current_text"]) == 1
        text = text.replace(operation["current_text"], operation["previous_text"], 1)
    content = text.encode("utf-8")
    exact(row["previous_identity"], content)
    return content


def project_gaussian_registration(root, lock, roles):
    """Prove the complete 192 to 191 view before the original Phase/Memory views."""
    assert type(lock) is dict and type(roles) is dict
    layer = validated_gaussian_source_layer(GAUSSIAN_SOURCE_LAYER)
    lock, roles = copy.deepcopy(lock), copy.deepcopy(roles)
    modules, rows = lock["modules"], roles["modules"]
    assert type(modules) is list and type(rows) is list
    assert all(type(name) is str for name in modules)
    assert all(type(row) is dict and type(row.get("module")) is str for row in rows)
    names = [row["module"] for row in rows]
    assert len(modules) == len(rows) == len(set(modules)) == len(set(names))
    assert set(names) == set(modules)
    profiles = lock["entry_profiles"]
    assert type(profiles) is dict
    if GAUSSIAN_MODULE not in modules:
        assert GAUSSIAN_MODULE not in profiles
        assert "gaussian_pairwise_allocator_profile" not in lock
        return lock, roles
    assert len(modules) == 192
    assert modules[-3:] == ["memory_projection_canonicalize", PHASE_MODULE, GAUSSIAN_MODULE]
    assert names[-3:] == modules[-3:]
    assert profiles.get(GAUSSIAN_MODULE) == GAUSSIAN_PROFILE
    assert lock.get("gaussian_pairwise_allocator_profile") == GAUSSIAN_ALLOCATOR
    assert GAUSSIAN_MODULE not in lock["memory_profiles"]
    actual = rows[-1]
    for key in (
        "production_protocol_superseded", "historical_qualification_transferred",
        "performance_qualified", "production_owner_linked",
        "whole_product_qualified", "allocator_failure_recovery_qualified",
    ):
        assert actual[key] is False
    for key in ("static_native_qualification_required", "owner_qualification_required"):
        assert actual[key] is True
    assert json.dumps(actual, sort_keys=True, ensure_ascii=False, allow_nan=False) == json.dumps(
        GAUSSIAN_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False)
    for row in layer["current_source_inputs"]:
        exact(row, (Path(root) / row["path"]).read_bytes())
    assert modules.pop() == GAUSSIAN_MODULE
    assert rows.pop()["module"] == GAUSSIAN_MODULE
    assert profiles.pop(GAUSSIAN_MODULE) == GAUSSIAN_PROFILE
    assert lock.pop("gaussian_pairwise_allocator_profile") == GAUSSIAN_ALLOCATOR
    exact(layer["previous_registration_inputs"]["hia/toolchain.json"], encoded(lock))
    exact(layer["previous_registration_inputs"]["hia/joint_module_roles.json"], encoded(roles))
    return lock, roles
# END EXACT GAUSSIAN192 REGISTRATION


# BEGIN EXACT MAINFF52 BUILD SOURCE COMPOSITION
MAINFF52_BUILD_LAYER = json.loads('{\n  "schema": "hia.private.reviewed-mainff52-build-inverse.v1",\n  "previous_source": "825dfc915cebc46cb3ea0f133d5946f8278481ff",\n  "incoming_source": "ff52f085d221f648186fbedeae70999da33e1626",\n  "source_merge": "96d8c60c524ff2632cacb853539bcf8e94eedaa6",\n  "historical_qualification_transferred": false,\n  "native_qualification_transferred": false,\n  "performance_qualification_transferred": false,\n  "sources": [\n    {\n      "path": "codex-rs/utils/hia-native/build.rs",\n      "current_identity": {\n        "bytes": 19596,\n        "sha256": "6363e61bd80a8aa4332066e1875c2f8b2df7c8e292a49b69a9e8115d98bf15b7",\n        "git_blob": "15d5340c894dc609006e093303c11d56822fd721"\n      },\n      "previous_identity": {\n        "bytes": 19241,\n        "sha256": "6ce57033123da9c12311619ddd5d67cb01f7d1d5dff77e516c2f35e1af05d1d2",\n        "git_blob": "db4148160bc0e7104aff4b8c01c20e917c1110a5"\n      },\n      "operations": [\n        {\n          "occurrences": 1,\n          "current_text": "\\n    Ok(())\\n}\\n",\n          "previous_text": "\\n}\\n"\n        },\n        {\n          "occurrences": 1,\n          "current_text": "        let out =\\n            std::path::PathBuf::from(std::env::var_os(\\"OUT_DIR\\").ok_or_else(|| {\\n                std::io::Error::other(\\"Cargo output directory OUT_DIR is not set\\")\\n            })?);\\n        let archive_path = out.join(\\"libcodex_hia_neuron_phase_belief.a\\");\\n        let archive = std::fs::read(&archive_path).map_err(|error| {\\n            std::io::Error::new(\\n                error.kind(),\\n                format!(\\n                    \\"read admitted Phase archive {}: {error}\\",\\n                    archive_path.display()\\n                ),\\n            )\\n        })?;\\n",\n          "previous_text": "        let out =\\n            std::path::PathBuf::from(std::env::var_os(\\"OUT_DIR\\").expect(\\"Cargo output directory\\"));\\n        let archive = std::fs::read(out.join(\\"libcodex_hia_neuron_phase_belief.a\\"))\\n            .expect(\\"read admitted Phase archive from Cargo output directory\\");\\n"\n        },\n        {\n          "occurrences": 1,\n          "current_text": "fn main() -> Result<(), Box<dyn std::error::Error>> {\\n",\n          "previous_text": "fn main() {\\n"\n        }\n      ]\n    }\n  ]\n}\n')
MAINFF52_BUILD_LAYER_SHA256 = '2de7d2deac8ac095ee47913358ebe3fb24f4976bd5966cad2575c1a484668cd6'


def validated_mainff52_build_layer(value):
    if sys.flags.optimize:
        raise RuntimeError("main build composition requires active assertions")
    assert type(value) is dict
    assert hashlib.sha256(encoded(value)).hexdigest() == MAINFF52_BUILD_LAYER_SHA256
    for field in ("historical_qualification_transferred",
                  "native_qualification_transferred",
                  "performance_qualification_transferred"):
        assert value[field] is False
    assert type(value["sources"]) is list and len(value["sources"]) == 1
    assert value["sources"][0]["path"] == "codex-rs/utils/hia-native/build.rs"
    return value


def project_mainff52_build(path, content):
    assert type(path) is str and type(content) is bytes
    layer = validated_mainff52_build_layer(MAINFF52_BUILD_LAYER)
    row, = layer["sources"]
    if path != row["path"]:
        return content
    exact(row["current_identity"], content)
    text = content.decode("utf-8")
    for operation in row["operations"]:
        assert set(operation) == {"occurrences", "current_text", "previous_text"}
        assert type(operation["occurrences"]) is int and operation["occurrences"] == 1
        assert type(operation["current_text"]) is str and operation["current_text"]
        assert type(operation["previous_text"]) is str and operation["previous_text"]
        assert text.count(operation["current_text"]) == 1, path
        text = text.replace(operation["current_text"], operation["previous_text"], 1)
    restored = text.encode("utf-8")
    exact(row["previous_identity"], restored)
    return restored
# END EXACT MAINFF52 BUILD SOURCE COMPOSITION


# BEGIN EXACT MAIN3D7 SOURCE COMPOSITION
MAIN3D7_SOURCE_LAYER = json.loads('{\n  "schema": "hia.private.reviewed-main3d7-source-inverse.v1",\n  "previous_source": "400e3f64bdad23a41aa46977b2e5ee27d9747602",\n  "incoming_source": "3d7ef8c15f402afd165e5e231f5fb716ffed4c89",\n  "source_merge": "c4c85e64d07ddba82894b610a69499b8822c9128",\n  "historical_qualification_transferred": false,\n  "native_qualification_transferred": false,\n  "performance_qualification_transferred": false,\n  "sources": [\n    {\n      "path": "codex-rs/hepta-neuron/Cargo.toml",\n      "current_identity": {\n        "bytes": 1940,\n        "sha256": "e47b6ea10168f4ff6159e71586f2a2d87c49c16ed4053f50e87844d8072f4756",\n        "git_blob": "2679a3e34d1f2aae31196fdeafe9856c46ba5f53"\n      },\n      "previous_identity": {\n        "bytes": 1720,\n        "sha256": "d18f18403ca52a80968e99430b1beb2b42436ff090624ad3c81ff66596ac17ae",\n        "git_blob": "58b6235acf85df55e8598c3c56d1794146823c86"\n      },\n      "operations": [\n        {\n          "occurrences": 1,\n          "current_text": "\\n[[example]]\\nname = \\"cell_head_artifact_readback_v1\\"\\ntest = true\\n",\n          "previous_text": ""\n        },\n        {\n          "occurrences": 1,\n          "current_text": "hmac = { workspace = true }\\n",\n          "previous_text": ""\n        },\n        {\n          "occurrences": 1,\n          "current_text": "sha2 = { workspace = true }\\n\\n[target.\'cfg(unix)\'.dev-dependencies]\\nlibc = { workspace = true }\\n",\n          "previous_text": ""\n        },\n        {\n          "occurrences": 1,\n          "current_text": "tempfile = { workspace = true }\\n",\n          "previous_text": ""\n        }\n      ]\n    },\n    {\n      "path": "codex-rs/hepta-memory/src/cognitive_store.rs",\n      "current_identity": {\n        "bytes": 76235,\n        "sha256": "3a40522cb1e276dbd9357bc4c6e4a961e68a1a333d5104eeaf520e9b2ba8c5e2",\n        "git_blob": "0dbd1929c899de4284f048439aa4cd117ba652e3"\n      },\n      "previous_identity": {\n        "bytes": 76235,\n        "sha256": "a43d22d596e5b8f6d08e0ba59c5ae137d81bbeb38ed550556ed688693f290553",\n        "git_blob": "f576ec173e21c81dc1c659a5b6a21a4c51dd1db2"\n      },\n      "operations": [\n        {\n          "occurrences": 1,\n          "current_text": "1b54e19892c2b2a85322e83dd9c1f58381cf70b0a0d218a28cafef4eaa7b0d14",\n          "previous_text": "8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8"\n        }\n      ]\n    },\n    {\n      "path": "codex-rs/hepta-memory/src/lib.rs",\n      "current_identity": {\n        "bytes": 26557,\n        "sha256": "a223d2d45934a6993f9b095f0ebac44f1d79205f8bb1877b293d0ef20c7bbb82",\n        "git_blob": "c03235aea1264bd1b1cbb87e0415c738bb1b37cc"\n      },\n      "previous_identity": {\n        "bytes": 26412,\n        "sha256": "00b3ee79bbc96c76c19fb0e7f127cfa4ae48a3bdec353c63b5be4276d39a5bb4",\n        "git_blob": "1cde060e74b6b61e580fdf7af28ccfa9bcbc31c7"\n      },\n      "operations": [\n        {\n          "occurrences": 1,\n          "current_text": "mod compact_capacity;\\n",\n          "previous_text": ""\n        },\n        {\n          "occurrences": 1,\n          "current_text": "pub use shared_experience::MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1;\\n",\n          "previous_text": ""\n        },\n        {\n          "occurrences": 1,\n          "current_text": "pub use shared_experience::SharedExperienceReadbackV1;\\n",\n          "previous_text": ""\n        }\n      ]\n    },\n    {\n      "path": "codex-rs/hepta-memory/src/cognitive_store_tests.rs",\n      "current_identity": {\n        "bytes": 44081,\n        "sha256": "510b8c89557dba90d8edf525543a36c8d3bb30174f92fa27482ab2b002768ed8",\n        "git_blob": "eeb2c0376100c5feb82402e9131dfd7f84e7da24"\n      },\n      "previous_identity": {\n        "bytes": 44078,\n        "sha256": "0ea9edce63c4073cb370353cf19afc64f3a192b7baf46173f80f6a4b6bae5e21",\n        "git_blob": "5b6993b778883d1bc2f5e3e7bfcaa6e4c26360e3"\n      },\n      "operations": [\n        {\n          "occurrences": 1,\n          "current_text": "\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17\\"",\n          "previous_text": "\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16\\""\n        }\n      ]\n    }\n  ]\n}\n')
MAIN3D7_SOURCE_LAYER_SHA256 = '66bb4a101e01c6e7ec26b60a9a6c634e5851020617f635ac477c569975bad5e0'


def validated_main3d7_source_layer(value):
    if sys.flags.optimize:
        raise RuntimeError("main source composition requires active assertions")
    assert type(value) is dict
    assert hashlib.sha256(encoded(value)).hexdigest() == MAIN3D7_SOURCE_LAYER_SHA256
    for field in ("historical_qualification_transferred",
                  "native_qualification_transferred",
                  "performance_qualification_transferred"):
        assert value[field] is False
    assert type(value["sources"]) is list and len(value["sources"]) == 4
    assert len({row["path"] for row in value["sources"]}) == 4
    return value


def project_main3d7_source(path, content):
    assert type(path) is str and type(content) is bytes
    layer = validated_main3d7_source_layer(MAIN3D7_SOURCE_LAYER)
    content = project_mainff52_build(path, content)
    rows = [row for row in layer["sources"] if row["path"] == path]
    if not rows:
        return content
    row, = rows
    exact(row["current_identity"], content)
    text = content.decode("utf-8")
    for operation in row["operations"]:
        assert set(operation) == {"occurrences", "current_text", "previous_text"}
        assert type(operation["occurrences"]) is int and operation["occurrences"] == 1
        assert type(operation["current_text"]) is str and operation["current_text"]
        assert type(operation["previous_text"]) is str
        assert text.count(operation["current_text"]) == 1, path
        text = text.replace(operation["current_text"], operation["previous_text"], 1)
    restored = text.encode("utf-8")
    exact(row["previous_identity"], restored)
    return restored
# END EXACT MAIN3D7 SOURCE COMPOSITION


# BEGIN EXACT PHASE REGISTRATION LAYER
PHASE_MODULE = "neuron_phase_belief"
PHASE_PROFILE = "borrowed-buffers-u32-v1"
PHASE_IDENTITY = {
    "bytes": 54770,
    "sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676",
    "git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d",
}
PHASE_ROLE = json.loads(r'''{
  "module": "neuron_phase_belief",
  "role": "retained_oracle_only",
  "production_protocol_superseded": false,
  "replacement": null,
  "entry_profile": "borrowed-buffers-u32-v1",
  "hia_source": "hia/neuron_phase_belief.hepta",
  "production_link_sites": [],
  "production_entry": "Retained static Phase kernel generated from the exact original numeric source. The locked module is built with the complete current inventory; no Rust owner or production link site is registered by this source change. Static native ABI, numerical comparison, owner commit/replay and performance qualifications remain independent and are not inherited from prior shared-library or research results.",
  "consumer_packages": [],
  "source_git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d",
  "source_sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676",
  "authored_from_revision": "e6d6f5762658bcf672ebe6f77546613b0cd2b2e8",
  "historical_qualification_transferred": false,
  "performance_qualified": false,
  "production_owner_linked": false,
  "static_native_qualification_required": true
}''')


def project_phase_registration(root, lock, roles):
    """Undo only the declared Phase layer before the original Memory proof."""
    if sys.flags.optimize:
        raise RuntimeError("Phase registration admission requires active assertions")
    assert type(lock) is dict and type(roles) is dict
    lock, roles = copy.deepcopy(lock), copy.deepcopy(roles)
    modules, rows = lock["modules"], roles["modules"]
    assert type(modules) is list and type(rows) is list
    assert all(type(name) is str for name in modules)
    assert all(type(row) is dict and type(row.get("module")) is str for row in rows)
    names = [row["module"] for row in rows]
    assert len(modules) == len(set(modules))
    assert len(names) == len(set(names))
    assert len(modules) == len(rows) and set(modules) == set(names)
    profiles, memory = lock["entry_profiles"], lock["memory_profiles"]
    assert type(profiles) is dict and type(memory) is dict
    if PHASE_MODULE not in modules:
        assert PHASE_MODULE not in profiles and PHASE_MODULE not in memory
        return lock, roles
    assert len(modules) == len(rows) == 191
    assert modules[-1] == names[-1] == PHASE_MODULE
    assert modules[-2] == names[-2] == CANONICAL_MODULE
    assert profiles[PHASE_MODULE] == PHASE_PROFILE
    assert PHASE_MODULE not in memory
    row = rows[-1]
    row = project_phase_consumer_role(root, row)
    rows[-1] = row
    for field in (
        "production_protocol_superseded",
        "historical_qualification_transferred",
        "performance_qualified",
        "production_owner_linked",
    ):
        assert row[field] is False
    assert row["static_native_qualification_required"] is True
    assert json.dumps(
        row, sort_keys=True, ensure_ascii=False, allow_nan=False
    ) == json.dumps(
        PHASE_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False
    )
    exact(PHASE_IDENTITY, (Path(root) / PHASE_ROLE["hia_source"]).read_bytes())
    assert modules.pop() == PHASE_MODULE
    assert rows.pop()["module"] == PHASE_MODULE
    assert profiles.pop(PHASE_MODULE) == PHASE_PROFILE
    return lock, roles
# END EXACT PHASE REGISTRATION LAYER


# BEGIN EXACT PHASE OWNER SOURCE REGISTRATION
PHASE_CONSUMER_ROLE = json.loads('{"module": "neuron_phase_belief", "role": "current_opt_in_production", "production_protocol_superseded": false, "replacement": null, "entry_profile": "borrowed-buffers-u32-v1", "hia_source": "hia/neuron_phase_belief.hepta", "production_link_sites": ["codex-rs/utils/hia-native/build.rs"], "production_entry": "Under the explicit hia-native Cargo feature, PhaseBeliefCellV1::parse_hia_p32b3 selects the separately sealed HIA P32B3 backend and the safe six-argument 200/72/0 borrowed bridge. The admitted static archive digest is part of that backend seal; the default Rust backend, typed owner commit/replay/deduplication, clone and forecast boundaries remain independent. The current cold decoder still refuses this new backend. Native failures propagate without a successful Rust fallback. This is a source route declaration, not native, owner, cold-recovery, capacity or whole-product qualification; each current source tuple must run its original gates.", "consumer_packages": [{"package": "codex-hepta-neuron", "path": "codex-rs/hepta-neuron", "link_feature": "neuron-phase-belief"}], "source_git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d", "source_sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676", "authored_from_revision": "e6d6f5762658bcf672ebe6f77546613b0cd2b2e8", "historical_qualification_transferred": false, "performance_qualified": false, "production_owner_linked": true, "static_native_qualification_required": true, "owner_qualification_required": true, "whole_product_qualified": false, "production_source_revision": "21a961ba9c155077414c90d6ceb31721f9221121"}')
PHASE_CONSUMER_SOURCE_FILES = json.loads('[{"path": "codex-rs/hepta-neuron/BUILD.bazel", "bytes": 1825, "sha256": "5e93f6ffeddada86af817a7a25756ef539c3728242cbeca0c161299c772699f3", "git_blob": "56c582c2e1c3ff6cff1349c073da1ab2fea0371b"}, {"path": "codex-rs/hepta-neuron/Cargo.toml", "bytes": 1720, "sha256": "d18f18403ca52a80968e99430b1beb2b42436ff090624ad3c81ff66596ac17ae", "git_blob": "58b6235acf85df55e8598c3c56d1794146823c86"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs", "bytes": 15755, "sha256": "2a0d1fa35c80675a95d84315baa675aac60e2ee8c9655ccd6d95f6c7f4981f86", "git_blob": "9341738078a5a27811f289c867688b7d81ba65c3"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_hia_evidence.rs", "bytes": 1814, "sha256": "ef8aedad64087118b8e100ac082e927d0b4c9acc82a355f51c4b465fc1287389", "git_blob": "f2089e0c682c69c23fc0b1fab713a04ba17fb548"}, {"path": "codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs", "bytes": 19845, "sha256": "3e93333700bdc5f97ae5e9379d982e632948dc1ad1adb3d427a3de66f69355da", "git_blob": "db46f9f31c076bcda3b5c09d986e2eab081c29c9"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_cell.rs", "bytes": 16031, "sha256": "3cee37e3b1b292e9f6fe74d6729aab0ddd4c87027f8ca9d6fcafaecdf8bb20f9", "git_blob": "3a7ac8d9c1a4e0000cef19d6ab06606822027c11"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_clone.rs", "bytes": 13099, "sha256": "5013e2378dc503f82f4dedb3ec418c4aefef57abe9de2d57efe41cb9746f6986", "git_blob": "0a5144318efef0b34ce1be05db21e918827524ce"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_forecast.rs", "bytes": 10502, "sha256": "a8cb7d65fdc95b30ccfad0701d483a9b26ea3816fbde82960460f243bfb073c5", "git_blob": "6e4dccdde55703f2dee62c6cab45957fe4131b1e"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native.rs", "bytes": 3508, "sha256": "9776d220619b11e292451d2b960dcafee15a313811975b064ff862e8d1a4677f", "git_blob": "70defe40768d7fe935ef02e46253683373da56c7"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native_test_calls.rs", "bytes": 427, "sha256": "865fe540b83bf863a47ea7d159d669da2e3829b0fec0fb2315e8f38ef0e77957", "git_blob": "d3c818d377dabbbf0fe5c9236b7b52b53ace3cee"}, {"path": "codex-rs/hepta-neuron/src/phase_belief_native_tests.rs", "bytes": 8960, "sha256": "0d7c48012c087cee3028069cb7fdb9a1f331891b32163765450bb1bef2d2032a", "git_blob": "de775f29c7b0c7beb36e0dd37ab874f517339276"}, {"path": "codex-rs/utils/hia-native/BUILD.bazel", "bytes": 738, "sha256": "0f90c99a4ec92ea8b319d0298fed3c38c6e37775c8ab7690a70b998fe1d52424", "git_blob": "38c0a1a0fcd91165a38fea68a8425e25df2a4d61"}, {"path": "codex-rs/utils/hia-native/Cargo.toml", "bytes": 6035, "sha256": "b529511e6eecd32d544bb21bebb2281a9f3b9a5132ef054875a9ddd2bf431cf1", "git_blob": "3be44e41cb89c9b477d5478ffba055b79f58f66e"}, {"path": "codex-rs/utils/hia-native/build.rs", "bytes": 19241, "sha256": "6ce57033123da9c12311619ddd5d67cb01f7d1d5dff77e516c2f35e1af05d1d2", "git_blob": "db4148160bc0e7104aff4b8c01c20e917c1110a5"}, {"path": "codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv", "bytes": 130772, "sha256": "57d7e1bd9bc14c93b1ff13604ce8509eff397c4db36af2c8ddbfc23034afc5c9", "git_blob": "d3fc1e7c6302815a45c5950439bea4c22f71bee2"}, {"path": "codex-rs/utils/hia-native/src/borrowed.rs", "bytes": 1583, "sha256": "64befd08864665eaa9bfe8d9bd8364e6ad07eb3bfa47a8a72da7ab423e910228", "git_blob": "2f93b71eaea6ed258360c0963553820531b8998a"}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "bytes": 32557, "sha256": "32710ba02df654c383ed869dc6f1a789cc622459a707de964f4b17e9adcc39f3", "git_blob": "7e2b45f1fa3541617e93c74f73b5da39da864c54"}, {"path": "codex-rs/utils/hia-native/src/neuron_phase_belief.rs", "bytes": 1189, "sha256": "756d16f3fa14a544c0292a899b8dd238ef70dce63c8381b99ed51192c141c3fe", "git_blob": "aff698d9f24e8dc05ed7b056b77e15380b7c36bd"}, {"path": "codex-rs/utils/hia-native/src/neuron_phase_belief_tests.rs", "bytes": 5207, "sha256": "f72feac483600ace3acb4a07a90f5d27cf93c0f8c0651da4d3a296e782cf0007", "git_blob": "6b78c23b4ab15cc1f0f18d9c7c99b65deae8b37b"}, {"path": "hia/cargo_build.rs", "bytes": 18654, "sha256": "14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b", "git_blob": "3dd73ee702936c4ef8802aaf782bfd034b20940a"}, {"path": "hia/neuron_phase_belief.hepta", "bytes": 54770, "sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676", "git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d"}]')


def project_phase_consumer_role(root, row):
    assert type(row) is dict
    before = json.dumps(PHASE_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False)
    actual = json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if actual == before:
        return copy.deepcopy(row)
    for field in (
        "production_protocol_superseded", "historical_qualification_transferred",
        "performance_qualified", "whole_product_qualified",
    ):
        assert row[field] is False
    for field in (
        "production_owner_linked", "static_native_qualification_required",
        "owner_qualification_required",
    ):
        assert row[field] is True
    assert actual == json.dumps(
        PHASE_CONSUMER_ROLE, sort_keys=True, ensure_ascii=False, allow_nan=False)
    for item in PHASE_CONSUMER_SOURCE_FILES:
        exact(item, project_main3d7_source(
            item["path"], project_gaussian_source(
                item["path"], (Path(root) / item["path"]).read_bytes())))
    return copy.deepcopy(PHASE_ROLE)
# END EXACT PHASE OWNER SOURCE REGISTRATION


class Composition:

    # BEGIN EXACT MAIN3D7 COMPOSITION ADAPTER
    def project_current_main_source(self, path, content):
        if not self.composed:
            return content
        return project_main3d7_source(
            path, project_gaussian_source(path, content))
    # END EXACT MAIN3D7 COMPOSITION ADAPTER

    def __init__(self, root, *, manifest_bytes=None):
        if sys.flags.optimize:
            raise RuntimeError("composition admission requires active assertions")
        self.root = Path(root)
        raw = (
            (self.root / MANIFEST).read_bytes()
            if manifest_bytes is None
            else manifest_bytes
        )
        assert type(raw) is bytes
        assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256
        value = json.loads(raw)
        assert value["schema"] == (
            "codex.hia.memory-projection-digest.canonical-composition.v1"
        )
        assert value["predecessor_commit"] == PREDECESSOR
        assert value["appended_module"] == CANONICAL_MODULE
        assert type(value["predecessor_inventory_size"]) is int
        assert value["predecessor_inventory_size"] == 189
        assert type(value["composed_inventory_size"]) is int
        assert value["composed_inventory_size"] == 190
        assert value["original_189_qualification_transferred"] is False
        assert value["canonical_190_independent_qualification_required"] is True
        self.manifest = value
        self.registration_inputs = {
            row["path"]: row for row in value["predecessor_registration_inputs"]
        }
        assert len(self.registration_inputs) == 2
        assert set(self.registration_inputs) == {
            "hia/toolchain.json", "hia/joint_module_roles.json"
        }
        rows = value["production_sources"]
        assert type(rows) is list and len(rows) == 7
        self.production = {row["path"]: row for row in rows}
        assert set(self.production) == PRODUCTION_PATHS
        lock = json.loads((self.root / "hia/toolchain.json").read_bytes())
        roles = json.loads((self.root / "hia/joint_module_roles.json").read_bytes())
        _, _, self.composed = self.project_registrations(lock, roles)

    def project_registrations(self, lock, roles):
        """Return the exact original 189 view without mutating either input."""
        assert type(lock) is dict and type(roles) is dict
        lock = copy.deepcopy(lock)
        roles = copy.deepcopy(roles)
        modules = lock["modules"]
        module_roles = roles["modules"]
        assert type(modules) is list and type(module_roles) is list
        assert all(type(name) is str for name in modules)
        assert len(modules) == len(set(modules))
        assert all(type(row) is dict and type(row.get("module")) is str
                   for row in module_roles)
        names = [row["module"] for row in module_roles]
        assert len(names) == len(set(names))
        assert len(module_roles) == len(modules)
        assert set(names) == set(modules)
        lock, roles = project_gaussian_registration(self.root, lock, roles)
        lock, roles = project_phase_registration(self.root, lock, roles)
        modules, module_roles = lock["modules"], roles["modules"]
        assert len(modules) in (189, 190)
        composed = len(modules) == 190
        if composed:
            assert modules[-1] == CANONICAL_MODULE
            assert module_roles[-1]["module"] == CANONICAL_MODULE
            assert type(lock["memory_profiles"]) is dict
            assert lock["memory_profiles"].pop(CANONICAL_MODULE) == (
                self.manifest["appended_memory_profile"]
            )
            role = module_roles.pop()
            assert set(role) == (
                set(self.manifest["appended_role_without_current_source"])
                | SOURCE_FIELDS
            )
            metadata = {
                key: value for key, value in role.items()
                if key not in SOURCE_FIELDS
            }
            for field in (
                "historical_qualification_transferred",
                "production_protocol_superseded",
                "performance_qualified",
            ):
                assert metadata[field] is False
            assert json.dumps(
                metadata, sort_keys=True, ensure_ascii=False, allow_nan=False
            ) == json.dumps(
                self.manifest["appended_role_without_current_source"],
                sort_keys=True, ensure_ascii=False, allow_nan=False,
            )
            assert {key: role[key] for key in SOURCE_FIELDS} == source_fields(
                (self.root / "hia/memory_projection_canonicalize.hepta").read_bytes()
            )
            assert modules.pop() == CANONICAL_MODULE
        else:
            assert CANONICAL_MODULE not in modules
            assert CANONICAL_MODULE not in lock["memory_profiles"]

        assert len(modules) == len(module_roles) == 189
        assert modules[-1] == DIGEST_MODULE
        assert module_roles[-1]["module"] == DIGEST_MODULE
        digest_role = module_roles[-1]
        assert {key: digest_role[key] for key in SOURCE_FIELDS} == source_fields(
            (self.root / "hia/memory_projection_digest.hepta").read_bytes()
        )
        # Only this component's two current-source fields are normalized for the
        # predecessor identity proof.  All role metadata and every other role
        # remain covered by the exact complete predecessor serialization.
        comparison_roles = copy.deepcopy(roles)
        comparison_roles["modules"][-1].update(
            self.manifest["predecessor_digest_role_source"]
        )
        exact(self.registration_inputs["hia/toolchain.json"], encoded(lock))
        exact(self.registration_inputs["hia/joint_module_roles.json"],
              encoded(comparison_roles))
        return lock, roles, composed

    def project_production(self, path, content):
        """Undo only registered source layers, then verify the complete d5 image."""
        assert type(path) is str and path in self.production
        assert type(content) is bytes
        if self.composed:
            content = project_main3d7_source(
                path, project_gaussian_source(path, content))
        row = self.production[path]
        expected = (
            row["current_identity"] if self.composed
            else row["predecessor_identity"]
        )
        exact(expected, content)
        if self.composed:
            text = content.decode("utf-8")
            for operation in row["operations"]:
                assert set(operation) == {
                    "occurrences", "current_text", "predecessor_text"
                }
                assert type(operation["occurrences"]) is int
                assert operation["occurrences"] == 1
                assert type(operation["current_text"]) is str
                assert type(operation["predecessor_text"]) is str
                assert operation["current_text"]
                assert text.count(operation["current_text"]) == 1, path
                text = text.replace(
                    operation["current_text"], operation["predecessor_text"], 1
                )
            content = text.encode("utf-8")
        exact(row["predecessor_identity"], content)
        return content
