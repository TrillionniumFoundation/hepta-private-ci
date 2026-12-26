//! Bounded data-only extension profiles over the original witnessed frame store.
//! Stored data is never a training permit, source grant, or publication authority.

use std::fs::File;
use std::marker::PhantomData;

use codex_hepta_types::Digest32;

use super::CellHeadTrainingErrorV1 as E;
use super::frame_store;
use crate::AnchorWitnessStore;

/// A deterministic, bounded two-frame data transition. Implementations must
/// keep owners immutable, encode their complete identity, and perform no I/O,
/// training, authority checks or other effects in these methods. Consumers
/// establish live authority separately; decoded status never grants permission.
pub trait CellTrainingDataProfileV1 {
    type Owners;
    type Status;
    const PROFILE_ID: &'static str;
    const SCHEMA_VERSION: u32;
    const MAXIMUM_PAYLOAD_BYTES: u32;
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E>;
    fn empty() -> Self::Status;
    fn transition(
        status: &Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E>;
}

struct BoundOwners<T> {
    value: T,
    bytes: Vec<u8>,
}
struct Extension<P>(PhantomData<P>);

impl<P: CellTrainingDataProfileV1> frame_store::Profile for Extension<P> {
    type Owners = BoundOwners<P::Owners>;
    type Status = P::Status;
    // External profiles cannot select either original raw/strict file domain.
    const MAGIC: &'static [u8; 8] = b"HPTXFR01";
    const FRAME_DOMAIN: &'static [u8] = b"hepta.cell-head-training.extension.frame.v1";

    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        Ok(owners.bytes.clone())
    }
    fn maximum_payload(_: &Self::Owners) -> u64 {
        u64::from(P::MAXIMUM_PAYLOAD_BYTES)
    }
    fn empty() -> Self::Status {
        P::empty()
    }
    fn append(
        status: Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E> {
        P::transition(&status, payload, &owners.value)
    }
}

/// Owns the host's original file and independently scoped witness. Host routing
/// must preserve that ownership; copied files do not transfer a live attempt.
/// The facade provides data durability only and exposes no learner or permit.
pub struct CellTrainingDataJournalV1<P: CellTrainingDataProfileV1, W: AnchorWitnessStore> {
    store: frame_store::Store<Extension<P>, W>,
}

impl<P: CellTrainingDataProfileV1, W: AnchorWitnessStore> CellTrainingDataJournalV1<P, W> {
    /// Bind the exact immutable profile, schema, cap and owner data for host
    /// witness scoping. This digest authenticates neither caller nor authority.
    pub fn binding_digest(owners: &P::Owners) -> Result<Digest32, E> {
        Ok(Digest32::of_bytes(&binding_bytes::<P>(owners)?))
    }

    /// The host has already established directory durability and original
    /// ownership. Invalid profile bounds fail before invoking the file store.
    pub fn open(file: File, witness: W, owners: P::Owners) -> Result<Self, E> {
        let bytes = binding_bytes::<P>(&owners)?;
        Ok(Self {
            store: frame_store::Store::open(
                file,
                witness,
                BoundOwners {
                    value: owners,
                    bytes,
                },
            )?,
        })
    }

    /// Return healthy historical data; uncertain commits require recovery.
    pub fn readback(&mut self) -> Result<&P::Status, E> {
        self.store.require_healthy()?;
        Ok(&self.store.status)
    }

    /// Validate a pure transition before writing. Publish status only after
    /// the original fsync and witness compare-and-swap both acknowledge it.
    /// Errors preserve the original store's uncertainty; they are not success.
    pub fn append(&mut self, payload: &[u8]) -> Result<(), E> {
        self.store.require_healthy()?;
        let maximum = usize::try_from(P::MAXIMUM_PAYLOAD_BYTES).map_err(|_| E::CapacityExceeded)?;
        if payload.is_empty() || payload.len() > maximum {
            return Err(E::CapacityExceeded);
        }
        let next = P::transition(&self.store.status, payload, &self.store.owners.value)?;
        self.store.persist(payload)?;
        self.store.status = next;
        Ok(())
    }

    /// Reconcile data through the original lock/witness recovery mechanism.
    /// A complete lost-ack frame can be read; no live permission is recovered.
    pub fn recover(&mut self) -> Result<(), E> {
        frame_store::Store::recover(&mut self.store)
    }
}

fn binding_bytes<P: CellTrainingDataProfileV1>(owners: &P::Owners) -> Result<Vec<u8>, E> {
    let profile = P::PROFILE_ID.as_bytes();
    if !P::PROFILE_ID.starts_with("hepta.cell-head-training.extension.")
        || !P::PROFILE_ID.is_ascii()
        || profile.len() > 128
        || P::SCHEMA_VERSION == 0
    {
        return Err(E::InvalidInput);
    }
    if !(1..=1_048_576).contains(&P::MAXIMUM_PAYLOAD_BYTES) {
        return Err(E::CapacityExceeded);
    }
    let maximum = u64::from(P::MAXIMUM_PAYLOAD_BYTES);
    let total = maximum
        .checked_add(36)
        .and_then(|n| n.checked_mul(2))
        .and_then(|n| n.checked_add(40))
        .ok_or(E::CapacityExceeded)?;
    usize::try_from(total).map_err(|_| E::CapacityExceeded)?;
    let owner = P::owners_bytes(owners)?;
    if owner.is_empty() || owner.len() > 65_536 {
        return Err(E::CapacityExceeded);
    }
    let mut bytes = b"hepta.cell-head-training.extension.binding.v1".to_vec();
    bytes.extend_from_slice(
        &u32::try_from(profile.len())
            .map_err(|_| E::CapacityExceeded)?
            .to_be_bytes(),
    );
    bytes.extend_from_slice(profile);
    bytes.extend_from_slice(&P::SCHEMA_VERSION.to_be_bytes());
    bytes.extend_from_slice(&P::MAXIMUM_PAYLOAD_BYTES.to_be_bytes());
    bytes.extend_from_slice(
        &u32::try_from(owner.len())
            .map_err(|_| E::CapacityExceeded)?
            .to_be_bytes(),
    );
    bytes.extend_from_slice(&owner);
    Ok(bytes)
}

#[cfg(test)]
#[path = "cell_training_data_tests.rs"]
mod tests;
