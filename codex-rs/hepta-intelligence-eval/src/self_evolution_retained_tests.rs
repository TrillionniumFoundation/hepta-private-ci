//! Original retained-admission regressions with synthetic trusted actors.
use super::*;
use super::tests::{digest, generation, id, principal, receipt, signed};
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum SelectorRevocation {
    NotRevoked,
    At(u64),
}

fn selected_fixture(
        revocation: SelectorRevocation,
    ) -> (
        VerifiedSelfEvolutionSelectionV1,
        LearningEvidenceVerifierV1,
        [ed25519_dalek::SigningKey; 4],
    ) {
        use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
        use codex_hepta_learning_ledger::TrustedLearningSignerV1;
        use ed25519_dalek::SigningKey;

        let scope = digest("selection-scope");
        let roles = [
            (
                "generator",
                "controller-generator",
                LearningEvidenceRoleV1::Generator,
                11_u8,
            ),
            (
                "evaluator",
                "controller-evaluator",
                LearningEvidenceRoleV1::Evaluator,
                22_u8,
            ),
            (
                "observer",
                "controller-observer",
                LearningEvidenceRoleV1::Observer,
                33_u8,
            ),
            (
                "selector",
                "controller-selector",
                LearningEvidenceRoleV1::Selector,
                44_u8,
            ),
        ];
        let keys = roles.map(|(_, _, _, seed)| SigningKey::from_bytes(&[seed; 32]));
        let signers = roles
            .iter()
            .zip(keys.iter())
            .map(
                |((name, controller, role, _), key)| TrustedLearningSignerV1 {
                    principal: principal(name, scope, key),
                    controller_id: id(controller),
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![*role],
                    revoked_at: if *role == LearningEvidenceRoleV1::Selector {
                        match revocation {
                            SelectorRevocation::NotRevoked => None,
                            SelectorRevocation::At(at) => Some(at),
                        }
                    } else {
                        None
                    },
                },
            )
            .collect();
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: scope,
            objective_digest: digest("objective"),
            authority_epoch: 7,
            signers,
        })
        .expect("trust");

        let generator = verifier
            .verify(
                LearningEvidenceRoleV1::Generator,
                &signed(
                    &verifier,
                    &keys[0],
                    "generator",
                    LearningEvidenceRoleV1::Generator,
                    b"generator",
                ),
                b"generator",
                /*now*/ 50,
            )
            .expect("generator");
        let evaluator = verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &signed(
                    &verifier,
                    &keys[1],
                    "evaluator",
                    LearningEvidenceRoleV1::Evaluator,
                    b"evaluator",
                ),
                b"evaluator",
                /*now*/ 50,
            )
            .expect("evaluator");
        let observer = verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                &signed(
                    &verifier,
                    &keys[2],
                    "observer",
                    LearningEvidenceRoleV1::Observer,
                    b"observer",
                ),
                b"observer",
                /*now*/ 50,
            )
            .expect("observer");

        let mut admitted_receipt = receipt();
        admitted_receipt.evaluation_trust_digest = verifier.trust_digest();
        let prepared = PreparedSelfEvolutionSelectionV1 {
            product_qualification: None,
            candidate_binding: None,
            receipt: admitted_receipt,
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
        let selector_payload =
            selection_signing_payload_v2(prepared.receipt()).expect("selection payload");
        let selector_evidence = signed(
            &verifier,
            &keys[3],
            "selector",
            LearningEvidenceRoleV1::Selector,
            &selector_payload,
        );
        let selected = admit_self_evolution_selection_v1(
            prepared,
            &selector_evidence,
            &verifier,
            /*now*/ 50,
        )
        .expect("independent selection");
        (selected, verifier, keys)
    }

#[test]
fn retained_selection_rechecks_signed_role_lifetimes_before_late_consumption() {
        let (selected, _, _) = selected_fixture(SelectorRevocation::NotRevoked);
        assert!(selected.validate_at(/*now*/ 50).is_ok());
        assert!(selected.validate_at(/*now*/ 90).is_ok());
        assert!(selected.validate_at(/*now*/ 19).is_err());
        assert!(selected.validate_at(/*now*/ 91).is_err());
        // Cloning the opaque admission retains its original validity bound.
        assert!(selected.validate_at(/*now*/ 91).is_err());
    }

#[test]
fn retained_selection_checks_revocation_already_present_in_admitted_trust() {
        let (selected, _, _) = selected_fixture(SelectorRevocation::At(80));
        assert!(selected.validate_at(/*now*/ 79).is_ok());
        assert!(selected.validate_at(/*now*/ 80).is_err());
        assert!(selected.validate_at(/*now*/ 81).is_err());
    }

#[test]
fn selector_and_rollback_are_opaque_independent_admissions() {
        let (selected, verifier, keys) = selected_fixture(SelectorRevocation::NotRevoked);
        assert_eq!(selected.selector_id(), &id("selector"));

        let regression = digest("observed-regression");
        let rollback_payload =
            rollback_signing_payload_v1(&selected, regression).expect("rollback payload");
        let rollback_evidence = signed(
            &verifier,
            &keys[1],
            "evaluator",
            LearningEvidenceRoleV1::Evaluator,
            &rollback_payload,
        );
        let rollback = admit_self_evolution_rollback_v1(
            &selected,
            regression,
            &rollback_evidence,
            &verifier,
            /*now*/ 50,
        )
        .expect("independent rollback");
        assert_eq!(rollback.rollback_generation(), generation(/*value*/ 9));
        assert_eq!(rollback.evaluator_id(), &id("evaluator"));
        assert!(rollback.validate_at(/*now*/ 90).is_ok());
        assert!(rollback.validate_at(/*now*/ 91).is_err());
    }
