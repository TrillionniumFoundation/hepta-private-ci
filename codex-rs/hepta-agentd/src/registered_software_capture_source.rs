//! Revalidate the exact original prospective Memory and Observer source bundle.
use super::*;

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) async fn require_current_prospective_capture(
        &self,
        receipt: &RegisteredSoftwareOutcomeReceiptV1,
        capture: &[u8],
    ) -> SemanticPredictionResultV1<()> {
        let expected = receipt
            .feedback_memory
            .as_ref()
            .ok_or("UNKNOWN has no original finalized feedback")?;
        let (current, sources) = self
            .memory
            .read_memory_citation_bundle(&self.access, &expected.id.memory_id)
            .await?;
        if current != *expected || sources.len() != 4 || sources[3].content != capture {
            return Err("original prospective Memory capture changed or was withdrawn".into());
        }
        let index: serde_json::Value = serde_json::from_str(&current.content)?;
        for (name, source) in [
            "semantic_source_sha256",
            "outcome_source_sha256",
            "signed_source_sha256",
        ]
        .into_iter()
        .zip(&sources)
        {
            if index[name] != Digest32::of_bytes(&source.content).to_string() {
                return Err("original current prospective citation digest differs".into());
            }
        }
        let signed: serde_json::Value = serde_json::from_slice(&sources[2].content)?;
        let relation = &signed["relation"];
        let citations = serde_json::to_value(vec![
            current.citations[0].clone(),
            current.citations[1].clone(),
            current.citations[3].clone(),
        ])?;
        if relation["memory_citations"] != citations
            || Digest32::of_bytes(&serde_json::to_vec(relation)?).to_string()
                != index["relation_sha256"]
            || relation["controller_source"]
                != "explicit-prospective-randomized-registered-behavior"
        {
            return Err("original Observer source relation changed".into());
        }
        Ok(())
    }
}
