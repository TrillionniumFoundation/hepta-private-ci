//! Independent numeric reconstruction from committed observations; no metric labels as input.
use crate::journal::{Journal, Spec};
use crate::*;
use codex_hepta_neuron::{CellStateOwnerV1, canonical_cell_step_request_digest_v1};
use codex_hepta_types::{CellRoleMetricKindV1 as K, CellRoleMetricReceiptV1 as Claim};
use serde_json::Value;

pub fn measured(j: &Journal, s: &Spec, c: &Control, rows: &[Case], claim: &Claim) -> bool {
    let mut hits = 0i64;
    let mut abstain = 0i64;
    let mut propensity = 0i64;
    let d = &s.definition;
    let mut last = None;
    let mut transcript = vec![];
    for (k, &row) in rows.iter().enumerate() {
        // Compute the gate address arithmetically. This verifier never calls the detector.
        let x = row.basis(row.clash(), row.direct_key());
        let op = journal::input(s, k, &x);
        let key = canonical_cell_step_request_digest_v1(d, &op).unwrap();
        let Ok(Some(r)) = j.lookup(&s.scope, &op.operation_id, key) else {
            return false;
        };
        let y = d
            .candidates
            .iter()
            .position(|u| u.candidate_id == r.selected_candidate)
            .unwrap();
        let expect = head::decision(row.oracle(c));
        let p = r
            .policy
            .iter()
            .find(|v| v.candidate_id == r.selected_candidate)
            .unwrap();
        if !p.allowed || r.authority.grants_any() || r.deadline_exceeded {
            return false;
        }
        hits += i64::from(y == expect);
        abstain += i64::from(y == 2);
        propensity += i64::from(p.probability_ppm);
        let stamp = d
            .role_evidence_digest(j, &op, hash(&[y as u8, expect as u8]))
            .unwrap();
        transcript.extend_from_slice(stamp.as_array());
        last = Some(op);
    }
    let n = rows.len() as i64;
    let artifact = hash(&transcript);
    if n != 12
        || d.check_role_metrics(j, &last.unwrap(), artifact, claim)
            .is_err()
    {
        return false;
    }
    claim.metrics.iter().all(|m| {
        let actual = match m.kind {
            K::DecisionRegret => (n - hits) * (1i64 << 32) / n,
            K::DecisionPropensity => propensity / n,
            K::DecisionCoverage => 1_000_000 * (n - abstain) / n,
            K::DecisionAbstention => 1_000_000 * abstain / n,
            K::DecisionTaskSuccess => 1_000_000 * hits / n,
            _ => return false,
        };
        m.sample_count == n as u64
            && m.value == actual
            && m.observation_digest == Digest32::of_parts(&[artifact.as_array(), &[m.kind.tag()]])
    })
}
pub fn integrate(prev: &mut Option<[i128; 5]>, x: &[i64]) -> String {
    let point = std::array::from_fn(|j| {
        let term = i128::from(x[j]) << 37;
        prev.map_or(term, |p| (p[j] + 1_000_000 * term) / 1_000_001)
    });
    *prev = Some(point);
    let b: Vec<u8> = point.iter().flat_map(|v| v.to_le_bytes()).collect();
    hash(&b).to_string()
}
// Bind content and committed state, excluding variable latency. This is a deterministic
// cache comparison against trusted inputs. No certificate carries publication authority.
pub fn seal(ingress: Digest32, detector: Digest32, steps: &[Value], cold: bool) -> String {
    let mut root = Digest32::of_parts(&[b"HGO1", ingress.as_array(), detector.as_array()]);
    for step in steps {
        root = Digest32::of_parts(&[root.as_array(), &serde_json::to_vec(step).unwrap()]);
    }
    let mut bytes = b"HGO1".to_vec();
    bytes.extend_from_slice(ingress.as_array());
    bytes.extend_from_slice(root.as_array());
    assert_eq!(bytes.len(), 68);
    let check = |v: &[u8]| v == bytes;
    let name = "witness.bin";
    if !cold {
        use std::io::Write;
        let mut f = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(name)
            .unwrap();
        f.write_all(&bytes).unwrap();
        f.sync_all().unwrap();
    }
    let data = std::fs::read(name).unwrap();
    assert!(check(&data));
    for bit in 0..data.len() * 8 {
        let mut x = data.clone();
        x[bit >> 3] ^= 1 << (bit & 7);
        assert!(!check(&x));
    }
    hash(&data).to_string()
}
