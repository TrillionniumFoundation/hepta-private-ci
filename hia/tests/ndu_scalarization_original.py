"""Compile verbatim retained NDU scalarization and real checked fixed-point arithmetic."""

import hashlib
import os
from pathlib import Path
import subprocess

from ndu_pareto_original import ROOT, frozen_sources, require, sha

HARNESS = r'''
extern crate self as codex_hepta_types;
use std::collections::BTreeMap;
use std::io::{Read, Write};
mod primitive {
__PRIMITIVE__
}
pub use primitive::FixedQ32;
type StableId = usize;
#[derive(Clone, Copy)]
enum AxisDirection { Maximize, Minimize }
#[derive(Clone, Eq, Ord, PartialEq, PartialOrd)]
struct AxisValue { axis: StableId, value: FixedQ32 }
struct CandidateUtility {
    candidate_id: StableId,
    utility: Vec<AxisValue>,
    scalar_score: Option<FixedQ32>,
}
struct UtilityProfile { dimensions: Vec<(StableId, AxisDirection)> }
struct ScalarizationProfile { weights: Vec<AxisValue> }
enum EvaluationDisposition { ScalarizedRecommendation, ScalarizationTieRequiresSlowPath }
#[derive(Debug)]
enum NduError {
    Arithmetic, IncompleteScalarization, InvalidWeight(String),
    DuplicateAxis(String), MissingAxis { candidate: String, axis: String },
}
mod arithmetic {
__ARITHMETIC__
}
use arithmetic::mul_q32_ties_even;
__NORMALIZE__
__SCORING__
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
}
fn append(raw: &mut Vec<u8>, value: u64) { raw.extend_from_slice(&value.to_le_bytes()); }
fn evaluate(raw: &[u8]) -> Vec<u8> {
    assert_eq!(word(raw, 0), 1);
    let n = word(raw, 1) as usize;
    let d = word(raw, 2) as usize;
    assert!(n <= 128 && (1..=8).contains(&d));
    assert_eq!(raw.len(), 24 + 24 * d + 16 * n * d);
    let profile = UtilityProfile { dimensions: (0..d).map(|a| {
        let direction = word(raw, 3 + a * 3);
        assert!(direction <= 1);
        (a, if direction == 0 { AxisDirection::Maximize } else { AxisDirection::Minimize })
    }).collect() };
    // Missing projected weights correspond to distinct out-of-profile IDs.
    // Keep the original vector length gate satisfied before the original lookup.
    let scalarization = ScalarizationProfile { weights: (0..d).map(|a| {
        let present = word(raw, 4 + a * 3);
        let value = word(raw, 5 + a * 3);
        assert!(present <= 1 && (present == 1 || value == 0));
        AxisValue { axis: if present == 1 { a } else { d + a },
                    value: FixedQ32::from_raw(value as i64) }
    }).collect() };
    let mut frontier: Vec<_> = (0..n).map(|i| CandidateUtility {
        candidate_id: i, scalar_score: None,
        utility: (0..d).filter_map(|a| {
            let at = 3 + d * 3 + (i * d + a) * 2;
            let present = word(raw, at);
            let value = word(raw, at + 1);
            assert!(present <= 1 && (present == 1 || value == 0));
            (present == 1).then_some(AxisValue { axis: a, value: FixedQ32::from_raw(value as i64) })
        }).collect()
    }).collect();
    let result = score_frontier(&mut frontier, &profile, scalarization);
    let completed = frontier.iter().take_while(|row| row.scalar_score.is_some()).count();
    let (status, error_candidate, error_axis, disposition, winner) = match result {
        Ok((kind, winner)) => (0, 0, 0,
            match kind { EvaluationDisposition::ScalarizedRecommendation => 1,
                EvaluationDisposition::ScalarizationTieRequiresSlowPath => 2 },
            winner.map_or(0, |i| i + 1)),
        Err(NduError::IncompleteScalarization) => (1, 0, 0, 0, 0),
        Err(NduError::InvalidWeight(axis)) => (2, 0, axis.parse::<usize>().unwrap() + 1, 0, 0),
        Err(NduError::MissingAxis { candidate, axis }) => (4,
            candidate.parse::<usize>().unwrap() + 1, axis.parse::<usize>().unwrap() + 1, 0, 0),
        Err(NduError::Arithmetic) => (5, 0, 0, 0, 0),
        Err(NduError::DuplicateAxis(axis)) => panic!("canonical frame has duplicate axis: {axis}"),
    };
    let mut output = Vec::new();
    for value in [status, completed, error_candidate, error_axis, disposition, winner] {
        append(&mut output, value as u64);
    }
    for row in frontier {
        append(&mut output, row.scalar_score.map_or(0, FixedQ32::raw) as u64);
    }
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut output = Vec::new();
    let mut at = 0;
    while at < input.len() {
        let size = u64::from_le_bytes(input[at..at + 8].try_into().unwrap()) as usize;
        at += 8;
        let result = evaluate(&input[at..at + size]);
        at += size;
        append(&mut output, result.len() as u64);
        output.extend_from_slice(&result);
    }
    assert_eq!(at, input.len());
    std::io::stdout().write_all(&output).unwrap();
}
'''


def build_original(work, report):
    manifest, sources, inputs = frozen_sources()
    scoring = sources["scoring.rs.txt"]
    scoring = scoring[scoring.index("fn axis_value("):]
    evaluator = sources["evaluator.rs.txt"]
    start = evaluator.index("pub(crate) fn normalize_axis_values(")
    normalize = evaluator[start:evaluator.index("\n}", start) + 2]
    require("values.sort();" in normalize and "DuplicateAxis" in normalize,
            "retained original normalizer changed")
    selected = {"SCORING": scoring, "NORMALIZE": normalize,
                "PRIMITIVE": sources["types_fixed.rs.txt"],
                "ARITHMETIC": sources["fixed.rs.txt"]}
    rendered = HARNESS
    for key, content in selected.items():
        rendered = rendered.replace("__" + key + "__", content)
    work.mkdir(parents=True, exist_ok=False)
    source, binary = work / "original.rs", work / "original"
    source.write_text(rendered)
    command = [os.environ.get("RUSTC", "rustc"), "--edition=2024",
               "-C", "overflow-checks=yes", str(source), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original NDU scalarization did not compile")
    inputs.update({str(path): sha(path) for path in (source, binary, Path(__file__).resolve())})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs), "command": command,
        "function_sha256": {key: hashlib.sha256(value.encode()).hexdigest()
                            for key, value in selected.items()},
        "harness_sha256": sha(source), "binary_sha256": sha(binary),
        "scope": "Verbatim original scalarization, axis lookup and normalization; complete original real FixedQ32 and ties-even arithmetic. Ordinal identifier/data wrappers. Public policy and receipt compatibility require the separate typed consumer.",
    }
    return binary, inputs
