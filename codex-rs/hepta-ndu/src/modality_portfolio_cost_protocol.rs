//! Optional MP1 accounting/recovery commands; no storage or effect authority.
use super::action;
use super::four;
use super::parse;
use super::response;
use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::RecoveryCheckpointV1;
use crate::modality_portfolio::RecoveryPinV1;
use crate::modality_portfolio::RegisteredCostStateV1;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

pub(super) fn command(owner: &mut SessionV1, fields: &[&str]) -> Result<String, PortfolioError> {
    match (fields[1], fields.len()) {
        ("UNKNOWN", 4) => {
            owner.mark_execution_uncertain(parse(fields[2])?, parse(fields[3])?)?;
            Ok(response("UNKNOWN", owner))
        }
        ("COSTS" | "CHECKPOINT", 4) => {
            let state = owner.snapshot();
            if (parse(fields[2])?, parse(fields[3])?) != (state.session_id, state.version) {
                return Err(PortfolioError::SnapshotMismatch);
            }
            if fields[1] == "COSTS" {
                let RegisteredCostStateV1 {
                    initial_macs,
                    acknowledged_macs,
                    reserved_macs,
                    uncertain_macs,
                    remaining_macs,
                } = owner.registered_cost_state();
                return Ok(format!(
                    "{}\t{initial_macs}\t{acknowledged_macs}\t{reserved_macs}\t{uncertain_macs}\t{remaining_macs}",
                    response("COSTS", owner)
                ));
            }
            let checkpoint = owner.recovery_checkpoint();
            let pin = checkpoint.pin();
            let mut record = vec![
                state.session_id.to_string(),
                pin.version.to_string(),
                pin.checkpoint_digest.to_string(),
                checkpoint.config_digest.to_string(),
                state.version.to_string(),
                state.remaining_macs.to_string(),
            ];
            record.extend(state.counts.iter().map(ToString::to_string));
            let (phase, modality) = match state.phase {
                PhaseV1::Ready => ("ready", "-"),
                PhaseV1::AwaitRefinement(modality) => (
                    "await_refinement",
                    match modality {
                        ModalityV1::Text => "REFINE_text",
                        ModalityV1::Audio => "REFINE_audio",
                        ModalityV1::Image => "REFINE_image",
                        ModalityV1::Video => "REFINE_video",
                    },
                ),
                PhaseV1::AwaitOutputs => ("await_outputs", "-"),
                PhaseV1::Sealed => ("sealed", "-"),
            };
            record.extend([phase.to_owned(), modality.to_owned()]);
            record.extend(state.latent_digests.iter().map(ToString::to_string));
            match checkpoint.outputs {
                Some(outputs) => record.extend(outputs.iter().map(ToString::to_string)),
                None => record.extend(["-"; 4].map(str::to_owned)),
            }
            record.push(
                if checkpoint.pending_uncertain {
                    "uncertain"
                } else {
                    "reserved"
                }
                .to_owned(),
            );
            Ok(format!("MP1\tOK\tCHECKPOINT\t{}", record.join("\t")))
        }
        ("RESTORE", 23) => {
            let phase = match (fields[12], fields[13]) {
                ("ready", "-") => PhaseV1::Ready,
                ("await_outputs", "-") => PhaseV1::AwaitOutputs,
                ("sealed", "-") => PhaseV1::Sealed,
                ("await_refinement", name) => {
                    let ActionV1::Refine(modality) = action(name)? else {
                        return Err(PortfolioError::InvalidProtocol);
                    };
                    PhaseV1::AwaitRefinement(modality)
                }
                _ => return Err(PortfolioError::InvalidProtocol),
            };
            let outputs = if fields[18..22].iter().all(|value| *value == "-") {
                None
            } else {
                Some(four(&fields[18..22])?)
            };
            let checkpoint = RecoveryCheckpointV1 {
                config_digest: parse(fields[5])?,
                state: SnapshotV1 {
                    session_id: parse(fields[2])?,
                    version: parse(fields[6])?,
                    remaining_macs: parse(fields[7])?,
                    counts: four(&fields[8..12])?,
                    latent_digests: four(&fields[14..18])?,
                    phase,
                },
                outputs,
                pending_uncertain: match fields[22] {
                    "reserved" => false,
                    "uncertain" => true,
                    _ => return Err(PortfolioError::InvalidProtocol),
                },
            };
            let pin = RecoveryPinV1 {
                session_id: parse(fields[2])?,
                version: parse(fields[3])?,
                checkpoint_digest: parse(fields[4])?,
            };
            owner.restore_checkpoint(checkpoint, pin)?;
            Ok(response("RESTORE", owner))
        }
        _ => Err(PortfolioError::InvalidProtocol),
    }
}
