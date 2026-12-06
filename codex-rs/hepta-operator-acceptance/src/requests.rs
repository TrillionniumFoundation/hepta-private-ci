use std::path::Path;

pub struct PrepareRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub trust_policy_path: &'a Path,
}

pub struct VerifyRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub signature_path: &'a Path,
    pub trust_policy_path: &'a Path,
}

pub struct ReadReceiptRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub trust_policy_path: &'a Path,
}
