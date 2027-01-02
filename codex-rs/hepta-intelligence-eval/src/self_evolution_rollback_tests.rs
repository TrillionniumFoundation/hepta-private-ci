//! Actual signature/role admission regressions using synthetic trusted actors.
//! They do not establish independent real operators or learning efficacy.

use super::tests::digest;
use super::tests::generation;
use super::tests::id;
use super::tests::principal;
use super::tests::receipt;
use super::tests::signed;
use super::*;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

const NAMES: [&str; 9] = [
    "generator",
    "evaluator",
    "observer",
    "selector",
    "generator-alias",
    "observer-alias",
    "fresh-evaluator",
    "generator-key-alias",
    "observer-credential-alias",
];

struct Fixture {
    verifier: LearningEvidenceVerifierV1,
    keys: [SigningKey; 9],
    selected: VerifiedSelfEvolutionSelectionV1,
}

impl Fixture {
    fn new(source_expires_at: u64) -> Self {
        let scope = digest("selection-scope");
        let keys =
            [11, 22, 33, 44, 55, 66, 77, 11, 88].map(|seed| SigningKey::from_bytes(&[seed; 32]));
        let roles = [
            LearningEvidenceRoleV1::Generator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Observer,
            LearningEvidenceRoleV1::Selector,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Evaluator,
        ];
        let controllers = [
            "g",
            "e",
            "o",
            "s",
            "g",
            "o",
            "fresh",
            "key-alias",
            "credential-alias",
        ];
        let signers = (0..NAMES.len())
            .map(|index| {
                let mut allowed = vec![roles[index]];
                if roles[index] != LearningEvidenceRoleV1::Evaluator {
                    allowed.push(LearningEvidenceRoleV1::Evaluator);
                }
                let mut source_principal = principal(NAMES[index], scope, &keys[index]);
                if index == 0 || index == 2 {
                    source_principal.expires_at = source_expires_at;
                }
                if index == 8 {
                    source_principal.credential_chain_digest = digest("observer-credential");
                }
                TrustedLearningSignerV1 {
                    principal: source_principal,
                    controller_id: id(controllers[index]),
                    verifying_key: keys[index].verifying_key().to_bytes(),
                    roles: allowed,
                    revoked_at: None,
                }
            })
            .collect();
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: scope,
            objective_digest: digest("objective"),
            authority_epoch: 7,
            signers,
        })
        .unwrap_or_else(|error| {
            panic!("trust permits actors to hold more than one protocol role: {error:?}")
        });
        let verified = [0, 1, 2].map(|index| {
            let mut evidence = signed(
                &verifier,
                &keys[index],
                NAMES[index],
                roles[index],
                b"source",
            );
            if index == 0 || index == 2 {
                evidence.expires_at = evidence.expires_at.min(source_expires_at);
                evidence.signature = keys[index].sign(&evidence.signing_bytes()).to_bytes();
            }
            verifier
                .verify(roles[index], &evidence, b"source", /*now*/ 50)
                .unwrap_or_else(|error| panic!("source role: {error:?}"))
        });
        let [generator, evaluator, observer] = verified;
        let mut receipt = receipt();
        receipt.evaluation_trust_digest = verifier.trust_digest();
        let prepared = PreparedSelfEvolutionSelectionV1 {
            product_qualification: None,
            candidate_binding: None,
            receipt,
            generator,
            evaluator,
            observer,
            snapshot_ids: Vec::new(),
            timing: LongitudinalTimeEvidenceV1 {
                frozen_unix_micros: 10,
                windows: Vec::new(),
                observer: signed(
                    &verifier,
                    &keys[2],
                    "observer",
                    LearningEvidenceRoleV1::Observer,
                    b"fixture timing",
                ),
            },
        };
        let selector_payload = selection_signing_payload_v1(prepared.receipt())
            .unwrap_or_else(|error| panic!("payload: {error:?}"));
        let selector = signed(
            &verifier,
            &keys[3],
            NAMES[3],
            LearningEvidenceRoleV1::Selector,
            &selector_payload,
        );
        let selected =
            admit_self_evolution_selection_v1(prepared, &selector, &verifier, /*now*/ 50)
                .unwrap_or_else(|error| panic!("all original roles are independent: {error:?}"));
        Self {
            verifier,
            keys,
            selected,
        }
    }

    fn rollback(
        &self,
        signer_index: usize,
        now: u64,
    ) -> Result<VerifiedSelfEvolutionRollbackV1, SelfEvolutionSelectionError> {
        let regression = digest("observed-regression");
        let payload = rollback_signing_payload_v1(&self.selected, regression)
            .unwrap_or_else(|error| panic!("payload: {error:?}"));
        let evidence = signed(
            &self.verifier,
            &self.keys[signer_index],
            NAMES[signer_index],
            LearningEvidenceRoleV1::Evaluator,
            &payload,
        );
        admit_self_evolution_rollback_v1(&self.selected, regression, &evidence, &self.verifier, now)
    }
}

#[test]
fn generator_observer_and_selector_cannot_switch_roles_to_authorize_rollback() {
    let fixture = Fixture::new(/*source_expires_at*/ 100);
    for signer in [0, 2, 3] {
        assert!(
            matches!(
                fixture.rollback(signer, /*now*/ 50),
                Err(SelfEvolutionSelectionError::Evidence(_))
            ),
            "{} must remain separate from rollback evaluation",
            NAMES[signer]
        );
    }
}

#[test]
fn distinct_keys_and_principals_do_not_hide_a_shared_source_controller() {
    let fixture = Fixture::new(/*source_expires_at*/ 100);
    for signer in [4, 5] {
        assert!(
            matches!(
                fixture.rollback(signer, /*now*/ 50),
                Err(SelfEvolutionSelectionError::Evidence(
                    SignedEvidenceError::ControllerCollision
                ))
            ),
            "{} shares the original source controller",
            NAMES[signer]
        );
    }
}

#[test]
fn original_or_fresh_independent_evaluator_can_rollback() {
    let fixture = Fixture::new(/*source_expires_at*/ 100);
    for signer in [1, 6] {
        let rollback = fixture
            .rollback(signer, /*now*/ 50)
            .unwrap_or_else(|error| panic!("independent rollback: {error:?}"));
        assert_eq!(rollback.evaluator_id(), &id(NAMES[signer]));
        assert_eq!(rollback.rollback_generation(), generation(/*value*/ 9));
        assert_eq!(
            rollback.selection().selection_digest(),
            fixture.selected.selection_digest()
        );
    }
}

#[test]
fn historical_source_expiry_neither_blocks_independent_rollback_nor_erases_controller() {
    let fixture = Fixture::new(/*source_expires_at*/ 60);
    for signer in [1, 6] {
        let rollback = fixture
            .rollback(signer, /*now*/ 70)
            .unwrap_or_else(|error| panic!("fresh evaluator after source expiry: {error:?}"));
        assert_eq!(rollback.evaluator_id(), &id(NAMES[signer]));
    }
    for signer in [4, 5] {
        assert!(matches!(
            fixture.rollback(signer, /*now*/ 70),
            Err(SelfEvolutionSelectionError::Evidence(
                SignedEvidenceError::ControllerCollision
            ))
        ));
    }
}

#[test]
fn new_principal_and_controller_do_not_hide_source_keys_or_credentials() {
    let fixture = Fixture::new(/*source_expires_at*/ 100);
    for signer in [7, 8] {
        assert!(matches!(
            fixture.rollback(signer, /*now*/ 50),
            Err(SelfEvolutionSelectionError::Evidence(
                SignedEvidenceError::Principal(CausalV2Error::RoleCollision(_))
            ))
        ));
    }
}
