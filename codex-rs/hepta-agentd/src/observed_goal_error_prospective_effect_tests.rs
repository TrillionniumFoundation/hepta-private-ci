//! Separately keyed actual development issuer. It enrolls one exact sampled
//! original Decision after preparation; no other binding can receive a grant.
use super::*;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use std::collections::BTreeSet;
use std::sync::Mutex;

pub(crate) struct ProspectiveIssuer {
    key: SigningKey,
    clock: Arc<dyn AuthorityClock>,
    learning: Arc<IntuitionPolicyLearningSink>,
    exact: Mutex<Option<(FinalUseBinding, StableId, StableId, Digest32)>>,
}

impl ProspectiveIssuer {
    pub(crate) fn open(realm: &Realm) -> TestResult<(FinalUseAuthority, Arc<Self>)> {
        let key = fresh_key()?;
        let signer = "observed-prospective-effect-issuer";
        let head = FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let frontier = realm
            .root
            .join("separate-control/prospective-effect-frontier");
        directory(&frontier)?;
        let authority = FinalUseAuthority::open_state_dir_with_trust(
            &realm.root.join("separate-control/prospective-effect-state"),
            signer.into(),
            key.verifying_key().to_bytes(),
            head.clone(),
            realm.clock.clone(),
            Arc::new(FileAuthorityFrontierStoreV1::create(
                File::open(frontier)?,
                signer.into(),
                FinalUseFrontier::for_initial_head(&head)?,
            )?),
        )?;
        crate::cell_semantic_process::write_new(
            &realm
                .root
                .join("separate-control/prospective-effect-public.json"),
            &serde_json::to_vec(
                &serde_json::json!({"signer_id":signer,"public_key":key.verifying_key().to_bytes().to_vec(),"scope":"one original sampled registered pure program; no model qualification"}),
            )?,
        )?;
        Ok((
            authority,
            Arc::new(Self {
                key,
                clock: realm.clock.clone(),
                learning: realm.learning.clone(),
                exact: Mutex::new(None),
            }),
        ))
    }
    pub(crate) fn authorize_exact(&self, action: &PreparedProspectiveProgramV1) -> TestResult {
        self.learning
            .with_writer(|w| action.require_current_decision(w))??;
        let binding = action.final_use_binding()?;
        let mut exact = self.exact.lock().map_err(|_| "issuer poisoned")?;
        if exact.is_some() {
            return Err("issuer already bound a sampled action".into());
        }
        *exact = Some((
            binding,
            action.original.decision.record_id.clone(),
            action.original.decision.episode_id.clone(),
            action.decision_event,
        ));
        Ok(())
    }
}

impl AgentdFinalUseGrantProvider for ProspectiveIssuer {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        let issue = || -> TestResult<_> {
            let guard = self.exact.lock().map_err(|_| "issuer poisoned")?;
            let (expected, record, episode, event) = guard
                .as_ref()
                .ok_or("sampled action has not been independently authorized")?;
            if binding != expected {
                return Err("prospective issuer refused substituted effect scope or action".into());
            }
            self.learning.with_writer(|w| -> TestResult<_> {
                w.verify_active_decision_binding(record, episode)?;
                if !w
                    .snapshot()?
                    .records()
                    .iter()
                    .any(|r| r.event_digest == *event)
                {
                    return Err("original prospective Decision disappeared".into());
                }
                Ok(())
            })??;
            let now = self.clock.now_unix_ms()?;
            let mut nonce = [0; 32];
            File::open("/dev/urandom")?.read_exact(&mut nonce)?;
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: "observed-prospective-effect-issuer".into(),
                authority_epoch: 1,
                grant_id: format!("prospective-effect:{}", Digest32::of_bytes(&nonce)),
                nonce,
                binding: binding.clone(),
                not_before_unix_ms: now.saturating_sub(1000),
                expires_at_unix_ms: now + 30_000,
            };
            let signature = self.key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
            Ok(SignedFinalUseGrant { grant, signature })
        };
        issue().map_err(|e| AgentdError::Invalid(format!("actual prospective issuer: {e}")))
    }
}
