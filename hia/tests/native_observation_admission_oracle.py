"""Rebuild the complete original b585 observation function and serialize its full effect."""
import hashlib
import json
from pathlib import Path
import struct

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/native_observation_admission/manifest.json"
QUARANTINE = b"historical runtime.codex dispatch lacks claim-time authority frontier; terminal truth retained but success qualification denied"
CANCEL = b"durable cancellation was requested before terminal observation"


def byte_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.native-observation-admission-original.v1"
    assert manifest["revision"] == "b58586d0a0902236ce92f7ef057b3f4f15a2dd63"
    assert manifest["tree"] == "76c3b956dfa9bd8e39963c2acf8c01ea7b18b49e"
    assert set(manifest["blocks"]) == set(manifest["types"]) | {
        "Error", "validate_identity", "validate_digest", "apply_observation"}
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        assert row["source_path"] in manifest["sources"]
        blocks[name] = path.read_text(encoding="utf-8")
    types = []
    for name in manifest["types"]:
        text = "".join(line for line in blocks[name].splitlines(keepends=True)
                       if line not in ("    #[serde(default)]\n", "    #[default]\n"))
        assert "#[" not in text
        types.append("#[derive(Clone, Debug, Eq, PartialEq)]\n" + text)
    derived_types = "\n".join(types)
    helpers = blocks["validate_identity"] + "\n" + blocks["validate_digest"]
    reference = (derived_types + "\n#[derive(Clone, Debug, Eq, PartialEq)]\n"
                 + blocks["Error"] + "\n" + helpers + "\n" + blocks["apply_observation"])
    for name, expected in (("derived_types", derived_types), ("derived_helpers", helpers),
                           ("standalone_reference", reference)):
        row = manifest[name]
        actual = (ROOT / row["path"]).read_bytes()
        assert actual == expected.encode("utf-8"), name
        assert all(byte_identity(actual)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
    main_row = manifest["oracle_main"]
    main = (ROOT / main_row["path"]).read_bytes()
    assert all(byte_identity(main)[key] == main_row[key] for key in ("bytes", "sha256", "git_blob"))
    generated = "#![allow(dead_code)]\n" + reference + main.decode("utf-8")
    assert byte_identity(generated.encode("utf-8")) == manifest["generated_source"]
    return generated, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = "The complete exact b585 apply_observation function and helpers receive full UTF-8 strings. Only serializer/default attributes are removed from ten data definitions; the unchanged function mutates its original record. The scaffold verifies all untouched fields, serializes the complete observation and emits normalization effects after the original call. ABI frames never decide the Rust result."
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(paths)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "native_observation_admission_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries

class Reader:
    def __init__(self, raw):
        self.raw = raw
        self.at = 0

    def word(self):
        assert self.at + 8 <= len(self.raw)
        value = struct.unpack_from("<Q", self.raw, self.at)[0]
        self.at += 8
        return value

    def text(self):
        length = self.word()
        assert length <= 2 * 1048576 and self.at + length <= len(self.raw)
        value = self.raw[self.at:self.at + length]
        self.at += length
        value.decode("utf-8")
        return value


def projected_record(case, decision):
    """Serialize only the declared action; this function has no admission predicates."""
    w = case.scalar_words()
    t = [value.encode("utf-8") for value in case.strings()]
    assert decision in (0, 1, 2, 3, 4, 5, 6, 7, 256, 512, 768)
    status = decision if 1 <= decision <= 7 else 0
    if status:
        state, present, turn = w[23], w[5], t[3] if w[5] else b""
        if w[7]:
            meta = [w[16], w[17], w[18], w[19], w[20] if w[19] else 0, w[21], 1, w[22]]
            texts = [b"previous-thread-ignored", b"previous-turn-ignored",
                     b"previous-model-ignored", b"previous-provider-ignored",
                     t[12], b"previous-stop-ignored", t[14] if w[21] == 2 else b"",
                     t[13] if w[22] else b""]
        else:
            meta = texts = None
    else:
        state = 5 if w[10] else 4
        present = int(bool(t[7]) or bool(w[5]))
        turn = t[7] if t[7] else (t[3] if w[5] else b"")
        meta = [w[8], w[9], w[10], w[11], w[12] if w[11] else 0, w[13], w[15], w[14]]
        texts = [t[4], t[7], t[6], t[5], t[8], t[9] if w[15] else b"",
                 t[11] if w[13] == 2 else b"", t[10] if w[14] else b""]
        if decision == 256:
            meta[1], meta[6], texts[5] = 5, 1, QUARANTINE
        elif decision == 512:
            assert not w[15]
            meta[1], meta[6], texts[5] = 3, 1, CANCEL
        elif decision == 768:
            assert w[15]
            meta[1] = 3
    raw = bytearray(struct.pack("<5Q", decision, status, state, w[24], present))
    raw.extend(struct.pack("<Q", len(turn)))
    raw.extend(turn)
    raw.extend(struct.pack("<Q", int(meta is not None)))
    if meta is not None:
        raw.extend(struct.pack("<8Q", *meta))
        for text in texts:
            raw.extend(struct.pack("<Q", len(text)))
            raw.extend(text)
    return bytes(raw)


def read_records(raw, labelled):
    reader = Reader(raw)
    result = []
    for index, (label, case) in enumerate(labelled):
        start = reader.at
        decision, status, state, revision = [reader.word() for _ in range(4)]
        assert status <= 7 and state <= 5
        present = reader.word()
        assert present in (0, 1)
        turn = reader.text()
        assert present or not turn
        has_observation = reader.word()
        assert has_observation in (0, 1)
        metadata = texts = None
        if has_observation:
            metadata = [reader.word() for _ in range(8)]
            assert metadata[0] <= 3 and metadata[1] <= 6 and metadata[5] <= 2
            assert all(metadata[i] in (0, 1) for i in (2, 3, 6, 7))
            texts = [reader.text() for _ in range(8)]
            assert metadata[3] or metadata[4] == 0
            assert metadata[6] or not texts[5]
            assert metadata[7] or not texts[7]
            assert metadata[5] == 2 or not texts[6]
        record = raw[start:reader.at]
        assert record == projected_record(case, decision), (index, label)
        row = {"index": index, "label": label, "decision": decision, "status": status,
               "state": state, "revision": revision, "record_turn_present": present,
               "record_turn": byte_identity(turn), "observation_present": has_observation,
               "output_start": start, "output_bytes": len(record),
               "output_sha256": hashlib.sha256(record).hexdigest()}
        if metadata is not None:
            row["observation_metadata"] = metadata
            row["observation_strings"] = [byte_identity(value) for value in texts]
        result.append((row, record))
    assert reader.at == len(raw), "trailing original output"
    return result

