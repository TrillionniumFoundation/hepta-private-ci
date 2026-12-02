//! The only shared numerical dispatch is New -> concrete batch -> ticket-bound R.

use codex_hepta_automation::CircuitSharedComputationAdmissionV2;

use super::*;
use crate::cell_circuit_shared_evidence::SharedAttempt;
use crate::cell_circuit_shared_plan::CELL_CIRCUIT_SHARED_PROFILE_V1;
use crate::cell_circuit_shared_plan::prepare_shared;
use crate::cell_circuit_shared_plan::sha;

#[path = "cell_circuit_shared_adoption.rs"]
mod adoption;

impl AgentdSharedCellCircuitBootstrapV1 {
    pub(super) async fn advance_shared(
        &mut self,
        state: &AgentdState,
        store: &AutomationStore,
        cancellation: &CancellationToken,
        requests: Vec<CellCircuitAdvanceRequestV1>,
        mut mode: Mode,
    ) -> Result<CellCircuitSharedAdvanceResultV1, CellCircuitErrorV1> {
        self.flush_retained(store).await?;
        if self.reconcile_uncertain(store).await? {
            mode = Mode::Readback;
        }
        require_ready(state, cancellation)?;
        let binding = self.port.binding().clone();
        let prepared =
            prepare_shared(store, &binding, &self.plans, self.policy_digest, &requests).await?;
        let work = sha(prepared.work_digest)?;
        if let Some(unresolved) = &self.unresolved_dispatch {
            if unresolved != &work {
                return Err(CellCircuitErrorV1::Invalid(
                    "shared numerical owner is dispatch-fenced",
                ));
            }
            mode = Mode::Readback;
        }
        let profile = Sha256Digest::for_bytes(CELL_CIRCUIT_SHARED_PROFILE_V1.as_bytes());
        require_ready(state, cancellation)?;
        let admission = match mode {
            Mode::Fresh => {
                self.uncertain = Some(Uncertain::Shared(work.clone()));
                let value = store
                    .admit_shared_circuit_computation_v2(
                        &profile,
                        &prepared.bytes,
                        &prepared.members,
                        now_ms()?,
                    )
                    .await;
                if !matches!(value, Err(TaskFlowError::Unavailable)) {
                    self.uncertain = None;
                }
                value?
            }
            Mode::Readback => {
                let Some(record) = store.shared_circuit_computation_v2(&work).await? else {
                    return Ok(CellCircuitSharedAdvanceResultV1::Pending {
                        shared_work_digest: work,
                    });
                };
                CircuitSharedComputationAdmissionV2::Existing(record)
            }
        };
        let record = match admission {
            CircuitSharedComputationAdmissionV2::Existing(record) => record,
            CircuitSharedComputationAdmissionV2::New(ticket) => {
                require_ready(state, cancellation)?;
                self.retained = Some(Retained::Shared {
                    ticket,
                    bytes: None,
                });
                let attempt = self.port.execute(&prepared.numerical);
                let evidence = SharedAttempt::capture(
                    &binding,
                    prepared.work_digest,
                    prepared.numerical_digest,
                    &attempt,
                )?;
                if evidence.unresolved() {
                    self.unresolved_dispatch = Some(work.clone());
                }
                let encoded =
                    evidence.to_bytes(&binding, prepared.work_digest, prepared.numerical_digest)?;
                if let Some(Retained::Shared { bytes, .. }) = &mut self.retained {
                    *bytes = Some(encoded);
                }
                self.flush_retained(store).await?;
                store.shared_circuit_computation_v2(&work).await?.ok_or(
                    CellCircuitErrorV1::Invalid("shared retained result missing"),
                )?
            }
        };
        if record.profile_digest != profile
            || record.request_bytes != prepared.bytes
            || record.members.len() != prepared.members.len()
            || record
                .members
                .iter()
                .zip(&prepared.members)
                .any(|(original, current)| {
                    original.member.run_id != current.run_id
                        || original.member.activation_id != current.activation_id
                        || original.member.input_digest != current.input_digest
                })
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Circuit readback binding",
            ));
        }
        let Some(bytes) = &record.response_bytes else {
            self.unresolved_dispatch = Some(work.clone());
            return Ok(CellCircuitSharedAdvanceResultV1::Pending {
                shared_work_digest: work,
            });
        };
        let response_digest = record
            .response_digest
            .clone()
            .ok_or(CellCircuitErrorV1::Invalid(
                "shared response digest missing",
            ))?;
        let evidence = SharedAttempt::from_bytes(
            bytes,
            &binding,
            prepared.work_digest,
            prepared.numerical_digest,
        )?;
        if evidence.unresolved() {
            self.unresolved_dispatch = Some(work.clone());
            return Ok(CellCircuitSharedAdvanceResultV1::RecordedIndeterminate {
                shared_work_digest: work,
                response_digest,
            });
        }
        // Only a later exact resolved result of this pending work can release a
        // readback fence. An immutable Indeterminate R can never become resolved.
        self.unresolved_dispatch = None;
        let members = adoption::adopt(
            state,
            store,
            cancellation,
            &binding,
            &self.plans,
            &requests,
            &prepared.definitions,
            &record,
            &evidence,
        )
        .await;
        Ok(CellCircuitSharedAdvanceResultV1::Advanced {
            shared_work_digest: work,
            response_digest,
            members,
        })
    }
}
