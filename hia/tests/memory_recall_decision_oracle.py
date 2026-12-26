"""Compile the unchanged frozen Memory recall decision; do not emulate it in Python."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "hia/tests/fixtures/memory_recall_decision"
REVISION = "8e6586e90a630327085d4e61d2401959bfe8b863"
TREE = "70054399dce269c2b9b87f0b8f25ca39960db61c"
FILES = [
    {
        "path": "codex-rs/hepta-memory/src/recall.rs",
        "fixture": "hia/tests/fixtures/memory_recall_decision/recall.rs.txt",
        "git_blob": "542fbfcd48870922471c52cf0081f3d958cb9ba8",
        "sha256": "325d2c32764b20f85b4c939df07028f4ae4479c0f399511b0447751ff5eef2ed",
        "bytes": 47494,
    },
    {
        "path": "codex-rs/hepta-contracts/src/memory.rs",
        "fixture": "hia/tests/fixtures/memory_recall_decision/memory_contracts.rs.txt",
        "git_blob": "66dc7d0200e6708b080e67cb21c3d29988b595c1",
        "sha256": "45162ae4d2dae44981cc2f4d36ab5477d02914247d048aa8d29030fda4067ec3",
        "bytes": 30083,
    },
]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frozen_source():
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest["schema"] == "codex.hia.memory-recall-original.v1"
            and manifest["revision"] == REVISION and manifest["tree"] == TREE
            and manifest["files"] == FILES, "original recall authority changed")
    sources, bindings = {}, {str(manifest_path): file_digest(manifest_path)}
    for item in FILES:
        path = ROOT / item["fixture"]
        raw = path.read_bytes()
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"]
                and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                == item["git_blob"], "original recall bytes changed: " + item["path"])
        sources[item["path"]] = raw.decode()
        bindings[str(path)] = item["sha256"]
    recall = sources[FILES[0]["path"]]
    marker = "#[cfg(test)]\nmod tests {"
    require(recall.count(marker) == 1, "ambiguous original recall test boundary")
    typed_path = FIXTURES / "recall_original.rs.txt"
    require(typed_path.read_text() == recall.split(marker)[0],
            "typed recall oracle differs from the entire original implementation")
    bindings[str(typed_path)] = file_digest(typed_path)
    return sources, manifest, bindings


def selected_blocks(sources):
    recall, contracts = (sources[item["path"]] for item in FILES)
    markers = {
        "integer_score": (recall, "        counts.matched += 1;",
                          "\n    }\n\n    scored.sort_by"),
        "complete_selection": (recall, "    scored.sort_by(",
                               "\n\n    let reason ="),
        "source_index": (recall, "fn source_index(source_kind: MemorySourceKind)",
                         "\n\nfn source_kind_tag("),
        "score_validation": (contracts, "impl RecallScorePpm {",
                             "\n\nimpl<'de> Deserialize<'de> for RecallScorePpm"),
        "stable_comparator": (contracts, "impl RankedMemoryRef {",
                              "\n\n#[derive(Clone, Copy, Debug, Deserialize"),
        "scored_candidate": (recall, "struct ScoredCandidate {",
                             "\n\n/// Runs a pure, deterministic shadow recall."),
        "complete_counts": (recall, "pub struct RecallCounts {",
                            "\n\n#[derive(Clone, Debug, Eq, PartialEq, Serialize)]\npub struct RecallObservation"),
        "score_type": (contracts, "pub struct RecallScorePpm(u32);",
                       "\n\nimpl RecallScorePpm"),
        "ranked_type": (contracts, "pub struct RankedMemoryRef {",
                        "\n\nimpl RankedMemoryRef"),
        "source_kind": (contracts, "pub enum MemorySourceKind {",
                        "\n\n#[derive(Clone, Debug, Deserialize"),
        "source_limit": (contracts, "    pub fn max_items_per_source(&self) -> u32 {",
                         "\n\n    pub fn max_items("),
        "item_limit": (contracts, "    pub fn max_items(&self) -> u32 {",
                       "\n\n    pub fn max_item_tokens("),
        "token_limit": (contracts, "    pub fn max_total_tokens(&self) -> u32 {",
                        "\n\n    pub fn max_context_window_ppm("),
    }
    blocks, identities = {}, {}
    for name, (source, start, end) in markers.items():
        require(source.count(start) == 1, "ambiguous frozen start: " + name)
        begin = source.index(start)
        finish = source.index(end, begin)
        block = source[begin:finish]
        blocks[name] = block
        identities[name] = {
            "sha256": digest(block.encode()), "bytes": len(block.encode()),
            "start_line": source[:begin].count("\n") + 1,
            "end_line": source[:finish].count("\n") + 1,
        }
    return blocks, identities


PRELUDE = r"""
use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::io::{Read, Write};

const SCORE_SCALE_PPM: u32 = 1_000_000;

#[derive(Clone, Eq, Ord, PartialEq, PartialOrd)]
pub struct MemoryId(String);

#[derive(Clone)]
pub struct RevisionStamp {
    pub revision: u64,
    pub content_sha256: String,
}

struct MemoryProvenance { source_kind: MemorySourceKind }
struct MemoryRevision {
    memory_id: MemoryId,
    revision: RevisionStamp,
    provenance: MemoryProvenance,
}
struct Candidate {
    revision: MemoryRevision,
    source_updated_at_unix_seconds: i64,
    token_count: u32,
    overlap: u64,
}
struct Limits {
    max_items_per_source: u32,
    max_items: u32,
    max_total_tokens: u32,
}
struct RecallRequest { limits: Limits }

fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
}
"""

OBSERVE_START = r"""
fn observe(raw: &[u8]) -> Vec<u8> {
    assert!(raw.len() >= 48);
    let header: [u64; 6] = std::array::from_fn(|index| word(raw, index));
    let n = usize::try_from(header[1]).unwrap();
    assert!(header[0] == 1 && n <= 512 && raw.len() == 48 + n * 32);
    assert!((1..=16384).contains(&header[2]) && (1..=16).contains(&header[3]));
    assert!((1..=header[3]).contains(&header[4]) && (1..=999).contains(&header[5]));
    let request = RecallRequest { limits: Limits {
        max_items: header[3] as u32,
        max_items_per_source: header[4] as u32,
        max_total_tokens: header[5] as u32,
    }};
    let query_tokens = vec![(); header[2] as usize];
    let candidates = (0..n).map(|ordinal| {
        let offset = 6 + ordinal * 4;
        let overlap = word(raw, offset);
        let source = word(raw, offset + 1);
        let tokens = word(raw, offset + 2);
        let timestamp = word(raw, offset + 3) as i64;
        assert!(overlap <= header[2] && source <= 2 && (1..=999).contains(&tokens));
        Candidate {
            revision: MemoryRevision {
                // Actual String ordering is retained; fixed-width identities
                // represent the host's already sorted unique MemoryId rows.
                memory_id: MemoryId(format!("memory:v1:{ordinal:064x}")),
                revision: RevisionStamp { revision: 1, content_sha256: "fixture".into() },
                provenance: MemoryProvenance { source_kind: match source {
                    0 => MemorySourceKind::CodexStage1Summary,
                    1 => MemorySourceKind::ReviewedHeptaMemory,
                    2 => MemorySourceKind::LocalKgEpisode,
                    _ => unreachable!(),
                }},
            },
            source_updated_at_unix_seconds: timestamp,
            token_count: tokens as u32,
            overlap,
        }
    }).collect::<Vec<_>>();
    let ordinal_by_id = candidates.iter().enumerate()
        .map(|(ordinal, candidate)| (candidate.revision.memory_id.clone(), ordinal as u64))
        .collect::<BTreeMap<_, _>>();
    let mut counts = RecallCounts::default();
    let mut scored = Vec::new();
    for candidate in &candidates {
        let overlap = candidate.overlap;
        if overlap == 0 {
            continue;
        }
"""

OBSERVE_END = r"""
    let counters = [
        u64::from(counts.matched), u64::from(counts.selected),
        u64::from(counts.source_budget_excluded), u64::from(counts.total_token_budget_excluded),
        u64::from(selected_tokens), u64::from(source_counts[0]),
        u64::from(source_counts[1]), u64::from(source_counts[2]),
    ];
    let mut output = Vec::with_capacity(112 + selected.len() * 16);
    for value in header.into_iter().chain(counters) {
        output.extend_from_slice(&value.to_le_bytes());
    }
    for ranked in selected {
        output.extend_from_slice(&ordinal_by_id[&ranked.memory_id].to_le_bytes());
        output.extend_from_slice(&u64::from(ranked.score_ppm.get()).to_le_bytes());
    }
    output
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert!(!input.is_empty(), "original decision corpus must be nonempty");
    let stdout = std::io::stdout();
    let mut output = std::io::BufWriter::new(stdout.lock());
    let mut at = 0_usize;
    while at < input.len() {
        assert!(input.len() - at >= 8, "truncated original request prefix");
        let size = usize::try_from(u64::from_le_bytes(input[at..at + 8].try_into().unwrap())).unwrap();
        at += 8;
        assert!((48..=16432).contains(&size) && size <= input.len() - at);
        let reply = observe(&input[at..at + size]);
        at += size;
        output.write_all(&(reply.len() as u64).to_le_bytes()).unwrap();
        output.write_all(&reply).unwrap();
    }
    output.flush().unwrap();
}
"""


def generated_source(sources):
    blocks, identities = selected_blocks(sources)
    text = PRELUDE + (
        "\n#[derive(Clone, Copy)]\n" + blocks["source_kind"]
        + "\n#[derive(Clone, Copy, Eq, Ord, PartialEq, PartialOrd)]\n" + blocks["score_type"]
        + "\n" + blocks["score_validation"]
        + "\n" + blocks["ranked_type"] + "\n" + blocks["stable_comparator"]
        + "\n#[derive(Default)]\n" + blocks["complete_counts"]
        + "\n" + blocks["scored_candidate"] + "\n" + blocks["source_index"]
        + "\nimpl Limits {\n" + "\n".join(blocks[name] for name in (
            "source_limit", "item_limit", "token_limit",
        )) + "\n}\n" + OBSERVE_START + blocks["integer_score"] + "\n    }\n"
        + blocks["complete_selection"] + "\n" + OBSERVE_END
    )
    require(all(text.count(block) == 1 for block in blocks.values()),
            "original recall decision statements changed or duplicated")
    return text, identities


def build_original(work, report):
    sources, manifest, bindings = frozen_source()
    rustc_name = os.environ.get("RUSTC") or shutil.which("rustc")
    require(rustc_name is not None, "rustc is required; no Python decision oracle is accepted")
    # Preserve the rustc invocation name when it is a rustup proxy. Resolving
    # that symlink before execution changes argv[0] to rustup itself.
    rustc = Path(rustc_name).absolute()
    require(rustc.is_file(), "original Rust compiler does not exist")
    version = subprocess.check_output([str(rustc), "-vV"], text=True, timeout=30)
    require(version.splitlines()[0].split()[1] == "1.96.0", "original Rust version differs")
    sysroot = Path(subprocess.check_output(
        [str(rustc), "--print", "sysroot"], text=True, timeout=30).strip()).resolve(strict=True)
    libdir = Path(subprocess.check_output(
        [str(rustc), "--print", "target-libdir"], text=True, timeout=30).strip()).resolve(strict=True)
    compiler_paths = sorted({path.resolve(strict=True) for path in (
        rustc, sysroot / "bin/rustc", *libdir.glob("*.rlib"), *libdir.glob("*.so"),
        *(sysroot / "lib").glob("librustc_driver*"), *(sysroot / "lib").glob("*LLVM*"),
    )})
    require(len(compiler_paths) > 2, "Rust compiler and standard-library identity unavailable")
    bindings.update({str(path): file_digest(path) for path in compiler_paths})
    source, fragments = generated_source(sources)
    path = work / "original.rs"
    path.write_text(source)
    bindings[str(path)] = file_digest(path)
    bindings[str(ROOT / "codex-rs/rust-toolchain.toml")] = file_digest(
        ROOT / "codex-rs/rust-toolchain.toml")
    binaries, profiles = {}, {}
    for name, optimization, overflow in (("checked", "0", "yes"), ("optimized", "3", "no")):
        binary = work / ("original-" + name)
        command = [str(rustc), "--edition=2024", "-Awarnings", "-C", "opt-level=" + optimization,
                   "-C", "overflow-checks=" + overflow, str(path), "-o", str(binary)]
        result = subprocess.run(command, capture_output=True, timeout=180)
        (work / ("rustc-" + name + ".stdout")).write_bytes(result.stdout)
        (work / ("rustc-" + name + ".stderr")).write_bytes(result.stderr)
        require(result.returncode == 0,
                "frozen original recall compilation failed: " + name + ": " + result.stderr.decode())
        bindings[str(binary)] = file_digest(binary)
        binaries[name] = binary
        profiles[name] = dict(command=command, binary_sha256=bindings[str(binary)],
                              exit_code=result.returncode, compile_limit_seconds=180)
    require(all(file_digest(path) == sha for path, sha in bindings.items()),
            "original source, compiler or binary changed during compilation")
    report["original_compilation"] = dict(
        authority=manifest, selected_blocks=fragments, rustc=str(rustc), rustc_version=version,
        profiles=profiles, generated_source_sha256=digest(source.encode()), inputs=bindings,
        scope="Byte-identical original integer scoring, score validation, stable String identity "
              "comparator, source ordinals and complete sorted selection loop. Primitive input "
              "containers and binary framing are harness code. Full Unicode tokenization, "
              "eligibility, request validation and observation hashing are separately retained "
              "in the complete original typed recall fixture; this raw gate does not qualify them.",
    )
    return binaries


def evaluate(binaries, requests, work, report):
    unique = dict.fromkeys(requests)
    require(bool(unique), "empty original Memory recall corpus")
    inputs = b"".join(struct.pack("<Q", len(raw)) + raw for raw in unique)
    (work / "original-inputs.bin").write_bytes(inputs)
    require(set(binaries) == {"checked", "optimized"}, "original recall profiles differ")
    executions, observations = {}, {}
    for name, binary in binaries.items():
        result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=180)
        (work / ("original-" + name + ".stdout")).write_bytes(result.stdout)
        (work / ("original-" + name + ".stderr")).write_bytes(result.stderr)
        require(result.returncode == 0,
                "original recall execution failed: " + name + ": " + result.stderr.decode())
        observations[name] = result.stdout
        executions[name] = dict(command=[str(binary)], exit_code=result.returncode,
                                 output_sha256=digest(result.stdout), execution_limit_seconds=180)
    require(observations["checked"] == observations["optimized"],
            "original recall O0/O3 observations differ")
    observed = observations["checked"]
    outputs, at = {}, 0
    for raw in unique:
        require(at + 8 <= len(observed), "truncated original recall reply prefix")
        size, = struct.unpack_from("<Q", observed, at)
        at += 8
        require(112 <= size <= 368 and (size - 112) % 16 == 0
                and at + size <= len(observed), "invalid original recall reply extent")
        reply = observed[at:at + size]
        at += size
        header = struct.unpack_from("<14Q", reply)
        require(reply[:48] == raw[:48] and size == 112 + 16 * header[7]
                and header[7] <= header[3], "original recall reply identity differs")
        outputs[raw] = reply
    require(at == len(observed), "extra original recall observations")
    report["original_execution"] = dict(
        cases=len(unique), input_sha256=digest(inputs), output_sha256=digest(observed),
        original_sorted_selection_executed=True, profiles=executions,
        optimization_profiles_agree=True,
    )
    return outputs


def recheck_original(report):
    require(all(file_digest(path) == sha
                for path, sha in report["original_compilation"]["inputs"].items()),
            "original source, harness, compiler or executable changed during qualification")
