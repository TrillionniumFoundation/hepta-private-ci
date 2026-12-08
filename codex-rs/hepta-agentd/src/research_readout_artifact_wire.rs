//! Complete public originals for this narrow research Artifact authority.
//! No wire value creates authority without the independent floor and root pin.
use super::*;

#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Identity {
    pub schema:String,pub namespace_pin:ResearchLearningNamespacePinV1,pub readout_root:String,
    pub writer_key:[u8;32],pub head_key:[u8;32],pub issued_at:u64,pub expires_at:u64,pub storage_binding:String,
    pub writer_lease_signature:Vec<u8>,
}
impl Identity {
    pub fn id(&self,suffix:&str) -> Result<StableId> {Ok(StableId::new(format!("{}:{suffix}",self.namespace_pin.namespace))?)}
    pub fn withdrawals(&self) -> Result<DatasetWithdrawalRegistry> {
        let names=profile::ArtifactProfile::from_schema(&self.schema)?.names();
        Ok(DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {authority_domain_id:self.id(names.dataset_owner)?,
            registry_id:self.id(names.withdrawals)?,scope_id:self.id(names.scope)?}))
    }
    pub fn trust(&self) -> Result<ArtifactOwnerTrustV1> {
        let signer=|name:&str,key| -> Result<TrustedArtifactSignerV1> {Ok(TrustedArtifactSignerV1 {signer_id:self.id(name)?,verifying_key:key,
            minimum_authority_epoch:1,maximum_authority_epoch:1,valid_from:self.issued_at,expires_at:self.expires_at,revoked_at:None})};
        let names=profile::ArtifactProfile::from_schema(&self.schema)?.names();
        Ok(ArtifactOwnerTrustV1 {registry_id:self.id(names.registry)?,withdrawal_scope_digest:self.withdrawals()?.scope_digest().ok_or("Artifact withdrawal scope absent")?,
            minimum_registry_generation:Generation::new(1)?,genesis_predecessor_head_digest:Digest32::ZERO,minimum_authority_epoch:1,
            writer_signers:vec![signer(names.writer,self.writer_key)?],head_signers:vec![signer(names.head,self.head_key)?]})
    }
    pub fn lease(&self) -> Result<SignedArtifactWriterLeaseV1> {
        let names=profile::ArtifactProfile::from_schema(&self.schema)?.names();
        Ok(SignedArtifactWriterLeaseV1 {lease_id:self.id(names.lease)?,producer_id:self.id(names.producer)?,
            registry_id:self.id(names.registry)?,withdrawal_scope_digest:self.trust()?.withdrawal_scope_digest,signer_id:self.id(names.writer)?,
            signing_key_digest:Digest32::of_bytes(&self.writer_key),authority_epoch:1,lease_generation:1,issued_at:self.issued_at,expires_at:self.expires_at,
            signature:self.writer_lease_signature.as_slice().try_into()?})
    }
    pub fn signing_bytes(&self) -> Result<Vec<u8>> {
        let kind=profile::ArtifactProfile::from_schema(&self.schema)?;
        let raw=match kind {profile::ArtifactProfile::Readout=>serde_json::to_vec(self)?,profile::ArtifactProfile::ToolState=>serde_json::to_vec(&ToolIdentity::of(self))?};
        let mut bytes=kind.names().signature.to_vec();
        bytes.extend_from_slice(&(raw.len() as u64).to_le_bytes());bytes.extend_from_slice(&raw);Ok(bytes)
    }
}
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SignedIdentity {pub body:Identity,pub root_signature:Vec<u8>}

// Internal normalized fields retain Readout call sites. Tool wire never exposes
// the internal readout_root field and cannot be decoded through that old wire.
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct ToolIdentity {
    schema:String,namespace_pin:ResearchLearningNamespacePinV1,tool_state_root:String,
    writer_key:[u8;32],head_key:[u8;32],issued_at:u64,expires_at:u64,storage_binding:String,writer_lease_signature:Vec<u8>,
}
impl ToolIdentity {
    fn of(v:&Identity) -> Self {Self {schema:v.schema.clone(),namespace_pin:v.namespace_pin.clone(),tool_state_root:v.readout_root.clone(),
        writer_key:v.writer_key,head_key:v.head_key,issued_at:v.issued_at,expires_at:v.expires_at,storage_binding:v.storage_binding.clone(),writer_lease_signature:v.writer_lease_signature.clone()}}
    fn normalized(self) -> Identity {Identity {schema:self.schema,namespace_pin:self.namespace_pin,readout_root:self.tool_state_root,
        writer_key:self.writer_key,head_key:self.head_key,issued_at:self.issued_at,expires_at:self.expires_at,storage_binding:self.storage_binding,writer_lease_signature:self.writer_lease_signature}}
}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct SignedToolIdentity {body:ToolIdentity,root_signature:Vec<u8>}
pub(super) fn encode_signed(value:&SignedIdentity) -> Result<Vec<u8>> {
    Ok(match profile::ArtifactProfile::from_schema(&value.body.schema)? {
        profile::ArtifactProfile::Readout=>serde_json::to_vec(value)?,
        profile::ArtifactProfile::ToolState=>serde_json::to_vec(&SignedToolIdentity {body:ToolIdentity::of(&value.body),root_signature:value.root_signature.clone()})?,
    })
}
pub(super) fn decode_signed(kind:profile::ArtifactProfile,bytes:&[u8]) -> Result<SignedIdentity> {
    let value:SignedIdentity=match kind {
        profile::ArtifactProfile::Readout=>serde_json::from_slice(bytes)?,
        profile::ArtifactProfile::ToolState=>{let v:SignedToolIdentity=serde_json::from_slice(bytes)?;SignedIdentity {body:v.body.normalized(),root_signature:v.root_signature}},
    };
    if profile::ArtifactProfile::from_schema(&value.body.schema)?!=kind {return Err("Artifact wire differs from the typed closed profile".into());}Ok(value)
}

#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Head {
    pub scope:String,pub binding:String,pub registry_id:String,pub generation:u64,pub head:String,pub predecessor:String,
    pub authority_epoch:u64,pub signer_id:String,pub key_digest:String,pub issued_at:u64,pub expires_at:u64,pub signature:Vec<u8>,
}
impl Head {
    pub fn of(value:&SignedCurrentArtifactHeadV1) -> Self {
        let w=&value.witness;
        Self {scope:value.withdrawal_scope_digest.to_string(),binding:value.binding.to_string(),registry_id:w.registry_id.to_string(),
            generation:w.generation.get(),head:w.head_digest.to_string(),predecessor:w.predecessor_head_digest.to_string(),authority_epoch:w.authority_epoch,
            signer_id:w.signer_id.to_string(),key_digest:w.signing_key_digest.to_string(),issued_at:w.issued_at,expires_at:w.expires_at,signature:value.signature.to_vec()}
    }
    pub fn native(&self) -> Result<SignedCurrentArtifactHeadV1> {
        Ok(SignedCurrentArtifactHeadV1 {withdrawal_scope_digest:self.scope.parse()?,binding:self.binding.parse()?,witness:RegistryHeadWitnessV1 {
            registry_id:StableId::new(&self.registry_id)?,generation:Generation::new(self.generation)?,head_digest:self.head.parse()?,predecessor_head_digest:self.predecessor.parse()?,
            authority_epoch:self.authority_epoch,signer_id:StableId::new(&self.signer_id)?,signing_key_digest:self.key_digest.parse()?,issued_at:self.issued_at,expires_at:self.expires_at,
        },signature:self.signature.as_slice().try_into()?})
    }
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Withdrawal {pub binding:String,pub scope:String,pub head:String,pub file:String,pub records:usize,pub bytes:usize}
impl Withdrawal {
    pub fn of(value:DatasetWithdrawalSnapshotReceiptV1) -> Self {Self {binding:value.binding.to_string(),scope:value.scope_digest.to_string(),head:value.head_digest.to_string(),
        file:value.file_digest.to_string(),records:value.records,bytes:value.encoded_bytes}}
    pub fn native(&self) -> Result<DatasetWithdrawalSnapshotReceiptV1> {Ok(DatasetWithdrawalSnapshotReceiptV1 {binding:self.binding.parse()?,scope_digest:self.scope.parse()?,
        head_digest:self.head.parse()?,file_digest:self.file.parse()?,records:self.records,encoded_bytes:self.bytes})}
}
#[derive(Clone,Debug,Deserialize,Eq,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Floor {pub schema:String,pub identity_sha256:String,pub withdrawals:Withdrawal,pub current:Option<Head>,pub pending:Option<Head>}
