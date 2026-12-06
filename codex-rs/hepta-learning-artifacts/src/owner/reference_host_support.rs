use super::*;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;

pub(super) struct Clock(pub AtomicU64);
impl ArtifactOwnerClockV1 for Clock {
    fn now(&self) -> u64 {
        self.0.load(Ordering::Acquire)
    }
}

pub(super) fn operator_key() -> SigningKey {
    SigningKey::from_bytes(&[41; 32])
}
pub(super) fn admin_key() -> SigningKey {
    SigningKey::from_bytes(&[42; 32])
}
pub(super) fn operator_grant() -> ArtifactOwnerClientGrantV1 {
    ArtifactOwnerClientGrantV1 {
        client_id: id("operator"),
        verifying_key: operator_key().verifying_key().to_bytes(),
        valid_from: 10,
        expires_at: 2_000,
        revoked_at: None,
        allowed_actions: BTreeSet::from([
            ArtifactOwnerActionV1::Health,
            ArtifactOwnerActionV1::Ready,
            ArtifactOwnerActionV1::Status,
            ArtifactOwnerActionV1::Metrics,
            ArtifactOwnerActionV1::Publish,
            ArtifactOwnerActionV1::RecoverPublish,
            ArtifactOwnerActionV1::InstallWithdrawalFrontier,
            ArtifactOwnerActionV1::ReloadAuthz,
            ArtifactOwnerActionV1::Backup,
            ArtifactOwnerActionV1::Shutdown,
        ]),
    }
}
pub(super) fn grants(
    operator: Option<ArtifactOwnerClientGrantV1>,
) -> Vec<ArtifactOwnerClientGrantV1> {
    let mut admin = operator_grant();
    admin.client_id = id("admin");
    admin.verifying_key = admin_key().verifying_key().to_bytes();
    operator.into_iter().chain([admin]).collect()
}
pub(super) fn encode_hex(bytes: &[u8]) -> String {
    use std::fmt::Write;
    let mut out = String::new();
    for byte in bytes {
        write!(out, "{byte:02x}").fixture("hex fixture");
    }
    out
}
pub(super) fn write_authz(
    directory: &TestDir,
    generation: u64,
    grants: &[ArtifactOwnerClientGrantV1],
) {
    let mut text = format!("schema=hepta.learning-artifactd.authz.v1\ngeneration={generation}\n");
    for grant in grants {
        text.push_str(&format!(
            "client.{}={}|{}|{}|{}|{}|{}\n",
            grant.client_id,
            grant.client_id,
            encode_hex(&grant.verifying_key),
            grant.valid_from,
            grant.expires_at,
            grant
                .revoked_at
                .map_or_else(|| "-".to_owned(), |at| at.to_string()),
            grant
                .allowed_actions
                .iter()
                .map(|action| action.as_str())
                .collect::<Vec<_>>()
                .join(",")
        ));
    }
    let path = directory.0.join("authz");
    fs::write(&path, text).fixture("authz fixture");
    fs::set_permissions(path, fs::Permissions::from_mode(0o600)).fixture("private authz fixture");
}
pub(super) fn service_config(directory: &TestDir) -> LearningArtifactOwnerServiceConfigV1 {
    let mut config = configuration(directory);
    config.root =
        crate::provision_private_root_v1(directory.0.join("store")).fixture("private owner root");
    config
}
pub(super) fn bootstrap(directory: &TestDir) -> ArtifactOwnerBootstrapV1 {
    let grants = grants(Some(operator_grant()));
    write_authz(directory, 1, &grants);
    ArtifactOwnerBootstrapV1 {
        runtime: ArtifactOwnerRuntimeConfigV1 {
            listen_address: "127.0.0.1:0".parse().fixture("reserved loopback metadata"),
            authz_path: directory.0.join("authz"),
            backup_root: directory.0.join("backups"),
            service: service_config(directory),
            maximum_request_bytes: 4 * 1024 * 1024,
        },
        keyring: ArtifactOwnerKeyringV1::new(1, grants).fixture("current keyring"),
    }
}
pub(super) fn request(
    name: &str,
    action: ArtifactOwnerActionV1,
    payload: Vec<u8>,
    issued_at: u64,
    generation: u64,
) -> SignedArtifactOwnerRequestV1 {
    let mut request = SignedArtifactOwnerRequestV1 {
        keyring_generation: generation,
        request_id: id(name),
        client_id: id("operator"),
        action,
        issued_at,
        expires_at: issued_at + 30,
        nonce: id(name),
        payload,
        signature: [0; 64],
    };
    request.signature = operator_key().sign(&request.signing_bytes()).to_bytes();
    request
}
pub(super) fn admin_request(
    name: &str,
    action: ArtifactOwnerActionV1,
    issued_at: u64,
    generation: u64,
) -> SignedArtifactOwnerRequestV1 {
    let mut request = request(name, action, Vec::new(), issued_at, generation);
    request.client_id = id("admin");
    request.signature = admin_key().sign(&request.signing_bytes()).to_bytes();
    request
}

pub(super) fn command_bytes(request: &LearningArtifactPublishRequestV1) -> Vec<u8> {
    let manifest = &request.admission.validated_manifest.manifest;
    let witness = &request.signed_current_head.witness;
    let values = [
        ("schema", "hepta.learning-artifactd.publish.v1".to_owned()),
        ("operation_id", request.operation_id.to_string()),
        (
            "expected_withdrawal_head",
            request.admission.withdrawal_head_digest.to_string(),
        ),
        (
            "expected_registry_predecessor_head",
            request.expected_registry_predecessor_head.to_string(),
        ),
        ("artifact_id", manifest.artifact_id.to_string()),
        ("kind", "model".to_owned()),
        ("generation", manifest.generation.get().to_string()),
        ("provenance_mode", "dataset_derived".to_owned()),
        (
            "source_dataset_digests",
            manifest
                .source_dataset_digests
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
                .join(","),
        ),
        (
            "lineage_digests",
            manifest
                .lineage_digests
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
                .join(","),
        ),
        ("predecessor_ids", "-".to_owned()),
        ("rollback_predecessor", "-".to_owned()),
        ("bytes_digest", manifest.bytes_digest.to_string()),
        (
            "encoded_size_bytes",
            manifest.encoded_size_bytes.to_string(),
        ),
        ("payload_hex", encode_hex(&request.payload)),
        (
            "training_code_digest",
            manifest.training_code_digest.to_string(),
        ),
        (
            "runtime_tuple_digest",
            manifest.runtime_tuple_digest.to_string(),
        ),
        (
            "device_profile_digest",
            manifest.device_profile_digest.to_string(),
        ),
        (
            "objective_class_digest",
            manifest.objective_class_digest.to_string(),
        ),
        (
            "compatibility_digest",
            manifest.compatibility_digest.to_string(),
        ),
        (
            "schema_profile_digest",
            manifest.schema_profile_digest.to_string(),
        ),
        (
            "normalization_digest",
            manifest.normalization_digest.to_string(),
        ),
        ("producer_id", manifest.producer_id.to_string()),
        ("created_at", manifest.created_at.to_string()),
        ("expires_at", manifest.expires_at.to_string()),
        (
            "head_withdrawal_scope_digest",
            request
                .signed_current_head
                .withdrawal_scope_digest
                .to_string(),
        ),
        (
            "head_binding",
            request.signed_current_head.binding.to_string(),
        ),
        ("head_registry_id", witness.registry_id.to_string()),
        ("head_generation", witness.generation.get().to_string()),
        ("head_digest", witness.head_digest.to_string()),
        (
            "head_predecessor_head_digest",
            witness.predecessor_head_digest.to_string(),
        ),
        ("head_authority_epoch", witness.authority_epoch.to_string()),
        ("head_signer_id", witness.signer_id.to_string()),
        (
            "head_signing_key_digest",
            witness.signing_key_digest.to_string(),
        ),
        ("head_issued_at", witness.issued_at.to_string()),
        ("head_expires_at", witness.expires_at.to_string()),
        (
            "head_signature",
            encode_hex(&request.signed_current_head.signature),
        ),
        ("now", request.admission.admitted_at.to_string()),
    ];
    values
        .iter()
        .map(|(name, value)| format!("{name}={value}\n"))
        .collect::<String>()
        .into_bytes()
}

pub(super) fn config_bytes(bootstrap: &ArtifactOwnerBootstrapV1) -> Vec<u8> {
    let c = &bootstrap.runtime;
    let s = &c.service;
    let t = &s.trust;
    let l = &s.writer_lease;
    let scope = scope();
    let mut text = format!(
        "schema=hepta.learning-artifactd.config.v1\nroot={}\nlisten={}\nauthz_file={}\nbackup_root={}\nregistry_id={}\nwithdrawal_scope_digest={}\nminimum_registry_generation={}\ngenesis_predecessor_head_digest={}\nminimum_authority_epoch={}\nlease_id={}\nproducer_id={}\nlease_signer_id={}\nlease_signing_key_digest={}\nlease_authority_epoch={}\nlease_generation={}\nlease_issued_at={}\nlease_expires_at={}\nlease_signature={}\nstorage_binding={}\nwithdrawal_mode=genesis\nwithdrawal_authority_domain_id={}\nwithdrawal_registry_id={}\nwithdrawal_scope_id={}\nmaximum_request_bytes={}\n",
        s.root.display(),
        c.listen_address,
        c.authz_path.display(),
        c.backup_root.display(),
        t.registry_id,
        t.withdrawal_scope_digest,
        t.minimum_registry_generation.get(),
        t.genesis_predecessor_head_digest,
        t.minimum_authority_epoch,
        l.lease_id,
        l.producer_id,
        l.signer_id,
        l.signing_key_digest,
        l.authority_epoch,
        l.lease_generation,
        l.issued_at,
        l.expires_at,
        encode_hex(&l.signature),
        s.storage_binding,
        scope.authority_domain_id,
        scope.registry_id,
        scope.scope_id,
        c.maximum_request_bytes
    );
    for (prefix, signers) in [
        ("writer_signer", &t.writer_signers),
        ("head_signer", &t.head_signers),
    ] {
        for (index, signer) in signers.iter().enumerate() {
            text.push_str(&format!(
                "{prefix}.{index}={}|{}|{}|{}|{}|{}|{}\n",
                signer.signer_id,
                encode_hex(&signer.verifying_key),
                signer.minimum_authority_epoch,
                signer.maximum_authority_epoch,
                signer.valid_from,
                signer.expires_at,
                signer
                    .revoked_at
                    .map_or_else(|| "-".to_owned(), |value| value.to_string())
            ));
        }
    }
    text.into_bytes()
}
