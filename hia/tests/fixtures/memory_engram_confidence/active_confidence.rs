fn active_confidence(active_nodes: &[ActiveEngramNodeV1]) -> Result<ProbabilityQ32, EngramErrorV1> {
    if active_nodes.is_empty() {
        return Ok(ProbabilityQ32::ZERO);
    }
    let mut activation_total = 0_u128;
    let mut weighted_confidence = 0_u128;
    for node in active_nodes {
        let activation =
            u128::try_from(node.activation.raw()).map_err(|_| EngramErrorV1::Arithmetic)?;
        activation_total = activation_total
            .checked_add(activation)
            .ok_or(EngramErrorV1::Arithmetic)?;
        weighted_confidence = weighted_confidence
            .checked_add(
                activation
                    .checked_mul(u128::from(node.confidence.raw()))
                    .ok_or(EngramErrorV1::Arithmetic)?,
            )
            .ok_or(EngramErrorV1::Arithmetic)?;
    }
    if activation_total == 0 {
        return Err(EngramErrorV1::Arithmetic);
    }
    let raw = weighted_confidence / activation_total;
    ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(|_| EngramErrorV1::Arithmetic)
}
