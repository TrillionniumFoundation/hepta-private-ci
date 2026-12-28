#!/usr/bin/env python3
"""Compare native wire negotiation with the complete frozen Rust owner."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import threading

ROOT = Path(__file__).resolve().parents[2]
OWNER = "codex-rs/hepta-wire/src/version.rs"
ORIGINAL = "6c1b1596dc18b1fb00cf83340175d91fdbf20eb8"
OWNER_BLOB = "9c2365c16d1cb2d59d1e3b9cffe63aa8bc77860c"
OWNER_SHA = "99f97e7d19d251d33a2be43f48b39bf7f0a7fb49d943d9a1277c2c11f5fba4ea"
OWNER_BYTES = 11426
FIXTURE = ROOT / "hia/tests/fixtures/wire_negotiation_original.rs.gz"
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
DRIVER = r"""
use std::io::BufRead;
use std::io::Write;

fn main() {
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let line = line.expect("input line");
        let fields: Vec<&str> = line.split_whitespace().collect();
        assert_eq!(fields.len(), 5);
        let local_caps = fields[0].parse::<u64>().expect("local capabilities");
        let remote_caps = fields[1].parse::<u64>().expect("remote capabilities");
        let required = fields[2].parse::<u64>().expect("required capabilities");
        let versions = |text: &str| text.split(',')
            .map(|word| word.parse::<u16>().expect("version")).collect();
        let local = NegotiationOffer::new(versions(fields[3]), WireCapabilities(local_caps))
            .expect("canonical local offer");
        let remote = NegotiationOffer::new(versions(fields[4]), WireCapabilities(remote_caps))
            .expect("canonical remote offer");
        let words = match negotiate(&local, &remote, WireCapabilities(required)) {
            Ok(result) => [1, 0, u64::from(result.version.as_u16()), result.capabilities.bits()],
            Err(NegotiationError::NoCommonVersion) => [1, 1, 0, 0],
            Err(NegotiationError::MissingRequiredCapabilities { required, common }) =>
                [1, 2, required, common],
            Err(NegotiationError::UnknownCapabilities(bits)) => [1, 3, bits, 0],
            Err(error) => panic!("unexpected original decision: {error}"),
        };
        writeln!(output, "{} {} {} {}", words[0], words[1], words[2], words[3])
            .expect("oracle output");
    }
}
"""


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(local, remote, local_caps, remote_caps, required):
    words = (1, len(local), len(remote), local_caps, remote_caps, required, *local, *remote)
    return struct.pack(f"<{len(words)}Q", *words)


def request(raw):
    """Validate only framing; the frozen Rust executable decides domain results."""
    if len(raw) < 48:
        return None
    protocol, nl, nr, local_caps, remote_caps, required = struct.unpack("<6Q", raw[:48])
    if protocol != 1 or not (1 <= nl <= 16 and 1 <= nr <= 16):
        return None
    if len(raw) != 48 + 8 * (nl + nr):
        return None
    versions = struct.unpack(f"<{nl + nr}Q", raw[48:])
    local, remote = versions[:nl], versions[nl:]
    for offer in (local, remote):
        if any(not 1 <= value <= 65535 for value in offer):
            return None
        if any(a >= b for a, b in zip(offer, offer[1:])):
            return None
    return local_caps, remote_caps, required, local, remote


def cases():
    patterns = ((1,), (2,), (1, 2), (99,), (1, 99), (2, 99), (1, 2, 99),
                tuple(range(1, 17)), tuple(range(3, 19)), (65535,))
    for local, remote, lc, rc, required in itertools.product(patterns, patterns, range(8),
                                                           range(8), range(8)):
        yield "known-domain", frame(local, remote, lc, rc, required), 32, b""
    for local, remote, required in itertools.product(
            patterns[:7], patterns[:7], (MAX, *(1 << bit for bit in range(3, 64)))):
        yield "unknown-required", frame(local, remote, 7, 7, required), 32, b""

    valid = frame((1, 2), (1, 2), 7, 7, 1)
    for size in range(385):
        yield "source-extent", (valid + bytes(385))[:size], 32, b""
    for capacity, workspace in itertools.product(range(34), (b"", b"\x5a" * 17)):
        yield "capacity", valid, capacity, workspace
    for capacity in (64, 256):
        yield "output-tail", valid, capacity, bytes(range(256))
    words = list(struct.unpack("<10Q", valid))
    for position in (0, 1, 2, 6, 7, 8, 9):
        for value in (0, 1, 2, 16, 17, 65535, 65536, 1 << 63, MAX):
            changed = list(words)
            changed[position] = value
            raw = struct.pack("<10Q", *changed)
            for capacity in (0, 31, 32):
                yield "framing-precedence", raw, capacity, b"\xa5"
    for caps in (8, 1 << 32, 1 << 63, MAX):
        yield "full-width-capabilities", frame((1, 2), (1, 2), caps, caps, 0), 32, b""

    rng = random.Random(0x57495245)
    for index in range(1024):
        if index % 2:
            offers = []
            for _ in range(2):
                values = set(rng.sample(range(1, 65536), rng.randrange(1, 15)))
                values.update((1, 2))
                offers.append(tuple(sorted(values)))
            required = rng.randrange(8) if index % 3 else rng.getrandbits(64)
            raw = frame(*offers, rng.randrange(8), rng.randrange(8), required)
        else:
            raw = rng.randbytes(rng.randrange(385))
        yield "random", raw, rng.choice((0, 31, 32, 64)), b"\x5a" * (index % 17)


def original_results(original, corpus, work, report):
    source = work / "original.rs"
    binary = work / "original"
    source.write_bytes(original + DRIVER.encode())
    rustc = os.environ.get("RUSTC") or shutil.which("rustc")
    require(rustc, "rustc is required to execute the complete frozen Rust owner")
    command = [rustc, "--edition=2021", "-Awarnings", str(source), "-o", str(binary)]
    built = subprocess.run(command, capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(built.stdout)
    (work / "rustc.stderr").write_bytes(built.stderr)
    require(built.returncode == 0, f"original Rust compilation failed: {built.stderr.decode()}")
    unique = {}
    for _, raw, capacity, _ in corpus:
        fields = request(raw)
        if fields is not None and capacity >= 32:
            unique[raw] = fields
    require(unique, "the differential corpus contains no accepted requests")
    lines = []
    for lc, rc, required, local, remote in unique.values():
        lines.append(f"{lc} {rc} {required} " + ",".join(map(str, local))
                     + " " + ",".join(map(str, remote)))
    executed = subprocess.run([str(binary)], input=("\n".join(lines) + "\n").encode(),
                              capture_output=True, timeout=120)
    (work / "oracle.stderr").write_bytes(executed.stderr)
    require(executed.returncode == 0, "frozen original Rust execution failed")
    replies = executed.stdout.splitlines()
    require(len(replies) == len(unique), "frozen oracle returned an incomplete result set")
    result = {}
    for raw, line in zip(unique, replies):
        words = tuple(map(int, line.split()))
        require(len(words) == 4 and words[0] == 1, "invalid frozen oracle reply")
        result[raw] = struct.pack("<4Q", *words)
    report["original_execution"] = dict(cases=len(result), compiled_source_sha256=digest(
        source.read_bytes()), binary_sha256=digest(binary.read_bytes()), command=command)
    return result


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_wire_negotiation
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, oracle):
        label, raw, capacity, workspace = case
        valid = request(raw) is not None
        wanted = INVALID if not valid else SHORT if capacity < 32 else 32
        payload = oracle[raw] if wanted == 32 else b""
        buffers = [bytearray(GUARD + body + GUARD)
                   for body in (raw, b"\xa5" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                    for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], len(workspace))
        expected = bytearray(before[1])
        expected[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned == 32 else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0] and buffers[1] == expected
                and buffers[2] == before[2], json.dumps(dict(
                    label=label, source=raw.hex(), capacity=capacity, wanted=wanted,
                    returned=returned, expected=bytes(expected).hex(),
                    output=bytes(buffers[1]).hex(), source_unchanged=buffers[0] == before[0],
                    workspace_unchanged=buffers[2] == before[2])))


def exercise(library, original, work, report):
    corpus = list(cases())
    oracle = original_results(original, corpus, work, report)
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case, oracle)
        concurrent = [("concurrent", *case[1:]) for case in corpus[:512]]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda case: probe.call(case, oracle), concurrent))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] > 0, "no native calls executed")


def verify(args, report):
    original = gzip.decompress(FIXTURE.read_bytes())
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    require((len(original), digest(original), blob) == (OWNER_BYTES, OWNER_SHA, OWNER_BLOB),
            "complete immutable original wire owner differs")
    source = ROOT / "hia/wire_negotiation.hepta"
    contract_path = ROOT / "hia/wire_negotiation.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require((contract["schema"], contract["source_sha256"], contract["source_bytes"])
            == ("codex.hia.wire-negotiation-buffer-contract.v1", digest(source.read_bytes()),
                source.stat().st_size), "contract/source differs")
    require(contract["source_authority"] == dict(revision=ORIGINAL, path=OWNER, blob=OWNER_BLOB,
            sha256=OWNER_SHA, bytes=OWNER_BYTES, fixture=str(FIXTURE.relative_to(ROOT))),
            "contract behavioral authority differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_wire_negotiation.so"
    require(str(library) in report["inputs"], "native wire library not admitted")
    for path in (Path(__file__).resolve(), source, contract_path, FIXTURE):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, original, work, report)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build inputs changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report and build output must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.wire-negotiation-abi.v1", passed=False, skipped=0,
                  native_calls=0, native_abi_passed=False,
                  scope="Version negotiation against the frozen Rust owner; raw ABI guards. "
                        "Actual hepta-wire consumers require their separate Cargo tests.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "skipped", "native_calls")}))


if __name__ == "__main__":
    main()
