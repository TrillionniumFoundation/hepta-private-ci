//! Public enrollment originals for a newly created, explicitly named research
//! domain. These bytes cannot choose the external root/public-key pin on reopen.
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use serde::Serialize;
type Result<T> = crate::SemanticPredictionResultV1<T>;

#[derive(Clone,Copy)]
pub(super) enum EnrollmentProfile { ProgramLearning, IndependentSelection }
impl EnrollmentProfile {
    fn schema(self) -> &'static str { match self {
        Self::ProgramLearning=>"hepta.research-learning-namespace.v1",
        Self::IndependentSelection=>"hepta.research-learning-namespace.independent-selector.v2",
    }}
    pub(super) fn labels(self) -> &'static [&'static str] { match self {
        Self::ProgramLearning=>&["generator","observer","evaluator"],
        Self::IndependentSelection=>&["generator","observer","evaluator","selector"],
    }}
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Identity {
    pub(super) schema: String,
    pub(super) namespace: String,
    pub(super) purpose_sha256: String,
    pub(super) objective_sha256: String,
    pub(super) scope_sha256: String,
    pub(super) root_public_key: Vec<u8>,
    pub(super) issued_at_unix_ms: u64,
    pub(super) expires_at_unix_ms: u64,
    pub(super) enrollments: Vec<Enrollment>,
    pub(super) distribution_signature: Vec<u8>,
}
#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Enrollment {
    payload_utf8: String,
    signature: Vec<u8>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RoleIdentity {
    schema: String,
    namespace: String,
    role: String,
    principal_id: String,
    controller_id: String,
    scope_sha256: String,
    objective_sha256: String,
    public_key: Vec<u8>,
    issued_at_unix_ms: u64,
    expires_at_unix_ms: u64,
}

pub(super) fn role(label: &str) -> Result<LearningEvidenceRoleV1> {
    match label {
        "generator" => Ok(LearningEvidenceRoleV1::Generator),
        "observer" => Ok(LearningEvidenceRoleV1::Observer),
        "evaluator" => Ok(LearningEvidenceRoleV1::Evaluator),
        "selector" => Ok(LearningEvidenceRoleV1::Selector),
        _ => Err("role is outside the explicit research enrollment profiles".into()),
    }
}
fn id(namespace: &str, name: &str) -> Result<StableId> {
    Ok(StableId::new(format!("{namespace}:{name}"))?)
}
fn enrollment_payload(bytes: &[u8]) -> Result<Vec<u8>> {
    let mut output = b"hepta.research-learning-root-enrollment.v1\0".to_vec();
    output.extend_from_slice(&u64::try_from(bytes.len())?.to_le_bytes());
    output.extend_from_slice(bytes);
    Ok(output)
}

impl Identity {
    pub(super) fn new(
        namespace: String,
        purpose: Digest32,
        objective: Digest32,
        scope: Digest32,
        now: u64,
        expires: u64,
        root: &SigningKey,
        profile: EnrollmentProfile,
    ) -> Self {
        Self {
            schema: profile.schema().into(),
            namespace,
            purpose_sha256: purpose.to_string(),
            objective_sha256: objective.to_string(),
            scope_sha256: scope.to_string(),
            root_public_key: root.verifying_key().to_bytes().to_vec(),
            issued_at_unix_ms: now,
            expires_at_unix_ms: expires,
            enrollments: Vec::new(),
            distribution_signature: Vec::new(),
        }
    }
    pub(super) fn enroll(
        &mut self,
        label: &str,
        key: &SigningKey,
        root: &SigningKey,
    ) -> Result<()> {
        role(label)?;
        let value = RoleIdentity {
            schema: "hepta.research-learning-role-enrollment.v1".into(),
            namespace: self.namespace.clone(),
            role: label.into(),
            principal_id: id(&self.namespace, label)?.to_string(),
            controller_id: id(&self.namespace, &format!("{label}-component"))?.to_string(),
            scope_sha256: self.scope_sha256.clone(),
            objective_sha256: self.objective_sha256.clone(),
            public_key: key.verifying_key().to_bytes().to_vec(),
            issued_at_unix_ms: self.issued_at_unix_ms,
            expires_at_unix_ms: self.expires_at_unix_ms,
        };
        let payload_utf8 = serde_json::to_string(&value)?;
        let signature = root
            .sign(&enrollment_payload(payload_utf8.as_bytes())?)
            .to_bytes()
            .to_vec();
        self.enrollments.push(Enrollment {
            payload_utf8,
            signature,
        });
        Ok(())
    }
    fn profile(&self) -> Result<EnrollmentProfile> {
        match self.schema.as_str() {
            "hepta.research-learning-namespace.v1"=>Ok(EnrollmentProfile::ProgramLearning),
            "hepta.research-learning-namespace.independent-selector.v2"=>Ok(EnrollmentProfile::IndependentSelection),
            _=>Err("unknown complete research enrollment profile".into()),
        }
    }
    fn signers(&self) -> Result<Vec<TrustedLearningSignerV1>> {
        let root = VerifyingKey::from_bytes(&self.root_public_key.as_slice().try_into()?)?;
        let labels = self.profile()?.labels();
        if self.enrollments.len() != labels.len() {
            return Err("exact roles of the original enrolled profile required".into());
        }
        let mut signers = Vec::new();
        let mut keys = std::collections::BTreeSet::new();
        keys.insert(self.root_public_key.clone());
        for (enrollment, &label) in
            self.enrollments
                .iter()
                .zip(labels)
        {
            let value: RoleIdentity = serde_json::from_str(&enrollment.payload_utf8)?;
            if serde_json::to_string(&value)? != enrollment.payload_utf8
                || value.schema != "hepta.research-learning-role-enrollment.v1"
                || value.namespace != self.namespace
                || value.role != label
                || value.principal_id != id(&self.namespace, label)?.as_str()
                || value.controller_id
                    != id(&self.namespace, &format!("{label}-component"))?.as_str()
                || value.scope_sha256 != self.scope_sha256
                || value.objective_sha256 != self.objective_sha256
                || value.issued_at_unix_ms != self.issued_at_unix_ms
                || value.expires_at_unix_ms != self.expires_at_unix_ms
                || !keys.insert(value.public_key.clone())
            {
                return Err(
                    "signed research enrollment identity, clock or role separation differs".into(),
                );
            }
            let payload = enrollment_payload(enrollment.payload_utf8.as_bytes())?;
            root.verify_strict(
                &payload,
                &Signature::from_bytes(&enrollment.signature.as_slice().try_into()?),
            )?;
            let verifying_key: [u8; 32] = value
                .public_key
                .try_into()
                .map_err(|_| "research role key length")?;
            let mut credential = b"hepta.research-learning-root-and-role-credential.v1\0".to_vec();
            for part in [
                self.root_public_key.as_slice(),
                payload.as_slice(),
                enrollment.signature.as_slice(),
            ] {
                credential.extend_from_slice(&u64::try_from(part.len())?.to_le_bytes());
                credential.extend_from_slice(part);
            }
            signers.push(TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: StableId::new(value.principal_id)?,
                    credential_chain_digest: Digest32::of_bytes(&credential),
                    signing_key_digest: Digest32::of_bytes(&verifying_key),
                    scope_digest: self.scope_sha256.parse()?,
                    authority_epoch: 1,
                    authenticated_at: self.issued_at_unix_ms,
                    expires_at: self.expires_at_unix_ms,
                },
                controller_id: StableId::new(value.controller_id)?,
                verifying_key,
                roles: vec![role(label)?],
                revoked_at: None,
            });
        }
        Ok(signers)
    }
    pub(super) fn root(&self, expected_key: [u8; 32]) -> Result<LearningTrustRootV1> {
        self.profile()?;
        if !self.namespace.starts_with("research:")
            || self.namespace.len() > 80
            || self.root_public_key.as_slice() != expected_key.as_slice()
            || self.issued_at_unix_ms == 0
            || self.expires_at_unix_ms <= self.issued_at_unix_ms
            || self.expires_at_unix_ms - self.issued_at_unix_ms > 3_600_000
        {
            return Err(
                "explicit fresh research root, scope and bounded authority window required".into(),
            );
        }
        let purpose: Digest32 = self.purpose_sha256.parse()?;
        let objective: Digest32 = self.objective_sha256.parse()?;
        let scope: Digest32 = self.scope_sha256.parse()?;
        if purpose.is_zero() || objective.is_zero() || scope.is_zero() {
            return Err("research domain digests must be nonzero".into());
        }
        Ok(LearningTrustRootV1 {
            root_id: id(&self.namespace, "root")?,
            scope_digest: scope,
            verifying_key: expected_key,
            valid_from: self.issued_at_unix_ms,
            expires_at: self.expires_at_unix_ms,
            revoked_at: None,
        })
    }
    fn unsigned_distribution(&self) -> Result<SignedLearningTrustDistributionV1> {
        Ok(SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id(&self.namespace, "distribution-1")?,
                generation: 1,
                effective_at: self.issued_at_unix_ms,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: self.scope_sha256.parse()?,
                    objective_digest: self.objective_sha256.parse()?,
                    authority_epoch: 1,
                    signers: self.signers()?,
                },
            },
            root_id: id(&self.namespace, "root")?,
            issued_at: self.issued_at_unix_ms,
            expires_at: self.expires_at_unix_ms,
            signature: [0; 64],
        })
    }
    pub(super) fn sign_distribution(&mut self, root: &SigningKey) -> Result<()> {
        self.root(root.verifying_key().to_bytes())?;
        let value = self.unsigned_distribution()?;
        self.distribution_signature = root.sign(&value.signing_bytes()?).to_bytes().to_vec();
        Ok(())
    }
    pub(super) fn activate(
        &self,
        expected_key: [u8; 32],
        now: u64,
    ) -> Result<ActivatedLearningTrustV1> {
        let root = self.root(expected_key)?;
        let mut signed = self.unsigned_distribution()?;
        signed.signature = self.distribution_signature.as_slice().try_into()?;
        Ok(activate_learning_trust(&root, signed, None, now)?)
    }
    pub(super) fn role_public_key(&self, label: &str) -> Result<[u8; 32]> {
        let expected = role(label)?;
        let selected = self
            .signers()?
            .into_iter()
            .find(|value| value.roles == vec![expected])
            .ok_or("role absent from actual root enrollment")?;
        Ok(selected.verifying_key)
    }
    pub(super) fn principal_id(&self, label: &str) -> Result<StableId> {
        role(label)?;
        id(&self.namespace, label)
    }
}
