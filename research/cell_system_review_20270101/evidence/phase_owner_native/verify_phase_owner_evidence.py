"""Verify the retained Phase owner evidence without running native code."""

import hashlib
import json
import math
import struct
import sys
import tarfile
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path


EXPECTED_ARCHIVE = "8c2c367072e6bdaf9e91332ee3a1e2e015fb2ef5a7e097309ef05fbfc2a20550"
EXPECTED_SOURCE = "861dd5eebbffc22ce9ac71844d00f48794fc70db0fc6da82eefb6b52a9d5042a"
EXPECTED_PHASE = "9dcb393653aa5f679307a2404de4a67ef0524c2e1f0d8e73c1b23a1618d58672"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def binary64(bits):
    assert type(bits) is int and 0 <= bits < 2**64
    number = struct.unpack("<d", struct.pack("<Q", bits))[0]
    assert math.isfinite(number)
    return Fraction(number)


def verify(path):
    archive = Path(path)
    assert archive.stat().st_size == 2_207_360
    assert sha256(archive.read_bytes()) == EXPECTED_ARCHIVE
    with tarfile.open(archive, "r:xz") as bundle:
        def read(name):
            return bundle.extractfile(name).read()

        manifest = json.loads(read("BUNDLE_MANIFEST.json"))
        entries = manifest["members"]
        assert len(entries) == 868
        names = [entry["path"] for entry in entries]
        assert len(set(names)) == len(names)
        assert set(names) | {"BUNDLE_MANIFEST.json"} == {
            item.name for item in bundle.getmembers() if item.isfile()
        }
        total = 0
        for entry in entries:
            data = read(entry["path"])
            assert len(data) == entry["bytes"]
            assert sha256(data) == entry["sha256"], entry["path"]
            total += len(data)
        before = read("evidence/FA4_SOURCE_INPUT_MANIFEST.json")
        after = read("gate-owner-v1-readback/SOURCE_AFTER.json")
        assert before == after and sha256(before) == EXPECTED_SOURCE
        assert sha256(read("native-original/libcodex_hia_neuron_phase_belief.a")) == EXPECTED_PHASE
        junit = ET.fromstring(read("gate-owner-v1-readback/junit.xml"))
        tests = junit.findall(".//testcase")
        assert len(tests) == 5
        for case in tests:
            assert not list(case), ET.tostring(case).decode()
        assert sum("phase_native_" in case.get("name", "") for case in tests) == 3
        assert sum("phase_hia_" in case.get("name", "") for case in tests) == 2
        lines = read("gate-owner-v1/stderr.log").decode().splitlines()
        observations = [
            json.loads(line.strip().removeprefix("HIA_PHASE_RUST_BITS "))
            for line in lines if line.strip().startswith("HIA_PHASE_RUST_BITS ")
        ]
        fixture = read("fixed-source/codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv")
        fixtures = [line.split("\t") for line in fixture.decode().splitlines()
                    if line and not line.startswith("#")]
        assert len(observations) == len(fixtures) == 179
        assert len({row["case"] for row in observations}) == 179
        maximum = Fraction(0)
        decimals = []
        for row, reference in zip(observations, fixtures, strict=True):
            assert row["case"] == reference[0] and len(reference) == 5
            oracle = struct.unpack("<9Q", bytes.fromhex(reference[2]))
            historical = struct.unpack("<9Q", bytes.fromhex(reference[3]))
            assert tuple(row["hia_bits"]) == tuple(row["rust_bits"]) == historical
            assert row["different_words"] == row["cumulative_different_words"] == 0
            for actual, expected in zip(row["hia_bits"], oracle, strict=True):
                maximum = max(maximum, abs(binary64(actual) - binary64(expected)))
            decimals.append({"case": row["case"],
                             "hia_bits_decimal": [str(x) for x in row["hia_bits"]],
                             "rust_bits_decimal": [str(x) for x in row["rust_bits"]],
                             "oracle_bits_decimal": [str(x) for x in oracle]})
        assert decimals == json.loads(read("gate-owner-v1-readback/OBSERVED_179_CASES_DECIMAL.json"))
        assert maximum == Fraction(61, 2**53) and maximum < Fraction("2e-11")
        assert manifest["original_child_exit_code"] == 0
        assert manifest["original_runner_exit_code"] == 1
        assert manifest["independent_collector_exit_code"] == 0
        assert manifest["source_files_qualified"] == 15_796
        result = {"archive_sha256": EXPECTED_ARCHIVE, "indexed_files_verified": len(entries),
                  "payload_bytes_verified": total, "source_sha256": EXPECTED_SOURCE,
                  "source_before_equals_after": True, "tests_passed": len(tests),
                  "owner_tests": 2, "historical_panel_cases": len(observations),
                  "scalar_outputs": 179 * 9, "actual_rust_word_differences": 0,
                  "historical_word_differences": 0,
                  "maximum_oracle_error_exact": str(maximum),
                  "rust_or_native_execution_in_this_verifier": False,
                  "original_child_exit_code": 0, "original_runner_exit_code": 1,
                  "independent_collector_exit_code": 0}
    return result


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]), indent=2))
