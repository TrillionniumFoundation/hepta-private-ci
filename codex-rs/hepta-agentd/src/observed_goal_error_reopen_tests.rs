//! Reopen the exact retained development owners without private keys, genesis
//! recreation, recaptured anchors, renewed source grants or a replacement realm.

use super::*;

impl Realm {
    pub async fn open_retained(root: &Path, parent: &ObservedGoalErrorModelV1) -> TestResult<Self> {
        let control = root.join("separate-control");
        let public: serde_json::Value = serde_json::from_slice(&std::fs::read(
            control.join("original-learning-trust-public.json"),
        )?)?;
        let created = public["created_at"]
            .as_u64()
            .ok_or("original realm time missing")?;
        let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            "observed-test-clock".into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(600),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
            Arc::new(FileAuthorityFrontierStoreV1::open(
                File::open(control.join("clock"))?,
                "observed-test-clock".into(),
            )?),
        )?);
        let admin = Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("registry-state"),
            "observed-test-admin".into(),
            clock.clone(),
            Arc::new(FileAuthorityFrontierStoreV1::open(
                File::open(control.join("registry"))?,
                "observed-test-admin".into(),
            )?),
        )?);
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000763")?;
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            Sha256Digest::for_bytes(b"observed-test-workspace"),
        );
        let layout = HeptaFleetRoot::parse(root.join("data/fleet"))?
            .layout()
            .agent(&agent);
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "observed-test-operator".into(),
            registry_owner_id: "observed-test-admin".into(),
            owner_epoch: 1,
            cut_owner_id: "observed-test-cut".into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: observed_goal_error_parameter_scope_v1(parent)?,
        };
        let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            scope,
            admin.verifier(),
            clock.clone(),
            "observed-test-memory",
            /*revision*/ 1,
        )?);
        let cut = Arc::new(FileAuthorityFrontierStoreV1::open(
            File::open(control.join("cut"))?,
            "observed-test-cut".into(),
        )?);
        let memory = Arc::new(HostCurrentCutMemoryV1::open_current(&layout, authority, cut).await?);
        let root_trust = LearningTrustRootV1 {
            root_id: id("observed-test-root"),
            scope_digest: digest("observed-test-scope"),
            verifying_key: serde_json::from_value::<Vec<u8>>(public["root_verifying_key"].clone())?
                .try_into()
                .map_err(|_| "root public key length")?,
            valid_from: created - 2,
            expires_at: created + 600_000,
            revoked_at: None,
        };
        let mut signers = Vec::new();
        for value in public["signers"]
            .as_array()
            .ok_or("original public signers absent")?
        {
            let name = value["principal_id"]
                .as_str()
                .ok_or("principal id absent")?;
            let role = match name {
                "observed-generator" => LearningEvidenceRoleV1::Generator,
                "observed-observer" => LearningEvidenceRoleV1::Observer,
                "observed-evaluator" => LearningEvidenceRoleV1::Evaluator,
                _ => return Err("unknown original development role".into()),
            };
            let key: [u8; 32] = serde_json::from_value::<Vec<u8>>(value["verifying_key"].clone())?
                .try_into()
                .map_err(|_| "role public key length")?;
            signers.push(TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: id(name),
                    credential_chain_digest: digest(&format!("{name}-enrollment")),
                    signing_key_digest: Digest32::of_bytes(&key),
                    scope_digest: digest("observed-test-scope"),
                    authority_epoch: 1,
                    authenticated_at: created - 1,
                    expires_at: created + 600_000,
                },
                controller_id: id(&format!("{name}-component")),
                verifying_key: key,
                roles: vec![role],
                revoked_at: None,
            });
        }
        let signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("observed-test-trust"),
                generation: 1,
                effective_at: created - 1,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: digest("observed-test-scope"),
                    objective_digest: digest("observed-test-objective"),
                    authority_epoch: 1,
                    signers,
                },
            },
            root_id: root_trust.root_id.clone(),
            issued_at: created - 1,
            expires_at: created + 600_000,
            signature: serde_json::from_value::<Vec<u8>>(public["distribution_signature"].clone())?
                .try_into()
                .map_err(|_| "root signature length")?,
        };
        if signed.signing_bytes()?
            != serde_json::from_value::<Vec<u8>>(public["distribution_payload"].clone())?
        {
            return Err("original learning trust descriptor changed".into());
        }
        let now = clock.now_unix_ms()?;
        let trust = activate_learning_trust(&root_trust, signed, None, now)?;
        let binding = digest("observed-test-ledger");
        let file = |name| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(control.join("ledger").join(name))
        };
        let witness = LedgerWitnessStore::recover(file("witness")?, binding)?;
        let original_frontier = witness.frontier()?;
        let ledger = DurableLedger::recover(
            file("events")?,
            binding,
            64,
            LedgerRecovery::Acknowledged(original_frontier.anchor),
        )?;
        let writer = LedgerWriter::from_durable(
            ledger,
            witness,
            trust,
            &File::open(control.join("ledger"))?,
            &File::open(control.join("ledger"))?,
        )?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let access = CognitiveAccess::agent_private(agent);
        let source = Arc::new(ObservedGoalErrorSourceOwnerV1::new(
            memory.clone(),
            access.clone(),
            learning.clone(),
            clock.clone(),
        )?);
        Ok(Self {
            _temp: None,
            root: root.to_path_buf(),
            memory,
            admin,
            clock,
            access,
            consumer,
            learning,
            source,
            now,
            roles: vec![],
        })
    }
}
