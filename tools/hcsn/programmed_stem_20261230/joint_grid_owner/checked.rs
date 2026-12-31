// The adapter checks the bytes while they are still local to the immutable learner.
// The selected target bytes are independently reconstructed from the pinned physical page.
struct Checked<'a, 'b>(&'a mut Learner<'b>);
impl CellUpdatePortV1 for Checked<'_, '_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        let result = self.0.propose(r)?;
        if let CellUpdateOutcomeV1::Candidate(p) = &result {
            let l = &self.0;
            if !independently_matches(l.h, l.next, &l.out, p)
                || p.changed_parameters != r.trainable_parameters
                || p.trainable_mask_digest != mask(&diff(l.h, &l.out))
                || p.dataset_digest != r.dataset_digest
                || r.dataset_bytes != l.next.raw.len() as u64
            {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        Ok(result)
    }
}
