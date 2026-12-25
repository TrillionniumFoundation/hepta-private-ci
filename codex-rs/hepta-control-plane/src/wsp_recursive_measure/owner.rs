//! Host-owned registry/ledger mapping. Price registration does not apply cost.
use super::binding::put_digest;
use super::binding::require_digest;
use super::types::PreparedRecursiveMeasureV1;
use super::types::RecursiveHiaTargetV1;
use super::types::RecursiveMeasureErrorV1;
use crate::WeightPriceRegistration;
use crate::wsp_pricing::pricing_bytes;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredRecursiveContextV1 {
    pub binding_digest: Digest32,
    pub owner_id: StableId,
    pub registered_profile_digest: Digest32,
    pub ledger_observation_digest: Digest32,
    pub source_receipt_digest: Digest32,
    pub pricing: Vec<WeightPriceRegistration>,
    pub hia_target: Option<RecursiveHiaTargetV1>,
}

/// Host-owned source of already authenticated registry/ledger records.
/// Deserializing an agent's JSON is not an implementation of this capability.
pub trait RecursiveMeasureContextSourceV1 {
    fn read_registered_context(
        &self,
        binding_digest: Digest32,
    ) -> Result<Option<RegisteredRecursiveContextV1>, RecursiveMeasureErrorV1>;
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResolvedRecursiveContextV1 {
    pub(super) binding_digest: Digest32,
    pub(super) receipt_digest: Digest32,
    pub(super) conditional_prices: bool,
}
impl ResolvedRecursiveContextV1 {
    pub const fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub const fn receipt_digest(&self) -> Digest32 {
        self.receipt_digest
    }
    pub const fn conditional_prices(&self) -> bool {
        self.conditional_prices
    }
}

/// Mapping check of registered prices. It computes no net utility and never
/// recharges accounts already included in events or terminal values.
pub fn resolve_recursive_measure_context_v1(
    prepared: &PreparedRecursiveMeasureV1,
    source: &dyn RecursiveMeasureContextSourceV1,
) -> Result<ResolvedRecursiveContextV1, RecursiveMeasureErrorV1> {
    let record = source
        .read_registered_context(prepared.binding_digest)?
        .ok_or(RecursiveMeasureErrorV1::UnknownOwner)?;
    let spec = &prepared.spec;
    if record.owner_id != spec.context.owner_id
        || record.registered_profile_digest != spec.context.registered_profile_digest
    {
        return Err(RecursiveMeasureErrorV1::UnknownOwner);
    }
    if record.binding_digest != prepared.binding_digest
        || record.ledger_observation_digest != spec.costs.ledger_digest
    {
        return Err(RecursiveMeasureErrorV1::BindingMismatch);
    }
    if record.hia_target != spec.context.hia_target {
        return Err(RecursiveMeasureErrorV1::UnknownHiaOwner);
    }
    require_digest(record.source_receipt_digest, "owner source receipt")?;
    let expected_pricing = spec
        .costs
        .pricing_digest
        .ok_or(RecursiveMeasureErrorV1::UnknownPricing)?;
    let price_bytes = pricing_bytes(Some(&record.pricing))
        .map_err(|_| RecursiveMeasureErrorV1::UnknownPricing)?;
    let price_digest = Digest32::of_bytes(&price_bytes);
    if price_digest != expected_pricing || record.pricing.len() != spec.costs.accounts.len() {
        return Err(RecursiveMeasureErrorV1::UnknownPricing);
    }
    for (account, price) in spec.costs.accounts.iter().zip(&record.pricing) {
        if account.accounting_id != price.accounting_id
            || account.owner_id != price.owner_id
            || account.utility_axis != price.utility_axis
            || account.physical_unit != price.physical_unit
            || price.utility_source_unit != spec.context.source_unit
        {
            return Err(RecursiveMeasureErrorV1::UnknownPricing);
        }
    }
    let conditional_prices = record.pricing.iter().any(|price| {
        matches!(
            &price.authority,
            crate::WeightPriceAuthority::DeclaredScenario { .. }
        )
    });
    let mut bytes = b"hepta.wsp.recursive-context.v1\0".to_vec();
    put_digest(&mut bytes, prepared.binding_digest);
    put_digest(&mut bytes, record.source_receipt_digest);
    put_digest(&mut bytes, record.ledger_observation_digest);
    put_digest(&mut bytes, price_digest);
    bytes.push(u8::from(conditional_prices));
    Ok(ResolvedRecursiveContextV1 {
        binding_digest: prepared.binding_digest,
        receipt_digest: Digest32::of_bytes(&bytes),
        conditional_prices,
    })
}
