// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Read-only complete-state audit for the independently fixed reference law.

use super::*;

pub(super) fn reference_graph_sha256(nodes: &[Node]) -> Result<String> {
    let mut hash = Sha256::new();
    hash.update(b"hepta.fit53.reference-law-full-state-graph.v1\0");
    for (index, node) in nodes.iter().enumerate() {
        let key = b49::full_key(&node.state)?;
        hash.update((index as u64).to_le_bytes());
        hash.update((key.len() as u64).to_le_bytes());
        hash.update(key);
        hash.update(node.endpoint_band.lo.to_le_bytes());
        hash.update(node.endpoint_band.hi.to_le_bytes());
        for (action, edges) in node.edges.iter().enumerate() {
            hash.update((action as u64 + 1).to_le_bytes());
            hash.update((edges.len() as u64).to_le_bytes());
            for edge in edges {
                hash.update((edge.next as u64).to_le_bytes());
                hash.update(edge.mass.lo.to_le_bytes());
                hash.update(edge.mass.hi.to_le_bytes());
                hash.update(edge.fee.to_le_bytes());
            }
        }
    }
    Ok(hex(&hash.finalize()))
}

/// General full-policy difference; no source-law terminal-permutation shortcut.
pub fn compare_reference(
    program: &Program,
    reference: &ReferenceLaw,
    worlds: &[(String, String)],
    edit_cost: f64,
    minimum_gain: f64,
    deadline: Instant,
) -> Result<Value> {
    ensure!(
        matches!(program.candidate, Candidate::Network(_)),
        "reference network scope"
    );
    compare_law(
        program,
        worlds,
        edit_cost,
        minimum_gain,
        deadline,
        true,
        Some(reference),
    )
}

/// Inspect the actual causal states, policy score words, environment endpoint
/// bands and branches. Input never contains a graph, hidden vector or verdict.
pub fn replay_reference_network(
    program: &Program,
    reference: &ReferenceLaw,
    public_json: &str,
    expected_public_sha256: &str,
    deadline: Instant,
) -> Result<Value> {
    ensure!(
        public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == expected_public_sha256,
        "reference audit public identity"
    );
    let public: Public = serde_json::from_str(public_json).context("reference public schema")?;
    let (nodes, law) = nodes(
        program,
        public.clone(),
        deadline,
        b49::MAX_WORLD_STATES,
        true,
        Some(reference),
        AuditRetention::Omit,
    )?;
    let graph_sha = reference_graph_sha256(&nodes)?;
    let mut feature_engine = Engine::new(program.model.clone(), public.clone(), deadline)?;
    let rows: Result<Vec<_>> = nodes
        .into_iter()
        .enumerate()
        .map(|(index, node)| {
            let encoded = feature_engine.encode_prediction(&node.state)?;
            ensure!(
                same_words(&scores(&encoded), &node.before_scores),
                "feature export score words must equal existing native node scores"
            );
            let key = b49::full_key(&node.state)?;
            let mut branches = Vec::new();
            for (action, edges) in node.edges.iter().enumerate() {
                for edge in edges {
                    branches.push(
                        json!({"action":action+1,"next_native_state_index":edge.next,
					"normalized_probability_f64_le_hex":words(&[edge.mass.lo,edge.mass.hi]),
					"fee_f64_le_hex":words(&[edge.fee])}),
                    );
                }
            }
            Ok(json!({"state":node.state,"native_state_index":index,
			"state_key_hex":hex(&key),"state_sha256":sha(&key),"legal":legal(&public,&node.state),
			"baseline_scores_f64_le_hex":words(&node.before_scores),
			"candidate_scores_f64_le_hex":words(&node.after_scores),
			"baseline_action":node.before_action,"candidate_action":node.after_action,
			"baseline_policy_endpoint_f64_le_hex":words(&[node.endpoint]),
			"reference_endpoint_f64_le_hex":words(&[node.endpoint_band.lo,node.endpoint_band.hi]),
			"branches":branches,
			"feature_public_f64_le_hex":words(&encoded.public_features),
			"feature_mass_f64_le_hex":words(&encoded.mass),
			"feature_bank_f64_le_hex":words(&encoded.bank),
			"feature_hidden_f64_le_hex":words(&encoded.hidden),
			"feature_out_f64_le_hex":words(&encoded.out),
			"feature_scores_bit_identical_to_native_node":true}))
        })
        .collect();
    Ok(
        json!({"world_id":public.id,"public_sha256":expected_public_sha256,
		"environment_graph_sha256":graph_sha,"evaluated_law":law,"rows":rows?}),
    )
}
