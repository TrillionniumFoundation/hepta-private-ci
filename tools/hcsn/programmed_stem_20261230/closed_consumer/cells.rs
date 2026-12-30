//! Reuse the pinned Hepta definitions and content digests, without a runtime grant.
use codex_hepta_types::*;
use crate::{hash, id, validate, D, Error, Header, Q};
use codex_hepta_neuron::*;

pub const LUT: &[u8;64] = include_bytes!("routes.bin");

pub struct Driver(pub u32);
impl SharedEncoderDriver for Driver {
    fn encode(&mut self, r: &SharedEncoderRequestV1)
            -> Result<SharedEncoderOutputV1,SharedEncoderDriverError> {
        let x = &r.input_features_q24;
        if x.len()!=15 || x[7..].iter().any(|&v| v!=0 && v!=Q)
            || x[7..].iter().filter(|v| **v==Q).count()!=1 {
            return Err(SharedEncoderDriverError::Rejected);
        }
        self.0+=1;
        let proposal = x[7..].iter().position(|v| *v==Q).unwrap();
        let mut maximum = 0;
        let mut winner = 0;
        for (j,&v) in x[..7].iter().enumerate() {
            if v > maximum {
                maximum = v;
                winner = j+1;
            } else if v == maximum {
                winner = 0;
            }
        }
        let gate = LUT[8*proposal+winner];
        let y: Vec<i64> = (0..8).map(|i| Q*i64::from((gate>>i)&1)).collect();
        Ok(SharedEncoderOutputV1 {
            request_id:r.request_id.clone(), generation:r.generation,
            encoder_digest:r.encoder_digest, input_digest:r.input_digest,
            feature_digest:canonical_shared_encoder_feature_digest_v1(&y),
            feature_vector_q24:y,
        })
    }
}

struct Member {
    definition: CellDefinitionV2,
    cap: D,
    evidence: D,
}

pub struct Organ {
    members: Vec<Member>,
    ids: Vec<StableId>,
    owner: SharedEncoderOwnerV1<Driver>,
}

fn definitions(h:&Header) -> Result<Vec<Member>,Error> {
    use CellRoleV1::*;
    [("router",Router), ("alarm",ActionProposal), ("calendar",ActionProposal),
     ("weather",ActionProposal), ("audit",Evaluator)].into_iter().map(|(name,role)| {
        let cell_id=id(&format!("hepta.stream:{name}"));
        let profile=CellCapabilityProfileV1 {
            role, observation_schema_digest:hash(b"HCF1"), output_schema_digest:hash(b"HCI1"),
            state_schema_digest:hash(b"index-v1"), input_port_digest:hash(b"q24-15"),
            output_port_digest:hash(b"q24-8"), termination_port_digest:hash(b"HCP1"),
            owner_module:id("hepta.stream.organ"), persistence_class:CellPersistenceClassV1::Checkpointed,
            update_mode:CellUpdateModeV1::InferenceOnly, fallback_role:None,
            objective_digest:hash(cell_id.as_str().as_bytes()),
            resource_budget_digest:hash(b"100000/5/15/8"), evaluation_profile_digest:h.scope,
            authority:AuthorityPosture::DENY_ALL,
        };
        let definition=CellDefinitionV2 {
            cell_id, generation:h.generation, scope_digest:h.scope, lineage_digest:h.parent,
            role, parameter_bundle_digest:h.child, state_schema_digest:profile.state_schema_digest,
            port_abi_digest:hash(b"HCF1"), owner_module:profile.owner_module.clone(),
            objective_digest:profile.objective_digest, fallback_role:None,
            evidence_owner:id("hepta.stream.replay"), authority:AuthorityPosture::DENY_ALL,
            capability_profile:profile,
        };
        let cap=definition.capability_digest().map_err(|_|Error::Contract)?;
        let evidence=definition.content_digest().map_err(|_|Error::Contract)?;
        Ok(Member{definition,cap,evidence})
    }).collect()
}

pub struct Decision {
    pub vote: usize,
    pub frontier: D,
    pub statuses: [CellStepStatusV1;5],
}

impl Organ {
    pub fn new(h:&Header) -> Result<Self,Error> {
        let members=definitions(h)?;
        let ids=members.iter().map(|m|m.definition.cell_id.clone()).collect();
        let owner=SharedEncoderOwnerV1::new(h.encoder,h.generation,Driver(0))
            .map_err(|_|Error::Contract)?;
        Ok(Self{members,ids,owner})
    }

    pub fn route(&mut self, seq:u64, request:u8, scores:[i64;7], previous:D,
                 raw:&[u8;40]) -> Result<Decision,Error> {
        let mut x=scores.to_vec();
        x.extend((0..8u8).map(|i|if i==request {Q} else {0}));
        let req=SharedEncoderRequestV1 {
            request_id:id(&format!("hepta.stream:request-{seq}")),
            generation:self.owner.generation(), encoder_digest:self.owner.encoder_digest(),
            input_digest:canonical_shared_encoder_input_digest_v1(&x), input_features_q24:x,
        };
        let batch=self.owner.encode_for_cells(&req,&self.ids).map_err(|_|Error::Contract)?;
        let shared=batch.features_for_cell(&self.ids[0]).ok_or(Error::Contract)?;
        validate(shared.len()==8 && shared.iter().all(|&v|v==Q || v==0)
            && shared.iter().filter(|v|**v==Q).count()==1,Error::Contract)?;
        let choice=shared.iter().position(|&v|v==Q).unwrap();
        use CellStepStatusV1::*;
        let mut statuses=[Accepted,Abstained,Abstained,Abstained,Accepted];
        let mut vote=0;
        // Each branch has a disjoint set of actions. The reject bucket is never delegated.
        for (j,slots) in [(1,1..4),(2,4..7),(3,7..8)] {
            let x=batch.features_for_cell(&self.ids[j]).ok_or(Error::Contract)?;
            validate(std::ptr::eq(shared,x),Error::Contract)?;
            for slot in slots {
                if x[slot]==Q {
                    validate(vote==0,Error::Contract)?;
                    vote=slot;
                    statuses[j]=Accepted;
                }
            }
        }
        let checked=batch.features_for_cell(&self.ids[4]).ok_or(Error::Contract)?;
        validate(std::ptr::eq(shared,checked) && vote==choice,Error::Contract)?;
        let i=request as usize;
        let permitted=i!=0 && scores[i-1]>0 && scores.iter().enumerate()
            .all(|(j,&v)|j+1==i || v<scores[i-1]);
        validate(vote==if permitted {i} else {0},Error::Contract)?;
        if vote==0 { statuses[4]=if request==0 {Abstained} else {Rejected}; }
        let tick=canonical_feature_vector_digest_v1(checked);
        let frontier=D::of_parts(&[b"stream:frontier",previous.as_array(),raw,
            batch.input_digest().as_array(),batch.feature_digest().as_array(),tick.as_array()]);
        Ok(Decision{vote,frontier,statuses})
    }

    pub fn step(&self,d:&Decision,before:D,after:D) -> Result<D,Error> {
        let mut witnesses=[D::ZERO;5];
        for (lane,m) in self.members.iter().enumerate() {
            let def=&m.definition;
            let status=d.statuses[lane];
            let output=D::of_parts(&[b"stream:result",&[lane as u8,d.vote as u8,status.tag()],after.as_array()]);
            let receipt=CellStepReceiptV1{
                cell_id:def.cell_id.clone(), generation:def.generation, scope_digest:def.scope_digest,
                role:def.role, capability_digest:m.cap, input_frontier_digest:d.frontier,
                state_predecessor_digest:before, state_successor_digest:after, output_digest:output,
                uncertainty_ppm:1_000_000, ood_ppm:1_000_000,
                resource_receipt_digest:hash(b"features=15+8,cells=5"),
                evidence_digest:m.evidence, status, authority:AuthorityPosture::DENY_ALL,
            };
            witnesses[lane]=receipt.content_digest().map_err(|_|Error::Contract)?;
        }
        Ok(D::of_parts(&[b"stream:step",d.frontier.as_array(),witnesses[0].as_array(),
            witnesses[1].as_array(),witnesses[2].as_array(),witnesses[3].as_array(),
            witnesses[4].as_array()]))
    }

    pub fn calls(self) -> u32 { self.owner.into_driver().0 }
}
