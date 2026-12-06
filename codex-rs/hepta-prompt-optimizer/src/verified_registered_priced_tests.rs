use super::*;

fn rehash_prices(priced: &mut PricedPromptCandidatesV1) {
    for row in &mut priced.rows {
        let pricing = &row.pricing;
        row.pricing.receipt_digest = crate::canonical::digest_pricing_receipt(
            &pricing.factor_id,
            pricing.state_digest,
            pricing.expected_utility_q32,
            pricing.downside_q32,
            pricing.token_cost,
            pricing.latency_cost_micros,
            pricing.interference_ppm,
            &pricing.confidence_interval,
            priced.pricing_policy_digest,
            row.binding.binding_digest,
        );
    }
    priced.pricing_set_digest =
        crate::canonical::digest_pricing_set(&priced.rows, priced.pricing_policy_digest);
}

#[test]
fn public_priced_rows_must_still_match_the_sealed_enumeration() {
    // V3 exposes only sealed priced values. Restore the original raw-row
    // invariant cases at the existing private V2 validator, without adding a
    // public constructor that could mint authenticated pricing from raw rows.
    let priced = priced();
    validate_priced(&priced).expect("unchanged internally consistent priced table");
    for tamper in [
        "row-binding",
        "row-factor",
        "row-token",
        "row-utility",
        "row-order",
        "row-missing",
        "row-extra",
        "row-digest",
        "set-digest",
    ] {
        let mut altered = priced.clone();
        match tamper {
            "row-binding" => {
                altered.rows[0].binding.realization.token_cost += 1;
                altered.rows[0].binding.binding_digest =
                    altered.rows[0].binding.realization.digest();
            }
            "row-factor" => {
                altered.rows[0].pricing.factor_id = priced.rows[1].binding.factor_id.clone()
            }
            "row-token" => altered.rows[0].pricing.token_cost += 1,
            "row-utility" => altered.rows[0].net_utility_q32 = FixedQ32::from_raw(999),
            "row-order" => altered.rows.reverse(),
            "row-missing" => {
                altered.rows.pop();
            }
            "row-extra" => altered.rows.push(altered.rows[0].clone()),
            "row-digest" => altered.rows[0].pricing.receipt_digest = digest("other price receipt"),
            "set-digest" => altered.pricing_set_digest = digest("other price set"),
            _ => unreachable!(),
        }
        if !matches!(tamper, "row-digest" | "set-digest") {
            rehash_prices(&mut altered);
        }
        assert!(validate_priced(&altered).is_err(), "table tamper: {tamper}");
    }
}
