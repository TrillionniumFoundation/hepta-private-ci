//! Distinct score units for two actions on the same externally priced task.
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::AgentdTerminalPairV1;
use super::Digest32;
use super::Error;
use super::INVALID;
use super::TerminalCellProfileV1;

const CENTER: i64 = 1 << 31;
const STEP: i64 = 1 << 20;

impl AgentdTerminalPairV1 {
    /// Opt in on the frozen request. The host must supply independent prices.
    #[must_use]
    pub fn priced_model_profile() -> Digest32 {
        Digest32::of_bytes(b"paired-pinned-heads-centered-net-strict-win-v1")
    }

    /// Bind the training examples and both fresh observations to the same scale.
    #[must_use]
    pub fn priced_unit() -> Digest32 {
        Digest32::of_bytes(b"paired-read-net-centered-div-4096-v1")
    }

    /// Encode a realized read advantage, including the read fee. This is
    /// defined only when the observer knows both counterfactual returns.
    pub fn priced_score(action: &StableId, net: i64) -> Result<FixedQ32, Error> {
        if !(-1088..=960).contains(&net) {
            return Err(INVALID);
        }
        let sign = match action.as_str() {
            "read" => 1,
            "abstain" => -1,
            _ => return Err(INVALID),
        };
        Ok(FixedQ32::from_raw(CENTER + sign * STEP * net))
    }

    pub(super) fn check_scale(
        profile: &TerminalCellProfileV1,
        rule: Digest32,
    ) -> Result<(), Error> {
        let priced = rule == Self::priced_model_profile();
        if priced != (profile.unit_profile_digest == Self::priced_unit()) {
            return Err(INVALID);
        }
        if priced {
            let ids = &profile.action_ids;
            if ids.len() != 2
                || !ids.iter().any(|id| id.as_str() == "read")
                || !ids.iter().any(|id| id.as_str() == "abstain")
            {
                return Err(INVALID);
            }
        }
        Ok(())
    }

    fn decode_price(action: &StableId, value: FixedQ32) -> Result<i64, Error> {
        let excess = value.raw().checked_sub(CENTER).ok_or(INVALID)?;
        let steps = excess / STEP;
        let net = if action.as_str() == "read" {
            steps
        } else {
            -steps
        };
        if Self::priced_score(action, net)? != value {
            return Err(INVALID);
        }
        Ok(net)
    }

    pub(super) fn check_scores(
        unit: Digest32,
        proposed: (&StableId, FixedQ32),
        baseline: (&StableId, FixedQ32),
    ) -> Result<(), Error> {
        if unit == Self::priced_unit() {
            if Self::decode_price(proposed.0, proposed.1)?
                != Self::decode_price(baseline.0, baseline.1)?
            {
                return Err(INVALID);
            }
        } else if [proposed.1, baseline.1]
            .iter()
            .any(|v| *v != FixedQ32::ZERO && *v != FixedQ32::ONE)
        {
            return Err(INVALID);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use codex_hepta_types::Generation;

    use super::AgentdTerminalPairV1 as Pair;
    use super::Digest32;
    use super::FixedQ32;
    use super::StableId;
    use super::TerminalCellProfileV1;

    fn id(name: &str) -> StableId {
        StableId::new(name).expect("test action")
    }

    #[test]
    fn price_scale_is_bound_to_the_two_action_model() {
        let mut spec = TerminalCellProfileV1 {
            artifact_id: id("example.fit"),
            producer_id: id("owner"),
            generation: Generation::new(1).expect("generation"),
            sensor_id: id("sensor"),
            objective_digest: Digest32::of_bytes(b"utility"),
            run_snapshot_digest: Digest32::of_bytes(b"run"),
            unit_profile_digest: Pair::priced_unit(),
            action_ids: vec![id("read"), id("abstain")],
            minimum_samples_per_action: 1,
        };
        let priced = Pair::priced_model_profile();
        let exact = Pair::model_evaluation_profile();
        Pair::check_scale(&spec, priced).expect("priced");
        assert!(Pair::check_scale(&spec, exact).is_err());
        spec.action_ids.reverse();
        Pair::check_scale(&spec, priced).expect("order independent");
        spec.action_ids[0] = id("read");
        assert!(Pair::check_scale(&spec, priced).is_err());
        spec.action_ids[0] = id("abstain");
        spec.action_ids.push(id("other"));
        assert!(Pair::check_scale(&spec, priced).is_err());
        spec.unit_profile_digest = Digest32::of_bytes(b"capture.units");
        assert!(Pair::check_scale(&spec, priced).is_err());
        Pair::check_scale(&spec, exact).expect("ordinary");
    }

    #[test]
    fn every_net_amount_round_trips_for_either_order_and_same_action() {
        let read = id("read");
        let skip = id("abstain");
        let unit = Pair::priced_unit();
        for net in -1088..=960 {
            let left = Pair::priced_score(&read, net).expect("read");
            let right = Pair::priced_score(&skip, net).expect("skip");
            assert_eq!(left.raw() + right.raw(), FixedQ32::ONE.raw());
            assert_eq!(left.cmp(&right), net.cmp(&0));
            for p in [(&read, left), (&skip, right)] {
                for q in [(&read, left), (&skip, right)] {
                    Pair::check_scores(unit, p, q).expect("same task");
                    let shifted = FixedQ32::from_raw(q.1.raw() + 1);
                    assert!(Pair::check_scores(unit, p, (q.0, shifted)).is_err());
                    let other =
                        Pair::priced_score(q.0, if net == 0 { 1 } else { 0 }).expect("other");
                    assert!(Pair::check_scores(unit, p, (q.0, other)).is_err());
                }
            }
        }
    }

    #[test]
    fn reject_wrong_units_extreme_integers_and_unknown_actions() {
        let read = id("read");
        let skip = id("abstain");
        let unit = Pair::priced_unit();
        let binary = Digest32::of_bytes(b"capture.units");
        let paid = Pair::priced_score(&read, 63).expect("price");
        for n in [i64::MIN, -1089, 961, i64::MAX] {
            assert!(Pair::priced_score(&read, n).is_err());
            assert!(Pair::priced_score(&skip, n).is_err());
        }
        for v in [i64::MIN, -1, 0, FixedQ32::ONE.raw(), i64::MAX] {
            let x = FixedQ32::from_raw(v);
            assert!(Pair::check_scores(unit, (&read, x), (&read, x)).is_err());
            assert!(Pair::check_scores(unit, (&skip, x), (&skip, x)).is_err());
        }
        assert!(Pair::priced_score(&id("other"), 0).is_err());
        assert!(Pair::check_scores(binary, (&read, paid), (&read, paid)).is_err());
        Pair::check_scores(binary, (&read, FixedQ32::ONE), (&skip, FixedQ32::ZERO))
            .expect("binary outcomes remain valid");
    }
}
