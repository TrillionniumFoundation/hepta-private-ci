fn validate_count(kind: &'static str, actual: usize, maximum: usize) -> Result<(), ObjectiveError> {
    if actual > maximum {
        return Err(ObjectiveError::InvalidBound {
            kind,
            maximum,
            actual,
        });
    }
    Ok(())
}

