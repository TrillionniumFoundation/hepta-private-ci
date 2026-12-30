// Only the repository's types issue these definitions, capability and step digests.
use codex_hepta_types::*;
use crate::{Digest32 as D, hash, id, require, ResultV, TABLE};

pub fn definitions(scope: D) -> Vec<CellDefinitionV2> {
    use CellRoleV1::*;
    [("router", Router), ("alarm", ActionProposal),
     ("calendar", ActionProposal), ("audit", Evaluator)]
        .into_iter().map(|(name, role)| {
            let cell_id = id(&format!("hepta.lab:{name}"));
            let profile = CellCapabilityProfileV1 {
                role,
                observation_schema_digest: hash(b"HCA1"),
                output_schema_digest: hash(b"HC-step"),
                state_schema_digest: hash(b"HCS1"),
                input_port_digest: hash(b"q24-in"),
                output_port_digest: hash(b"q24-out"),
                termination_port_digest: hash(b"undo"),
                owner_module: id("hepta.lab.organ"),
                persistence_class: CellPersistenceClassV1::Ephemeral,
                update_mode: CellUpdateModeV1::InferenceOnly,
                fallback_role: None,
                objective_digest: hash(cell_id.as_str().as_bytes()),
                resource_budget_digest: hash(b"rows=11,depth=11,cells=4"),
                evaluation_profile_digest: scope,
                authority: AuthorityPosture::DENY_ALL,
            };
            CellDefinitionV2 {
                cell_id, generation: Generation::new(1).unwrap(), scope_digest: scope,
                lineage_digest: hash(b"organ-bridge-v1"), role,
                parameter_bundle_digest: hash(TABLE),
                state_schema_digest: profile.state_schema_digest,
                port_abi_digest: hash(b"HCA1"), owner_module: profile.owner_module.clone(),
                objective_digest: profile.objective_digest, fallback_role: None,
                evidence_owner: id("hepta.lab.replay"),
                authority: AuthorityPosture::DENY_ALL, capability_profile: profile,
            }
        }).collect()
}

pub struct Context<'a> {
    pub scope: D, pub previous: D, pub link: D,
    pub input: D, pub feature: D, pub tick: D, pub lengths: [u16; 2],
    pub before: D, pub after: D, pub route: usize, pub outcome: &'a str, pub visible: &'a str,
}

impl Context<'_> {
    pub fn attest(&self, cells: &[CellDefinitionV2]) -> ResultV<([D; 4], D)> {
        let mut receipts = [D::ZERO; 4];
        let frontier = D::of_parts(&[b"organ:frontier", self.previous.as_array(),
            self.input.as_array(), self.feature.as_array(), self.tick.as_array(), self.link.as_array()]);
        let resource = D::of_parts(&[b"organ:features", &self.lengths[0].to_be_bytes(),
            &self.lengths[1].to_be_bytes()]);
        for (i, cell) in cells.iter().enumerate() {
            let definition = cell.content_digest().map_err(|_| "definition")?;
            require(cell.scope_digest == self.scope && cell.generation.get() == 1
                && cell.parameter_bundle_digest == hash(TABLE)
                && !cell.authority.grants_any(), "binding")?;
            use CellStepStatusV1::*;
            let status = if i == 0 { Accepted }
                else if i != 3 && i != self.route/3+1 { Abstained }
                else if self.outcome == "conflict" { Rejected }
                else { Accepted };
            // Each receipt witnesses the joint transition including an explicit abstention.
            let output = D::of_parts(&[b"organ:output", &[i as u8, self.route as u8, status.tag()],
                self.outcome.as_bytes(), &[0], self.visible.as_bytes()]);
            let receipt = CellStepReceiptV1 {
                cell_id: cell.cell_id.clone(), generation: cell.generation, scope_digest: self.scope,
                role: cell.role, capability_digest: cell.capability_digest().map_err(|_| "profile")?,
                input_frontier_digest: frontier, state_predecessor_digest: self.before,
                state_successor_digest: self.after, output_digest: output,
                // No calibrated estimate is available in this sealed deterministic replay.
                uncertainty_ppm: 1_000_000, ood_ppm: 1_000_000, resource_receipt_digest: resource,
                evidence_digest: D::of_parts(&[definition.as_array(), self.tick.as_array()]),
                status, authority: AuthorityPosture::DENY_ALL,
            };
            receipts[i] = receipt.content_digest().map_err(|_| "receipt")?;
        }
        let next = D::of_parts(&[b"organ:step", self.previous.as_array(), receipts[0].as_array(),
            receipts[1].as_array(), receipts[2].as_array(), receipts[3].as_array()]);
        Ok((receipts, next))
    }
}

pub fn denied(cells: &[CellDefinitionV2]) -> ResultV<usize> {
    require(AuthorityPosture::try_from_wire_bytes(&[0]) == Ok(AuthorityPosture::DENY_ALL), "zero")?;
    let mut count = 0;
    for mask in 1..=u8::MAX {
        require(AuthorityPosture::try_from_wire_bytes(&[mask]).is_err(), "grant")?;
        count += 1;
    }
    for bad in [&[][..], &[0,0][..]] {
        require(AuthorityPosture::try_from_wire_bytes(bad).is_err(), "grant length")?;
        count += 1;
    }
    let mut mismatch = cells[1].clone();
    mismatch.role = CellRoleV1::Decision;
    require(mismatch.validate() == Err(CellRoleContractErrorV1::RoleMismatch), "role")?;
    mismatch = cells[2].clone();
    mismatch.owner_module = id("hepta.lab.other");
    require(mismatch.validate() == Err(CellRoleContractErrorV1::OwnerMismatch), "owner")?;
    Ok(count+2)
}
