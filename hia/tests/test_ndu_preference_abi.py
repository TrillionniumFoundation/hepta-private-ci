#!/usr/bin/env python3
"""Compare the native NDU ABI against one shared, actual original Rust run."""

import argparse
from pathlib import Path

from ndu_abi_worker import run as run_module


QUALIFICATION_PATHS = ('codex-rs/hepta-ndu/src/preference.rs', 'codex-rs/hepta-ndu/src/preference_tests.rs', 'codex-rs/hepta-ndu/src/preference_native.rs', 'codex-rs/hepta-ndu/src/preference_native_tests.rs', 'codex-rs/utils/hia-native/src/ndu_preference.rs', 'hia/tests/test_ndu_preference_abi.py', 'codex-rs/hepta-ndu/src/fixed.rs', 'codex-rs/hepta-ndu/src/preference_native_differential_tests.rs', 'hia/tests/fixtures/rewrite_ndu_original/preference.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/fixed.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/preference_tests.rs.txt')


def run(args):
    return run_module('ndu_preference', args, QUALIFICATION_PATHS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--original-report", type=Path, required=True)
    parser.add_argument("--original-report-sha256", required=True)
    parser.add_argument("--candidate-identity", type=Path, required=True)
    parser.add_argument("--candidate-identity-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
