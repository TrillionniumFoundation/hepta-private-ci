"""Build the unchanged original rank function without current owner dependencies."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/cognitive_retrieval_rank"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_sources():
    manifest = json.loads((FIXTURES / "original.json").read_bytes())
    sources, inputs = {}, {}
    for row in manifest["files"]:
        path = FIXTURES / row["fixture"]
        raw = path.read_bytes()
        identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(identity == row["git_blob"], "frozen original blob changed: " + row["path"])
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    inputs[str(FIXTURES / "original.json")] = sha(FIXTURES / "original.json")
    return sources, manifest, inputs


def declaration(source, marker):
    begin = source.index(marker)
    body = source.index("{", begin)
    depth, end = 1, body + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[begin:end]


HARNESS = r"""
fn read_word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
}
fn append(output: &mut Vec<u8>, word: u64) {
    output.extend_from_slice(&word.to_le_bytes());
}
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let channels = [
        RetrievalChannel::MemoryFts, RetrievalChannel::EntityFts,
        RetrievalChannel::GraphOneHop, RetrievalChannel::Recency,
        RetrievalChannel::Causal, RetrievalChannel::Procedural,
        RetrievalChannel::ContradictionSupport,
    ];
    let mut ranked = BTreeMap::new();
    let mut position = 9;
    for (index, channel) in channels.iter().enumerate() {
        let count = read_word(raw, 2 + index) as usize;
        let keys = (0..count).map(|offset| MemoryKey {
            memory_id: format!("{:020}", read_word(raw, position + offset)),
            revision: 1,
        }).collect::<Vec<_>>();
        add_rrf_channel(&mut ranked, &keys, *channel);
        position += count;
    }
    __ORIGINAL_SORT__
    let mut output = Vec::new();
    append(&mut output, 1);
    append(&mut output, ranked.len() as u64);
    for (key, aggregate) in ranked {
        append(&mut output, key.memory_id.parse().unwrap());
        append(&mut output, aggregate.score);
        let mask = aggregate.channels.iter().fold(0, |mask, channel| mask | (1_u64 << (*channel as u32)));
        append(&mut output, mask);
        for channel in channels {
            append(&mut output, u64::from(aggregate.ranks.get(&channel).copied().unwrap_or(0)));
        }
    }
    output
}
fn main() {
    use std::io::{Read, Write};
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut position = 0;
    let mut output = Vec::new();
    while position < input.len() {
        let length = u64::from_le_bytes(input[position..position + 8].try_into().unwrap()) as usize;
        position += 8;
        let result = evaluate(&input[position..position + length]);
        append(&mut output, result.len() as u64);
        output.extend_from_slice(&result);
        position += length;
    }
    std::io::stdout().write_all(&output).unwrap();
}
"""


def build_original(work, report):
    sources, manifest, inputs = frozen_sources()
    owner = sources["cognitive_retrieval.rs"]
    observation = sources["cognitive_retrieval_observation.rs"]
    constants = []
    for name in ("MAX_RETRIEVAL_CHANNEL_CANDIDATES", "RRF_K", "RRF_SCALE"):
        match = re.search(r"(?:pub )?const " + name + r":[^\n]+;", owner)
        require(match is not None, "original constant is absent: " + name)
        constants.append(match.group())
    channel = declaration(owner, "pub enum RetrievalChannel {")
    key = declaration(owner, "struct MemoryKey {")
    aggregate = declaration(owner, "struct AggregatedRank {")
    function = declaration(owner, "fn add_rrf_channel(")
    first = observation.index("        let mut ranked = ranked.into_iter()")
    last = observation.index("        Ok(GeneratedRetrieval", first)
    sort = observation[first:last]
    code = "\n".join([
        "use std::collections::{BTreeMap, BTreeSet};",
        *constants,
        "#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]", channel,
        "#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]", key,
        "#[derive(Default)]", aggregate, function,
        HARNESS.replace("__ORIGINAL_SORT__", sort),
    ])
    work.mkdir(parents=True, exist_ok=False)
    source, binary = work / "original.rs", work / "original"
    source.write_text(code)
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes",
               str(source), "-o", str(binary)]
    completed = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(completed.stdout)
    (work / "compile.stderr").write_bytes(completed.stderr)
    require(completed.returncode == 0, "original Rust oracle compilation failed")
    report["original"] = {
        "source_authority": manifest, "fixture_inputs": inputs,
        "harness_sha256": sha(source), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "command": command, "exit_code": completed.returncode,
    }
    return binary, inputs
