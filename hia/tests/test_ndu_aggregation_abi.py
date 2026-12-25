#!/usr/bin/env python3
"""Compare the native NDU ABI against one shared, actual original Rust run."""

import argparse
from pathlib import Path

from ndu_abi_worker import run as run_module


QUALIFICATION_PATHS = ('codex-rs/hepta-ndu/src/evaluator.rs', 'codex-rs/hepta-ndu/src/evaluator_tests.rs', 'codex-rs/hepta-ndu/src/aggregation_native.rs', 'codex-rs/hepta-ndu/src/aggregation_native_tests.rs', 'codex-rs/utils/hia-native/src/ndu_aggregation.rs', 'hia/tests/test_ndu_aggregation_abi.py', 'codex-rs/hepta-ndu/src/owner.rs', 'hia/tests/fixtures/rewrite_ndu_original/evaluator.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/evaluator_tests.rs.txt')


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
