//! Structural tests only: synthetic bytes and the original real authority.
use super::*;
use crate::AggregationOperator;
use crate::AxisAggregationRule;
use crate::AxisDirection;
use crate::AxisLimit;
use crate::AxisValue;
use crate::EvaluationPolicyV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::NduAuthenticatedOwnerV1;
use crate::NduDurableProjectionArtifactV2;
use crate::NduHardeningError;
use crate::NduOwnerContextV1;
use crate::NduOwnerMutationV1;
use crate::NduProductionPolicyV1;
use crate::NduProjectionArtifactKindV2;
use crate::NduProjectionArtifactPort;
use crate::NduProjectionKindV1;
use crate::PreferenceState;
use crate::RequiredOrganSet;
use crate::RiccatiLedgerErrorV1;
use crate::RiccatiLedgerOriginV1;
use crate::RiccatiLedgerPhaseV1;
use crate::RiccatiPortfolioLedgerV1;
use crate::SubjectClass;
use crate::UtilityProfile;
use crate::modality_portfolio_counted::tests::fixture as model_fixture;
use crate::preference_artifact::*;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::FixedQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicU32;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn hash(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn policy() -> NduProductionPolicyV1 {
    NduProductionPolicyV1 {
        utility_profile: UtilityProfile {
            profile_id: id("test-policy"),
            axis_registry_digest: hash("registry"),
            normalization_manifest_digest: hash("normalization"),
            dimensions: vec![(id("success"), AxisDirection::Maximize)],
            risk_ceilings: vec![AxisLimit {
                axis: id("risk"),
                maximum: FixedQ32::ZERO,
            }],
            resource_ceilings: vec![AxisLimit {
                axis: id("cost"),
                maximum: FixedQ32::ONE,
            }],
            required_organs: RequiredOrganSet {
                organ_ids: vec![id("planner")],
            },
        },
        evaluation_policy: EvaluationPolicyV1 {
            policy_id: id("test-evaluation"),
            utility_rules: vec![AxisAggregationRule {
                axis: id("success"),
                operator: AggregationOperator::Sum,
            }],
            risk_rules: vec![AxisAggregationRule {
                axis: id("risk"),
                operator: AggregationOperator::Maximum,
            }],
            resource_rules: vec![AxisAggregationRule {
                axis: id("cost"),
                operator: AggregationOperator::Maximum,
            }],
            uncertainty_rules: vec![AxisAggregationRule {
                axis: id("success"),
                operator: AggregationOperator::Maximum,
            }],
            pareto_absolute_tolerances: vec![AxisValue {
                axis: id("success"),
                value: FixedQ32::ZERO,
            }],
        },
        scalarization: None,
    }
}
struct Auth {
    owner: NduAuthenticatedOwnerV1,
    authority: FinalUseAuthority,
    signing: SigningKey,
    nonce: u8,
    store: tempfile::TempDir,
    authority_dir: tempfile::TempDir,
}
impl Auth {
    fn new() -> Self {
        let store = must(tempfile::tempdir());
        let authority_dir = must(tempfile::tempdir());
        for dir in [&store, &authority_dir] {
            must(std::fs::set_permissions(
                dir.path(),
                std::fs::Permissions::from_mode(0o700),
            ));
        }
        let signing = SigningKey::from_bytes(&[91; 32]);
        let authority = must(FinalUseAuthority::open_state_dir(
            authority_dir.path(),
            "ndu-issuer".to_string(),
            signing.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        ));
        let owner = must(NduAuthenticatedOwnerV1::open(
            store.path(),
            authority.clone(),
            NduOwnerContextV1 {
                principal_id: id("principal"),
                owner_id: id("utility.ndu"),
                host_generation: 7,
                principal_scope_digest: hash("principal"),
                fence_digest: hash("fence"),
                revocation_frontier_digest: hash("frontier"),
            },
            policy(),
        ));
        Self {
            owner,
            authority,
            signing,
            nonce: 1,
            store,
            authority_dir,
        }
    }
    fn sign(&mut self, binding: FinalUseBinding) -> SignedFinalUseGrant {
        let nonce = self.nonce;
        self.nonce = self.nonce.checked_add(1).expect("finite test nonce budget");
        let now = must(SystemTime::now().duration_since(UNIX_EPOCH)).as_millis() as u64;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "ndu-issuer".to_string(),
            authority_epoch: 1,
            grant_id: format!("grant-{nonce}"),
            nonce: [nonce; 32],
            binding,
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 60_000,
        };
        let signature = self
            .signing
            .sign(&must(grant.signing_bytes()))
            .to_bytes()
            .to_vec();
        SignedFinalUseGrant { grant, signature }
    }
    fn mutation(&mut self, mutation: NduOwnerMutationV1) {
        let binding = must(self.owner.final_use_binding(&mutation));
        let signed = self.sign(binding);
        must(self.owner.apply_mutation(&signed, mutation));
    }
    fn publish(&mut self, intent: &NduPreferenceIntentV1, kind: NduProjectionKindV1) {
        self.mutation(NduOwnerMutationV1::AppendProjection {
            kind,
            identity_digest: hash(&format!("append-{}", self.nonce)),
            objective_digest: intent.payload.objective_digest,
            subject_digest: intent.payload.subject_digest,
            projection_digest: intent.artifact.projection_digest(),
        });
        self.mutation(NduOwnerMutationV1::SelectProjection {
            identity_digest: hash(&format!("select-{}", self.nonce)),
            objective_digest: intent.payload.objective_digest,
            subject_digest: intent.payload.subject_digest,
            projection_digest: intent.artifact.projection_digest(),
        });
    }
    fn reopen(self, generation: u64) -> Self {
        let Self {
            owner,
            authority,
            signing,
            nonce,
            store,
            authority_dir,
        } = self;
        let mut context = owner.context().clone();
        context.host_generation = generation;
        drop(owner);
        let owner = must(NduAuthenticatedOwnerV1::open(
            store.path(),
            authority.clone(),
            context,
            policy(),
        ));
        Self {
            owner,
            authority,
            signing,
            nonce,
            store,
            authority_dir,
        }
    }
}
fn payload() -> NduPreferencePayloadV1 {
    NduPreferencePayloadV1 {
        objective_digest: hash("objective"),
        subject_digest: hash("subject"),
        state: must(PreferenceState::genesis(
            id("subject"),
            SubjectClass::Episode,
            vec![
                AxisValue {
                    axis: id("left"),
                    value: FixedQ32::ZERO,
                },
                AxisValue {
                    axis: id("right"),
                    value: FixedQ32::ZERO,
                },
            ],
        )),
    }
}
fn successor(p: &NduPreferencePayloadV1) -> NduPreferencePayloadV1 {
    let mut next = p.clone();
    next.state.revision = must(p.state.revision.next());
    next.state.predecessor_digest = p.state.state_digest;
    next.state.values[0].value = FixedQ32::from_raw(next.state.revision.get() as i64);
    let s = &next.state;
    next.state.state_digest =
        Digest32::of_bytes(&crate::preference::canonical_preference_state_bytes(
            &s.subject_id,
            s.subject_class,
            s.revision,
            s.predecessor_digest,
            &s.values,
        ));
    next
}
fn mapping(p: &NduPreferencePayloadV1) -> NduPreferenceMappingV1 {
    NduPreferenceMappingV1 {
        subject_id: p.state.subject_id.clone(),
        subject_class: p.state.subject_class,
        subject_digest: p.subject_digest,
        objective_digest: p.objective_digest,
        registry_digest: hash("registered-P-axes"),
        units_digest: hash("units"),
        axes: [id("left"), id("right")],
    }
}
fn ledger(p: &NduPreferencePayloadV1) -> RiccatiPortfolioLedgerV1 {
    let f = Fixture::new();
    let (mut encoder, _, _) = driver();
    let session = start(&f, &mut encoder);
    let (_, map, mut table) = model_fixture(session.snapshot());
    table.context.objective_digest = p.objective_digest;
    table.context.units_digest = hash("units");
    table.context.preference_digest = p.state.state_digest;
    table.context.preference_axes_q32 = must(mapping(p).project(p));
    must(RiccatiPortfolioLedgerV1::new(
        session,
        RiccatiLedgerOriginV1 {
            owner_epoch_digest: hash("epoch"),
            prefix_receipt_digest: hash("paid-prefix"),
            accounting_manifest_digest: hash("accounting"),
            clock_contract_digest: hash("clock-contract"),
            maximum_new_reservations: FixedQ32::from_raw(4_i64 << 32),
            query_digest: parameters().q_digest,
            action_map: map,
            context: table.context,
        },
    ))
}
fn intent(auth: &Auth, p: NduPreferencePayloadV1) -> NduPreferenceIntentV1 {
    let bytes = must(p.canonical_bytes());
    NduPreferenceIntentV1 {
        identity: hash(&format!("adopt-{}", p.state.revision.get())),
        artifact: must(NduDurableProjectionArtifactV2::new(
            NduProjectionArtifactKindV2::Preference,
            Digest32::of_bytes(&bytes),
            "memory://canonical-preference-test".to_string(),
            bytes.len() as u64,
            /*schema_revision*/ 1,
            auth.owner.production_policy_digest(),
            hash("synthetic-source"),
            /*retention_epoch*/ 1,
        )),
        payload: p,
        accounting: NduPreferenceReadAccountingV1 {
            owner_epoch_digest: hash("epoch"),
            accounting_manifest_digest: hash("accounting"),
            clock_contract_digest: hash("clock-contract"),
            receipt_digest: hash("prepaid-read"),
            clock: 0,
            paid_cost: FixedQ32::ZERO,
        },
    }
}
#[derive(Clone, Copy)]
enum Fault {
    None,
    Unavailable,
    MetadataOnly,
    Flip,
    Short,
    Extra,
    NoEof,
    FailedRead,
    WrongClock,
}
struct Reader {
    bytes: Vec<u8>,
    accounting: NduPreferenceReadAccountingV1,
    fault: Fault,
    availability_calls: AtomicU32,
    byte_calls: AtomicU32,
}
impl Reader {
    fn new(i: &NduPreferenceIntentV1, fault: Fault) -> Self {
        Self {
            bytes: must(i.payload.canonical_bytes()),
            accounting: i.accounting,
            fault,
            availability_calls: AtomicU32::new(0),
            byte_calls: AtomicU32::new(0),
        }
    }
}
impl Reader {
    fn calls(&self) -> (u32, u32) {
        (
            self.availability_calls.load(Ordering::SeqCst),
            self.byte_calls.load(Ordering::SeqCst),
        )
    }
}
impl NduProjectionArtifactPort for Reader {
    fn verify_available(
        &self,
        _: &NduDurableProjectionArtifactV2,
    ) -> Result<Digest32, NduHardeningError> {
        self.availability_calls.fetch_add(1, Ordering::SeqCst);
        if matches!(self.fault, Fault::Unavailable) {
            return Err(NduHardeningError::CapabilityUnavailable("test byte source"));
        }
        Ok(hash("available"))
    }
}
impl NduPreferenceReadPortV1 for Reader {
    fn read_into(
        &self,
        _: &NduDurableProjectionArtifactV2,
        out: &mut [u8],
        _: &WorkControlV1,
    ) -> Result<NduPreferenceReadEndV1, NduPreferenceReadFailureV1> {
        self.byte_calls.fetch_add(1, Ordering::SeqCst);
        let mut bytes = self.bytes.clone();
        match self.fault {
            Fault::Flip => bytes[0] ^= 1,
            Fault::Short => {
                bytes.pop();
            }
            Fault::Extra => bytes.push(0),
            Fault::FailedRead => bytes.truncate(3),
            Fault::MetadataOnly => bytes.clear(),
            Fault::None | Fault::Unavailable | Fault::NoEof | Fault::WrongClock => {}
        }
        out[..bytes.len()].copy_from_slice(&bytes);
        if matches!(self.fault, Fault::FailedRead | Fault::MetadataOnly) {
            return Err(NduPreferenceReadFailureV1 {
                written_bytes: bytes.len(),
                cause: NduHardeningError::CapabilityUnavailable("partial read"),
            });
        }
        let mut accounting = self.accounting;
        if matches!(self.fault, Fault::WrongClock) {
            accounting.clock += 1;
        }
        Ok(NduPreferenceReadEndV1 {
            written_bytes: bytes.len(),
            reached_eof: !matches!(self.fault, Fault::NoEof),
            accounting,
        })
    }
}
fn control() -> WorkControlV1 {
    must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 2_000_000,
    ))
    .0
}
fn unchanged(
    l: &RiccatiPortfolioLedgerV1,
) -> (
    ModalityPortfolioSnapshotV1,
    RiccatiLedgerPhaseV1,
    u8,
    Option<FixedQ32>,
    NduPreferenceAssuranceV1,
    usize,
) {
    (
        l.snapshot(),
        l.phase(),
        l.last_committed_clock(),
        l.known_paid_cost(),
        l.preference_assurance(),
        l.history().len(),
    )
}
fn bind(auth: &mut Auth, l: &mut RiccatiPortfolioLedgerV1, i: &NduPreferenceIntentV1) {
    let m = mapping(&i.payload);
    let binding = must(l.external_preference_origin_binding(&auth.owner, &m, i));
    let signed = auth.sign(binding);
    let reader = Reader::new(i, Fault::None);
    let mut work = NduPreferenceWorkV1::default();
    must(l.bind_external_preference_origin_v1(
        &mut auth.owner,
        m,
        NduPreferenceUseV1 {
            intent: i,
            signed: &signed,
            reader: &reader,
            control: &control(),
            work: &mut work,
        },
    ));
    assert_eq!((work.charged_units(), work.owner_entries()), (COPY_WORK, 1));
    assert_eq!((work.read_attempts(), work.read_returns()), (1, 1));
    assert_eq!(reader.calls(), (1, 1));
    assert!(work.claimed_token_witness_sha256().is_some());
    assert_eq!(work.consumer_entries(), 1);
}

#[path = "modality_portfolio_preference_regression_tests.rs"]
mod regression;

#[path = "modality_portfolio_preference_graph_tests.rs"]
mod graph_integration;
