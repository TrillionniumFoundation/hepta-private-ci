//! Exact original bytes; no private keys, new signatures, effects or live grants.
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use std::path::Path;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
pub fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub fn pinned(root: &Path, path: &str, sha: &str) -> Result<Vec<u8>> {
    let bytes = std::fs::read(root.join(path))?;
    assert_eq!(Digest32::of_bytes(&bytes).to_string(), sha);
    Ok(bytes)
}
fn array<const N: usize>(value: &Value) -> Result<[u8; N]> {
    serde_json::from_value::<Vec<u8>>(value.clone())?
        .try_into()
        .map_err(|_| "array length".into())
}
pub fn original_trust(root: &Path) -> Result<ActivatedLearningTrustV1> {
    let value: Value = serde_json::from_slice(&pinned(
        root,
        "realm/separate-control/original-learning-trust-public.json",
        "f1125a9fc42054ea9fa39c03f717b55bfc40b369a0e371ad329cecc98358d718",
    )?)?;
    let created = value["created_at"].as_u64().ok_or("created missing")?;
    let root = LearningTrustRootV1 {
        root_id: id("observed-test-root"),
        scope_digest: digest("observed-test-scope"),
        verifying_key: array(&value["root_verifying_key"])?,
        valid_from: created - 2,
        expires_at: created + 600_000,
        revoked_at: None,
    };
    let mut signers = Vec::new();
    for signer in value["signers"].as_array().ok_or("signers missing")? {
        let name = signer["principal_id"].as_str().ok_or("principal missing")?;
        let role = match name {
            "observed-generator" => LearningEvidenceRoleV1::Generator,
            "observed-observer" => LearningEvidenceRoleV1::Observer,
            "observed-evaluator" => LearningEvidenceRoleV1::Evaluator,
            _ => return Err("unknown original role".into()),
        };
        let key = array(&signer["verifying_key"])?;
        signers.push(TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(&format!("{name}-enrollment")),
                signing_key_digest: Digest32::of_bytes(&key),
                scope_digest: root.scope_digest,
                authority_epoch: 1,
                authenticated_at: created - 1,
                expires_at: root.expires_at,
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
                scope_digest: root.scope_digest,
                objective_digest: digest("observed-test-objective"),
                authority_epoch: 1,
                signers,
            },
        },
        root_id: root.root_id.clone(),
        issued_at: created - 1,
        expires_at: root.expires_at,
        signature: array(&value["distribution_signature"])?,
    };
    let original: Vec<u8> = serde_json::from_value(value["distribution_payload"].clone())?;
    assert_eq!(signed.signing_bytes()?, original);
    // This explicit historical instant proves original authenticity only.
    // The caller MUST separately check real wall time and expect HOLD.
    Ok(activate_learning_trust(&root, signed, None, created)?)
}

pub struct OriginalSignature {
    pub signed: SignedLearningEvidenceV1,
    pub payload: Vec<u8>,
}
impl OriginalSignature {
    pub fn authentication_digest(&self) -> Digest32 {
        Digest32::of_parts(&[&self.signed.signing_bytes(), &self.signed.signature])
    }
}
fn take<const N: usize>(input: &mut &[u8]) -> [u8; N] {
    let (head, tail) = input.split_at(N);
    *input = tail;
    head.try_into().unwrap()
}
fn read_id(input: &mut &[u8]) -> Result<StableId> {
    let length = usize::try_from(u64::from_be_bytes(take(input)))?;
    if length > 1024 || length > input.len() {
        return Err("ID bound".into());
    }
    let (head, tail) = input.split_at(length);
    *input = tail;
    Ok(StableId::new(std::str::from_utf8(head)?)?)
}
pub fn signatures(root: &Path) -> Result<Vec<OriginalSignature>> {
    const FILES: &[&str] = &[
        "observed-evaluator-0917c7703d01131f9675540cdcc02e627957aff3fca9ce9570ade68a0821e6ea",
        "observed-evaluator-cde4d2b0632f1c6a3e9548872daf0f04e8a97aa99ec2977f6cabe23595f6df20",
        "observed-generator-8c2d20ff13794beb23d0c0d5d5fa9df55f189bc3a96b6faa45057c5ecb76cbd1",
        "observed-generator-a051bf7b2155651caf2eb01b72896353718f23d3f96501a186e2af7749bb7929",
        "observed-generator-bd2700a2c889f82014ae6b2903950a7ecdd45d29e95b43750b36a36e569a6df9",
        "observed-observer-349f4752e6d3c47f67738d12334167dd082cfbeb79001c44539d974eab878c86",
        "observed-observer-86f45cd09a61bde29207569e48e525ddc38d50dc3a3ef0b6a28a9fa44aa4a37b",
        "observed-observer-ab0635d3b6f4042a24d73e93348519db27d7b1c58da95684bd448a5461890587",
        "observed-observer-dfe28810c9ea56d195bd3619f444f807c38ab8ef3caf3eb71b387bf755b5b2da",
    ];
    let mut result = Vec::new();
    for name in FILES {
        let value: Value = serde_json::from_slice(&pinned(
            root,
            &format!("realm/separate-control/signatures/{name}.json"),
            name.rsplit_once('-').unwrap().1,
        )?)?;
        let bytes: Vec<u8> = serde_json::from_value(value["evidence_signing_bytes"].clone())?;
        let mut input = bytes
            .strip_prefix(b"hepta.learning-ledger.signed-evidence.v1")
            .ok_or("signed domain")?;
        let evidence_id = read_id(&mut input)?;
        let principal_id = read_id(&mut input)?;
        let role = match take::<1>(&mut input)[0] {
            0 => LearningEvidenceRoleV1::Generator,
            1 => LearningEvidenceRoleV1::Observer,
            2 => LearningEvidenceRoleV1::Evaluator,
            _ => return Err("unexpected archived role".into()),
        };
        let signed = SignedLearningEvidenceV1 {
            evidence_id,
            principal_id,
            role,
            trust_digest: Digest32::from_array(take(&mut input)),
            scope_digest: Digest32::from_array(take(&mut input)),
            objective_digest: Digest32::from_array(take(&mut input)),
            authority_epoch: u64::from_be_bytes(take(&mut input)),
            issued_at: u64::from_be_bytes(take(&mut input)),
            expires_at: u64::from_be_bytes(take(&mut input)),
            payload_digest: Digest32::from_array(take(&mut input)),
            signature: array(&value["signature"])?,
        };
        assert!(input.is_empty());
        assert_eq!(signed.signing_bytes(), bytes);
        result.push(OriginalSignature {
            signed,
            payload: serde_json::from_value(value["original_payload"].clone())?,
        });
    }
    Ok(result)
}

pub fn original_source(root: &Path) -> Result<(Digest32, Value, Value)> {
    let bytes = pinned(
        root,
        "prospective-actors/464f3c2a35ea34bbb964a4266c331d78ab117f0bf6832fed357adbfba67731bb/original-prospective-source.bin",
        "968825df973b3a3c1fa60aa7cb138a019a1493193b6e4b56c26c1a4f2ce53188",
    )?;
    let mut input = bytes
        .strip_prefix(b"hepta.native-original-prospective-behavior.v1")
        .ok_or("source domain")?;
    let mut parts = Vec::new();
    for _ in 0..3 {
        let length = usize::try_from(u64::from_le_bytes(take(&mut input)))?;
        let (head, tail) = input.split_at(length);
        parts.push(head);
        input = tail;
    }
    assert!(input.is_empty());
    Ok((
        Digest32::of_bytes(&bytes),
        serde_json::from_slice(parts[0])?,
        serde_json::from_slice(parts[2])?,
    ))
}
