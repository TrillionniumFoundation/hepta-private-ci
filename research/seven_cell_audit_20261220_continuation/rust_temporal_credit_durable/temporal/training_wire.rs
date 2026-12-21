use crate::FrozenScalarCreditMaterialV1;
use crate::TemporalCreditAdmissionV1;
use crate::TemporalCreditOwnerBindingV1;
use crate::request_wire::decode;
use crate::request_wire::encode;
use crate::request_wire::id;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1 as Auth;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

pub(crate) fn owners_bytes(o: &TemporalCreditOwnerBindingV1) -> Result<Vec<u8>, E> {
    let b = &o.budget;
    if o.scope_digest.is_zero()
        || !(1..=1_048_576).contains(&b.maximum_dataset_bytes)
        || !(1..=64).contains(&b.maximum_steps)
        || !(1..=10_000_000).contains(&b.maximum_elapsed_micros)
        || !(1..=1_048_576).contains(&b.maximum_working_bytes)
    {
        return Err(E::InvalidInput);
    }
    encode(&(
        "hepta.scalar-credit.owners.v1",
        [
            &o.training_owner_id,
            &o.attempt_id,
            &o.source_owner_id,
            &o.source_authorization_id,
            &o.update_owner_id,
            &o.update_authorization_id,
        ]
        .map(codex_hepta_types::StableId::as_str),
        o.scope_digest.into_array(),
        [
            b.maximum_dataset_bytes,
            b.maximum_steps,
            b.maximum_elapsed_micros,
            b.maximum_working_bytes,
        ],
    ))
}
pub(crate) fn use_digest(
    o: &TemporalCreditOwnerBindingV1,
    m: &FrozenScalarCreditMaterialV1,
) -> Result<Digest32, E> {
    m.validate()?;
    if o.attempt_id != m.request.proposal_id
        || o.scope_digest != m.request.scope.digest()
        || o.budget != m.request.budget
    {
        return Err(E::ContextMismatch);
    }
    Ok(Digest32::of_parts(&[
        b"hepta.scalar-credit.complete-use.v1",
        &owners_bytes(o)?,
        &m.to_bytes()?,
    ]))
}
pub(crate) fn validate_auth(
    o: &TemporalCreditOwnerBindingV1,
    m: &FrozenScalarCreditMaterialV1,
    use_digest: Digest32,
    a: &Auth,
    source: bool,
) -> Result<(), E> {
    let (owner, authorization, frontier) = if source {
        (
            &o.source_owner_id,
            &o.source_authorization_id,
            m.request.source_frontier,
        )
    } else {
        (
            &o.update_owner_id,
            &o.update_authorization_id,
            m.source.source_head_digest,
        )
    };
    if &a.owner_id != owner
        || &a.authorization_id != authorization
        || a.current_frontier != frontier
        || a.revision == 0
        || a.authorization_digest.is_zero()
        || a.use_digest != use_digest
    {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
pub(crate) fn validate_admission(
    o: &TemporalCreditOwnerBindingV1,
    a: &TemporalCreditAdmissionV1,
) -> Result<(), E> {
    if use_digest(o, &a.material)? != a.use_digest {
        return Err(E::ContextMismatch);
    }
    validate_auth(o, &a.material, a.use_digest, &a.source_use, true)?;
    validate_auth(o, &a.material, a.use_digest, &a.model_update, false)
}
#[derive(Serialize, Deserialize)]
struct AuthWire(String, String, u64, [[u8; 32]; 3]);
impl AuthWire {
    fn from_auth(a: &Auth) -> Self {
        Self(
            a.owner_id.to_string(),
            a.authorization_id.to_string(),
            a.revision,
            [a.current_frontier, a.authorization_digest, a.use_digest].map(Digest32::into_array),
        )
    }
    fn into_auth(self) -> Result<Auth, E> {
        let Self(owner, authorization, revision, hashes) = self;
        let [current_frontier, authorization_digest, use_digest] = hashes.map(Digest32::from_array);
        Ok(Auth {
            owner_id: id(owner)?,
            authorization_id: id(authorization)?,
            revision,
            current_frontier,
            authorization_digest,
            use_digest,
        })
    }
}
#[derive(Serialize, Deserialize)]
struct AdmissionWire {
    domain: String,
    material: Vec<u8>,
    use_digest: [u8; 32],
    source_use: AuthWire,
    model_update: AuthWire,
}
pub(crate) fn encode_admission(
    o: &TemporalCreditOwnerBindingV1,
    a: &TemporalCreditAdmissionV1,
) -> Result<Vec<u8>, E> {
    validate_admission(o, a)?;
    encode(&AdmissionWire {
        domain: "hepta.scalar-credit.admission.v1".into(),
        material: a.material.to_bytes()?,
        use_digest: a.use_digest.into_array(),
        source_use: AuthWire::from_auth(&a.source_use),
        model_update: AuthWire::from_auth(&a.model_update),
    })
}
pub(crate) fn decode_admission(
    o: &TemporalCreditOwnerBindingV1,
    bytes: &[u8],
) -> Result<TemporalCreditAdmissionV1, E> {
    let w: AdmissionWire = decode(bytes)?;
    if w.domain != "hepta.scalar-credit.admission.v1" {
        return Err(E::InvalidInput);
    }
    let a = TemporalCreditAdmissionV1 {
        material: FrozenScalarCreditMaterialV1::from_bytes(&w.material)?,
        use_digest: Digest32::from_array(w.use_digest),
        source_use: w.source_use.into_auth()?,
        model_update: w.model_update.into_auth()?,
    };
    validate_admission(o, &a)?;
    Ok(a)
}
