//! Bounded, host-private replay records. Existing records and the coordinator's
//! canonical receipt digest are unchanged; V2 observations have distinct tags.
//! Omitted fields are fixed by the frozen request, the authorized stage owner
//! and the acknowledged prefix.
use super::Error;
use super::LearningIterationSnapshotV1 as Snapshot;
use super::Receipt;
use codex_hepta_learning_artifacts::CellStatePartitionV1;
use codex_hepta_learning_artifacts::CellTrainingLineageV1;
use codex_hepta_learning_artifacts::LearningEvaluationDispositionV1 as Evaluation;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
use codex_hepta_learning_artifacts::LearningLocalDecisionV2;
use codex_hepta_learning_artifacts::LearningLocalDispositionV2;
use codex_hepta_learning_artifacts::LearningProposalDispositionV1 as Proposal;
use codex_hepta_learning_artifacts::LearningTrainingNoUpdateReasonV2;
use codex_hepta_learning_artifacts::LearningTrainingNoUpdateV2;
use codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

// Largest body is Training. Header, receipt pin, time, evidence, tag,
// bounded ID, two adapters, five digests and three counters fit in 460 bytes.
pub(super) const SIZE: usize = 512;
const MAGIC: &[u8; 8] = b"HALR0001";
const BAD: Error = Error::InvalidJournal;

fn pin(receipt: &Receipt) -> Result<Digest32, Error> {
    Ok(Digest32::of_bytes(
        &learning_iteration_receipt_signing_bytes_v1(receipt)?,
    ))
}

fn id(out: &mut Vec<u8>, value: &StableId) -> Result<(), Error> {
    let bytes = value.as_str().as_bytes();
    out.push(u8::try_from(bytes.len()).map_err(|_| BAD)?);
    out.extend_from_slice(bytes);
    Ok(())
}

fn digests<const N: usize>(out: &mut Vec<u8>, items: [&Digest32; N]) {
    for digest in items {
        out.extend_from_slice(digest.as_array());
    }
}

pub(super) fn encode(r: &Receipt) -> Result<[u8; SIZE], Error> {
    let mut out = Vec::with_capacity(SIZE);
    out.extend_from_slice(MAGIC);
    out.extend_from_slice(pin(r)?.as_array());
    out.extend_from_slice(&r.observed_unix_seconds.to_be_bytes());
    out.extend_from_slice(r.evidence_digest.as_array());
    match &r.observation {
        Obs::Experience { episode_digest, .. } => {
            out.push(0);
            out.extend_from_slice(episode_digest.as_array());
        }
        Obs::Dataset {
            snapshot_digest,
            episode_digest,
            withdrawal_frontier,
            rows,
            bytes,
        } => {
            out.push(1);
            digests(
                &mut out,
                [snapshot_digest, episode_digest, withdrawal_frontier],
            );
            out.extend_from_slice(&rows.to_be_bytes());
            out.extend_from_slice(&bytes.to_be_bytes());
        }
        Obs::Training {
            candidate,
            steps,
            milliseconds,
            artifact_bytes,
        } => {
            out.push(2);
            id(&mut out, &candidate.artifact_id)?;
            let c = &candidate.components;
            let line = candidate.training_lineage.as_ref().ok_or(BAD)?;
            for adapter in [c.organ_adapter, c.cell_adapter] {
                out.push(u8::from(adapter.is_some()));
                if let Some(item) = adapter {
                    out.extend_from_slice(item.as_array());
                }
            }
            digests(
                &mut out,
                [
                    &c.heads,
                    &c.composition,
                    &c.calibration,
                    &line.dataset,
                    &line.update_rule,
                ],
            );
            for n in [steps, milliseconds, artifact_bytes] {
                out.extend_from_slice(&n.to_be_bytes());
            }
        }
        Obs::Evaluation {
            candidate_bundle,
            disposition,
            ..
        } => {
            out.push(3);
            out.extend_from_slice(candidate_bundle.as_array());
            out.push(match disposition {
                Evaluation::Qualified => 0,
                Evaluation::NoUpdate => 1,
            });
        }
        Obs::Proposal {
            candidate_bundle,
            composition_digest,
            disposition,
            ..
        } => {
            out.push(4);
            digests(&mut out, [candidate_bundle, composition_digest]);
            out.push(match disposition {
                Proposal::UpdateCandidates => 0,
                Proposal::NoAdmissibleUpdate => 1,
            });
        }
        Obs::Selection {
            candidate_bundle,
            selection_digest,
        } => {
            out.push(5);
            digests(&mut out, [candidate_bundle, selection_digest]);
        }
        Obs::NextUse {
            candidate_bundle,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            state_cutover_receipt,
        } => {
            out.push(6);
            id(&mut out, &state_partition.run_id)?;
            digests(
                &mut out,
                [
                    candidate_bundle,
                    checkpoint_digest,
                    selection_digest,
                    committed_step_receipt,
                    state_cutover_receipt,
                ],
            );
        }
        Obs::RetainedModelNextUse {
            retained_bundle,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            task_owner_publication,
        } => {
            out.push(7);
            id(&mut out, &state_partition.run_id)?;
            digests(
                &mut out,
                [
                    retained_bundle,
                    checkpoint_digest,
                    selection_digest,
                    committed_step_receipt,
                    task_owner_publication,
                ],
            );
        }
        Obs::TrainingNoUpdateV2(outcome) => {
            out.push(8);
            digests(
                &mut out,
                [
                    &outcome.retained_bundle,
                    &outcome.dataset,
                    &outcome.update_rule,
                ],
            );
            out.extend_from_slice(&outcome.steps.to_be_bytes());
            out.extend_from_slice(&outcome.milliseconds.to_be_bytes());
            out.push(match outcome.reason {
                LearningTrainingNoUpdateReasonV2::QuantizedWeightsUnchanged => 0,
            });
        }
        Obs::LocalDecisionV2(decision) => {
            out.push(9);
            digests(
                &mut out,
                [
                    &decision.proposal_head,
                    &decision.candidate_bundle,
                    &decision.selected_bundle,
                    &decision.policy_digest,
                    &decision.reason_digest,
                ],
            );
            out.push(match decision.disposition {
                LearningLocalDispositionV2::AdoptCandidate => 0,
                LearningLocalDispositionV2::DeferCandidate => 1,
                LearningLocalDispositionV2::RetainParent => 2,
            });
        }
    }
    let mut block = [0; SIZE];
    block.get_mut(..out.len()).ok_or(BAD)?.copy_from_slice(&out);
    Ok(block)
}

struct Cursor<'a>(&'a [u8]);

impl Cursor<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let (bytes, tail) = self.0.split_first_chunk::<N>().ok_or(BAD)?;
        self.0 = tail;
        Ok(*bytes)
    }

    fn word(&mut self) -> Result<u64, Error> {
        Ok(u64::from_be_bytes(self.take()?))
    }

    fn digest(&mut self) -> Result<Digest32, Error> {
        Ok(Digest32::from_array(self.take()?))
    }

    fn optional(&mut self) -> Result<Option<Digest32>, Error> {
        match self.take()? {
            [0] => Ok(None),
            [1] => Ok(Some(self.digest()?)),
            _ => Err(BAD),
        }
    }

    fn id(&mut self) -> Result<StableId, Error> {
        let [n] = self.take()?;
        let (bytes, tail) = self.0.split_at_checked(usize::from(n)).ok_or(BAD)?;
        self.0 = tail;
        StableId::new(std::str::from_utf8(bytes).map_err(|_| BAD)?).map_err(|_| BAD)
    }
}

pub(super) fn decode(snapshot: &Snapshot, block: &[u8; SIZE]) -> Result<Receipt, Error> {
    let mut c = Cursor(block);
    if c.take::<8>()? != *MAGIC {
        return Err(BAD);
    }
    let expected = c.digest()?;
    let observed_unix_seconds = c.word()?;
    let evidence_digest = c.digest()?;
    let req = &snapshot.request;
    let observation = match c.take()? {
        [0] => Obs::Experience {
            episode_digest: c.digest()?,
            completed_task_receipt: req.completed_task_receipt,
        },
        [1] => Obs::Dataset {
            snapshot_digest: c.digest()?,
            episode_digest: c.digest()?,
            withdrawal_frontier: c.digest()?,
            rows: u32::from_be_bytes(c.take()?),
            bytes: c.word()?,
        },
        [2] => {
            let mut b = req.selected_bundle.clone();
            let source_bundle = b.digest().map_err(|_| BAD)?;
            b.artifact_id = c.id()?;
            b.generation = b.generation.next().map_err(|_| BAD)?;
            b.components.organ_adapter = c.optional()?;
            b.components.cell_adapter = c.optional()?;
            b.components.heads = c.digest()?;
            b.components.composition = c.digest()?;
            b.components.calibration = c.digest()?;
            b.training_lineage = Some(CellTrainingLineageV1 {
                source_bundle,
                dataset: c.digest()?,
                update_rule: c.digest()?,
                evaluation_profile: req.evaluation_profile,
            });
            b.rollback_predecessor = Some(source_bundle);
            Obs::Training {
                candidate: Box::new(b),
                steps: c.word()?,
                milliseconds: c.word()?,
                artifact_bytes: c.word()?,
            }
        }
        [3] => Obs::Evaluation {
            candidate_bundle: c.digest()?,
            evaluation_profile: req.evaluation_profile,
            disposition: match c.take()? {
                [0] => Evaluation::Qualified,
                [1] => Evaluation::NoUpdate,
                _ => return Err(BAD),
            },
        },
        [4] => Obs::Proposal {
            candidate_bundle: c.digest()?,
            proposal_id: req.operation_id.clone(),
            composition_digest: c.digest()?,
            disposition: match c.take()? {
                [0] => Proposal::UpdateCandidates,
                [1] => Proposal::NoAdmissibleUpdate,
                _ => return Err(BAD),
            },
        },
        [5] => Obs::Selection {
            candidate_bundle: c.digest()?,
            selection_digest: c.digest()?,
        },
        [tag @ (6 | 7)] => {
            let state_partition = CellStatePartitionV1 {
                principal_id: req.principal_id.clone(),
                agent_id: req.agent_id.clone(),
                cell_id: req.cell_id.clone(),
                run_id: c.id()?,
            };
            let bundle = c.digest()?;
            let checkpoint_digest = c.digest()?;
            let selection_digest = c.digest()?;
            let committed_step_receipt = c.digest()?;
            let proof = c.digest()?;
            if tag == 6 {
                Obs::NextUse {
                    candidate_bundle: bundle,
                    state_partition,
                    checkpoint_digest,
                    selection_digest,
                    committed_step_receipt,
                    state_cutover_receipt: proof,
                }
            } else {
                Obs::RetainedModelNextUse {
                    retained_bundle: bundle,
                    state_partition,
                    checkpoint_digest,
                    selection_digest,
                    committed_step_receipt,
                    task_owner_publication: proof,
                }
            }
        }
        [8] => Obs::TrainingNoUpdateV2(LearningTrainingNoUpdateV2 {
            retained_bundle: c.digest()?,
            dataset: c.digest()?,
            update_rule: c.digest()?,
            steps: c.word()?,
            milliseconds: c.word()?,
            reason: match c.take()? {
                [0] => LearningTrainingNoUpdateReasonV2::QuantizedWeightsUnchanged,
                _ => return Err(BAD),
            },
        }),
        [9] => Obs::LocalDecisionV2(LearningLocalDecisionV2 {
            proposal_head: c.digest()?,
            candidate_bundle: c.digest()?,
            selected_bundle: c.digest()?,
            policy_digest: c.digest()?,
            reason_digest: c.digest()?,
            disposition: match c.take()? {
                [0] => LearningLocalDispositionV2::AdoptCandidate,
                [1] => LearningLocalDispositionV2::DeferCandidate,
                [2] => LearningLocalDispositionV2::RetainParent,
                _ => return Err(BAD),
            },
        }),
        _ => return Err(BAD),
    };
    let receipt = Receipt {
        operation_id: req.operation_id.clone(),
        predecessor: snapshot.head_digest,
        actor_id: snapshot.owners.owner(observation.stage()).clone(),
        evidence_digest,
        observed_unix_seconds,
        observation,
    };
    if c.0.iter().any(|b| *b != 0) || pin(&receipt)? != expected {
        return Err(BAD);
    }
    Ok(receipt)
}
