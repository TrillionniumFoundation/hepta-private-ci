//! Fixed conjunctions of actual opaque permissions at one short boundary.
//! The private kernel is shared; no caller bool or wire can authorize entry.
use super::*;

impl AuthorityLeaseVerifier {
    /// Revalidate TWO distinct opaque tokens from this exact Registry, using
    /// one current owner state and a protected clock sampled after taking its
    /// mutex. Hold that same revocation fence through one bounded local dispatch.
    ///
    /// Neither public leases nor witnesses reconstruct tokens. This is an AND,
    /// not a new grant, renewal or cross-owner federation. The callback must not
    /// reenter this Registry, await, run a worker, or wait for remote completion.
    /// Intended use is a durable Pending CAS requiring both an existing owner
    /// permission and a separately issued retention-operation permission.
    /// The callback's original T is retained even when T itself is an error.
    pub fn with_dispatch_pair_v1<T>(
        &self,
        tokens: [LeaseVerifiedUseToken; 2],
        expected: [&AuthorityLeaseBinding; 2],
        dispatch: impl FnOnce(&[VerifiedUseTokenWitnessV1; 2]) -> T,
    ) -> Result<(T, [VerifiedUseTokenWitnessV1; 2]), AuthorityLeaseError> {
        self.with_dispatch_fixed(tokens,expected,dispatch)
    }

    /// Original Memory owner AND explicit retained availability permission AND
    /// a separately issued short Use. All three must be distinct and from this
    /// same actual Registry. No renewal, federation, ModelUpdate or ACT grant
    /// follows from this conjunction. The same bounded/no-reentry rule applies.
    pub fn with_dispatch_triple_v1<T>(&self,tokens:[LeaseVerifiedUseToken;3],expected:[&AuthorityLeaseBinding;3],
        dispatch:impl FnOnce(&[VerifiedUseTokenWitnessV1;3])->T)
        -> Result<(T,[VerifiedUseTokenWitnessV1;3]),AuthorityLeaseError> {
        self.with_dispatch_fixed(tokens,expected,dispatch)
    }

    // Closed wrappers above and the existing single dispatch use one kernel.
    // This is not a public arbitrary-cardinality permission interface.
    pub(super) fn with_dispatch_fixed<T,const N:usize>(&self,tokens:[LeaseVerifiedUseToken;N],expected:[&AuthorityLeaseBinding;N],
        dispatch:impl FnOnce(&[VerifiedUseTokenWitnessV1;N])->T)
        -> Result<(T,[VerifiedUseTokenWitnessV1;N]),AuthorityLeaseError> {
        if !(1..=3).contains(&N) || tokens.iter().enumerate().any(|(index,token)|
            tokens[..index].iter().any(|previous|previous.lease.lease_id==token.lease.lease_id)) {
            return Err(AuthorityLeaseError::BindingMismatch);
        }
        for (token, binding) in tokens.iter().zip(expected) {
            if !Arc::ptr_eq(&self.0, &token.owner) || &token.lease.binding != binding {
                return Err(AuthorityLeaseError::BindingMismatch);
            }
        }
        // Perform serialization/hashing before the final protected time read.
        let mut digests=[[0_u8;32];N];
        for (digest,binding) in digests.iter_mut().zip(expected) {*digest=authority_lease_binding_witness_sha256(binding)?;}
        let state = self.lock_state()?;
        let now = self.0.clock.now_unix_ms().map_err(map_trust_error)?;
        for (token, binding) in tokens.iter().zip(expected) {
            validate_live(&token.lease, &state, token.lease.revision, binding, now)?;
        }
        let witnesses = std::array::from_fn(|index| {
            let lease = &tokens[index].lease;
            VerifiedUseTokenWitnessV1::authority_lease(
                state.authority_epoch,
                now,
                VerifiedUseBoundaryV1::DispatchEntry,
                AuthorityLeaseWitnessRefV1 {
                    owner_id: self.0.owner_id.clone(),
                    lease_id: lease.lease_id.clone(),
                    lease_revision: lease.revision,
                    store_revision: state.store_revision,
                    binding_sha256: digests[index],
                },
            )
        });
        let returned = dispatch(&witnesses);
        drop(state);
        Ok((returned, witnesses))
    }
}

#[cfg(test)]
#[path = "authority_lease_pair_tests.rs"]
mod tests;
