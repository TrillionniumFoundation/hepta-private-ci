    use super::*;

    use codex_hepta_types::Generation;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    use crate::TrustedArtifactSignerV1;

    fn id(value: &str) -> StableId {
        StableId::new(value.to_owned()).expect("stable id")
    }

    fn owner_trust() -> ArtifactOwnerTrustV1 {
        let writer = SigningKey::from_bytes(&[7_u8; 32]);
        let head = SigningKey::from_bytes(&[8_u8; 32]);
        let signer = |name: &str, key: &SigningKey| TrustedArtifactSignerV1 {
            signer_id: id(name),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 9,
            valid_from: 1,
            expires_at: 1_000,
            revoked_at: None,
        };
        ArtifactOwnerTrustV1 {
            registry_id: id("registry"),
            withdrawal_scope_digest: Digest32::of_bytes(b"scope"),
            minimum_registry_generation: Generation::new(1).expect("generation"),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer("writer", &writer)],
            head_signers: vec![signer("head", &head)],
        }
    }

    fn policy(key: &SigningKey) -> LearningArtifactHostAccessPolicyV1 {
        LearningArtifactHostAccessPolicyV1 {
            policy_id: id("host-policy"),
            generation: 1,
            minimum_authority_epoch: 1,
            principals: vec![TrustedLearningArtifactHostPrincipalV1 {
                principal_id: id("operator"),
                verifying_key: key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 9,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at: None,
                allowed_actions: vec![LearningArtifactHostActionV1::Publish],
            }],
        }
    }

    #[test]
    fn signed_command_is_action_and_request_bound() {
        let key = SigningKey::from_bytes(&[9_u8; 32]);
        let verifier = LearningArtifactHostAccessVerifierV1::new(policy(&key), &owner_trust())
            .expect("verifier");
        let request_digest = Digest32::of_bytes(b"request");
        let mut command = SignedLearningArtifactHostCommandV1 {
            command_id: id("command"),
            policy_id: id("host-policy"),
            policy_generation: 1,
            principal_id: id("operator"),
            action: LearningArtifactHostActionV1::Publish,
            request_digest,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: 10,
            expires_at: 20,
            signature: [0; 64],
        };
        command.signature = key.sign(&command.signing_bytes()).to_bytes();
        let verified = verifier
            .verify(
                &command,
                LearningArtifactHostActionV1::Publish,
                request_digest,
                15,
            )
            .expect("verify");
        assert_eq!(verified.command_id(), &id("command"));
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(
            verifier.verify(
                &command,
                LearningArtifactHostActionV1::Publish,
                Digest32::of_bytes(b"other"),
                15,
            ),
            Err(LearningArtifactHostAccessError::CommandContext)
        );
    }

    #[test]
    fn host_keys_must_be_separate_from_owner_keys() {
        let owner = owner_trust();
        let collision = SigningKey::from_bytes(&[7_u8; 32]);
        assert_eq!(
            LearningArtifactHostAccessVerifierV1::new(policy(&collision), &owner)
                .expect_err("collision"),
            LearningArtifactHostAccessError::AuthorityKeyCollision
        );
    }
