"""Reuse the admitted complete four-crate Rust snapshot without copying old versions."""
from pathlib import Path

import neuron_temporal_trace_oracle as owner
from neuron_temporal_trace_execution import track

ROOT = Path(__file__).resolve().parent.parent.parent
OWNER = "codex-rs/hepta-neuron/src/multimodal_stem.rs"
ORIGINAL = "hia/tests/fixtures/neuron_temporal_trace/originals/" + OWNER
ORIGINAL_IDENTITY = {
    "bytes": 21603,
    "sha256": "94806c0e0cc3321089d3b4fb874dab95ac7f8eaa2432646f77d937d84c83c176",
    "git_blob": "624e4fcbd86d3d0b6604015db547d0a416b3afa9",
}
ROUTE = b'''#[cfg(feature = "hia-native")]
#[path = "multimodal_stem_native.rs"]
mod native;

'''
SCALE = b"const MULTIMODAL_Q24_SCALE: i128 = 1_i128 << 24;"
NEW_TESTS = b'''
#[cfg(test)]
#[path = "multimodal_affine_tests.rs"]
mod affine_tests;
'''


def admit_default(report):
    frozen = ROOT / ORIGINAL
    identity = track(report, frozen)
    assert all(identity[key] == value for key, value in ORIGINAL_IDENTITY.items())
    original = frozen.read_bytes()
    start = original.index(b"        let mut output = Vec::with_capacity(self.output_width);")
    end = original.index(b"\n    }\n}", start)
    arithmetic = original[start:end]
    gated = (
        b'        #[cfg(feature = "hia-native")]\n'
        b"        {\n            native::project(self, features_q24)\n        }\n"
        b'        #[cfg(not(feature = "hia-native"))]\n'
        b"        {\n" + b"\n".join(b"    " + line for line in arithmetic.split(b"\n"))
        + b"\n        }"
    )
    expected = original[:start] + gated + original[end:]
    assert expected.count(SCALE) == 1
    expected = expected.replace(SCALE, ROUTE + b'#[cfg(not(feature = "hia-native"))]\n' + SCALE, 1)
    expected += NEW_TESTS
    live = ROOT / OWNER
    track(report, live)
    assert live.read_bytes() == expected, "complete original default projection changed"
    original_test = ROOT / "hia/tests/fixtures/neuron_temporal_trace/originals/codex-rs/hepta-neuron/src/multimodal_stem_tests.rs"
    live_test = ROOT / "codex-rs/hepta-neuron/src/multimodal_stem_tests.rs"
    track(report, original_test)
    track(report, live_test)
    assert original_test.read_bytes() == live_test.read_bytes(), "original stem tests changed"
    report["default_projection"] = {
        "original": identity,
        "complete_original_file_preserved": True,
        "original_test_file_preserved": True,
        "only_cfg_dispatch_and_new_test_registration_added": True,
    }


def compile_versions(work, rustc, cargo, library_dir, report):
    admit_default(report)
    binaries = owner.compile_versions(
        work, rustc, cargo, library_dir, report,
        owner=OWNER,
        driver_files=(
            "neuron_multimodal_affine_driver.rs.txt",
            "neuron_multimodal_affine_root.rs.txt",
            "neuron_multimodal_affine_main.rs.txt",
        ),
        module="neuron_multimodal_affine",
        native_main_flags=("--cfg", "hia_affine_native"),
        native_link_args=("-C", "link-arg=-Wl,--wrap=codex_hia_neuron_multimodal_affine"),
        scope=(
            "Full unchanged original Q24 stem and actual complete frozen four crates; "
            "current default and current native complete four crates; identical appended "
            "public-call transport; checked and optimized Rust; actual native feature "
            "closure and locked archives. Native call counts observe the real symbol "
            "without changing pointers, lengths or return values. Original complete "
            "owner tests and F32/F32LE gates remain separate requirements."
        ),
    )
    assert "neuron-multimodal-affine" in report["actual_native_feature_closure"]["codex-utils-hia-native"]
    return binaries
