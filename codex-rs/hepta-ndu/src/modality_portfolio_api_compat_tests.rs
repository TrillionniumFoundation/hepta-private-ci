//! Exercise the existing public MP1 lifecycle with the additive modality aliases.

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::ModalityPortfolioError;
use crate::ModalityPortfolioModalityV1;
use crate::ModalityPortfolioPhaseV1;
use crate::ModalityPortfolioPolicyV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::Mp1ActionV1;
use crate::Mp1ActionValueV1;
use crate::Mp1ConfigV1;
use crate::Mp1PortfolioError;
use crate::Mp1SessionV1;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn public_cost_profile_and_lifecycle_remain_available_with_modality_aliases()
-> Result<(), ModalityPortfolioError> {
    let mut owner = Mp1SessionV1::new(Mp1ConfigV1 {
        session_id: 19,
        q_index: 3,
        q_digest: digest("public-api-fixture-q"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: ["text", "audio", "image", "video"].map(digest),
        policy: ModalityPortfolioPolicyV1::Clean,
    })?;
    let profile = owner.profile_digest();
    let before: ModalityPortfolioSnapshotV1 = owner.snapshot();
    let emit_cost = owner.action_cost(Mp1ActionV1::Emit);
    assert_eq!(
        owner.eligible_actions()?,
        vec![(Mp1ActionV1::Emit, emit_cost)]
    );
    let actions = [
        Mp1ActionV1::Emit,
        Mp1ActionV1::Refine(ModalityPortfolioModalityV1::Text),
        Mp1ActionV1::Refine(ModalityPortfolioModalityV1::Audio),
        Mp1ActionV1::Refine(ModalityPortfolioModalityV1::Image),
        Mp1ActionV1::Refine(ModalityPortfolioModalityV1::Video),
    ]
    .map(|action| Mp1ActionValueV1 {
        action,
        value: 0.0,
        cost_macs: owner.action_cost(action),
    });
    let selected = owner.choose(
        before.session_id,
        before.version,
        before.joint_digest(),
        &actions,
    )?;
    assert_eq!(
        selected,
        Mp1ActionValueV1 {
            action: Mp1ActionV1::Emit,
            value: 0.0,
            cost_macs: emit_cost,
        }
    );
    let pending = owner.snapshot();
    assert_eq!(
        pending,
        ModalityPortfolioSnapshotV1 {
            version: before.version + 1,
            remaining_macs: before.remaining_macs - emit_cost,
            phase: ModalityPortfolioPhaseV1::AwaitOutputs,
            ..before
        }
    );
    assert_eq!(
        owner.eligible_actions(),
        Err(Mp1PortfolioError::PendingExecution)
    );
    let outputs = ["out:text", "out:audio", "out:image", "out:video"].map(digest);
    owner.confirm_emission(
        pending.session_id,
        pending.version,
        pending.joint_digest(),
        outputs,
    )?;
    assert_eq!(
        owner.snapshot(),
        ModalityPortfolioSnapshotV1 {
            phase: ModalityPortfolioPhaseV1::Sealed,
            ..pending
        }
    );
    assert_eq!(owner.output_digests(), Some(outputs));
    assert_eq!(owner.profile_digest(), profile);
    assert_eq!(owner.eligible_actions(), Err(Mp1PortfolioError::Sealed));
    Ok(())
}
