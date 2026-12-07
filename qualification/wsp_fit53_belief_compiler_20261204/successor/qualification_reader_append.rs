
// Qualification-only reader appended to the exact selected policy module.
// No owner/admission/scorer/encoder/interval expression above this point changes.
/// Emit native network actions and source-law branches for one full internal DAG.
pub fn qualification_network_rows(
    program: &Program,
    public_json: &str,
    expected_public_sha256: &str,
    deadline: Instant,
) -> Result<Vec<Value>> {
    ensure!(matches!(program.candidate, Candidate::Network(_)), "network reader requires network program");
    ensure!(public_json.len() <= 16 * 1024 && sha(public_json.as_bytes()) == expected_public_sha256,
        "network reader public identity");
    let public: Public = serde_json::from_str(public_json).context("public schema")?;
    let (nodes, _) = nodes(program, public.clone(), deadline, b49::MAX_WORLD_STATES,
        true, AuditRetention::Omit)?;
    nodes.into_iter().enumerate().map(|(index, node)| {
        let key = b49::full_key(&node.state)?;
        let mask = legal(&public, &node.state);
        let mut branches = Vec::new();
        for (action, edges) in node.edges.iter().enumerate() {
            for edge in edges {
                branches.push(json!({"action":action+1,"next_native_state_index":edge.next,
                    "normalized_probability_f64_le_hex":words(&[edge.mass.lo,edge.mass.hi]),
                    "fee_f64_le_hex":words(&[edge.fee])}));
            }
        }
        Ok(json!({"state":node.state,"native_state_index":index,
            "state_key_hex":hex(&key),"state_sha256":sha(&key),"legal":mask,
            "baseline_scores_f64_le_hex":words(&node.before_scores),
            "candidate_scores_f64_le_hex":words(&node.after_scores),
            "baseline_action":node.before_action,"candidate_action":node.after_action,
            "verifier_endpoint_f64_le_hex":words(&[node.endpoint_band.lo,node.endpoint_band.hi]),
            "branches":branches}))
    }).collect()
}
