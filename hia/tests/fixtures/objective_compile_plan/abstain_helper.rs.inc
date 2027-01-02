fn abstain_id() -> Result<StableId, ObjectiveError> {
    StableId::new("abstain").map_err(|_| ObjectiveError::Arithmetic)
}

