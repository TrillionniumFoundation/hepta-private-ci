// Optional only for deployments defining the V1 portfolio price as tokens.
// Never infer how a signed monetary or composite cost is to be converted.
fn verify_token_price(
    selected:&PromptCandidate, binding:&PromptRealizationBindingV2,
) -> Result<(), &'static str> {
    if selected.cost==0 || selected.cost!=u64::from(binding.token_cost) {
        return Err("V1 cost differs from registered token units");
    }
    Ok(())
}
