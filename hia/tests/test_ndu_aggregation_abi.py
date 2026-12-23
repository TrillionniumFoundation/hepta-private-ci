#!/usr/bin/env python3
"""Compare the native NDU ABI against one shared, actual original Rust run."""

import argparse
from pathlib import Path

from ndu_abi_worker import run as run_module


QUALIFICATION_PATHS = ('codex-rs/hepta-ndu/src/evaluator.rs', 'codex-rs/hepta-ndu/src/evaluator_tests.rs', 'codex-rs/hepta-ndu/src/aggregation_native.rs', 'codex-rs/hepta-ndu/src/aggregation_native_tests.rs', 'codex-rs/utils/hia-native/src/ndu_aggregation.rs', 'hia/tests/test_ndu_aggregation_abi.py', 'codex-rs/hepta-ndu/src/owner.rs', 'hia/tests/fixtures/rewrite_ndu_original/evaluator.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/evaluator_tests.rs.txt', 'codex-rs/hepta-memory-retrieval/src/engram.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_fixed.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_native_boundary_tests.rs', 'codex-rs/hepta-memory-retrieval/src/engram_tests.rs', 'codex-rs/hepta-memory-retrieval/src/engram_support_strength.rs', 'codex-rs/hepta-memory-retrieval/src/engram_support_strength_tests.rs', 'codex-rs/hepta-memory-retrieval/Cargo.toml', 'codex-rs/hepta-memory-retrieval/src/lib.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound.rs', 'codex-rs/hepta-memory-retrieval/src/generator.rs', 'codex-rs/hepta-memory-retrieval/src/decision.rs', 'codex-rs/hepta-memory-retrieval/src/engram_order_tests.rs', 'codex-rs/hepta-types/src/fixed.rs', 'codex-rs/hepta-types/src/identity.rs', 'codex-rs/hepta-types/src/bounded.rs', 'codex-rs/hepta-types/src/lib.rs', 'codex-rs/hepta-memory/Cargo.toml', 'codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs', 'codex-rs/hepta-agentd/Cargo.toml', 'codex-rs/utils/hia-native/Cargo.toml', 'codex-rs/utils/hia-native/build.rs', 'codex-rs/utils/hia-native/src/lib.rs', 'codex-rs/utils/hia-native/src/borrowed.rs', 'codex-rs/Cargo.lock', 'hia/joint_module_roles.json', 'hia/consumer_manifest.py', 'hia/toolchain.json', 'bazel/rules/hia_gnu_consumers.bzl', 'codex-rs/hepta-memory-retrieval/src/generation_bound_tests.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_tests.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_reference.rs')


def run(args):
    return run_module('ndu_aggregation', args, QUALIFICATION_PATHS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--library", type=Path)
    parser.add_argument("--symbol", default="f0")
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--original-report", type=Path, required=True)
    parser.add_argument("--original-report-sha256", required=True)
    parser.add_argument("--candidate-identity", type=Path, required=True)
    parser.add_argument("--candidate-identity-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
