//! Compile one positive and three negative probes against the built library.
use codex_hepta_neuron::hcsn_role_editor::{Definition, Owner, Ticket, HostPolicy};
use codex_hepta_neuron::CellUpdateRequestV1;
#[cfg(reject_unbound)]
use codex_hepta_neuron::{CellDefinitionV1, HcsnEventConfigV1};

pub fn positive(def: &Definition, owner: &Owner, policy: HostPolicy, req: &CellUpdateRequestV1) {
    let _ = Ticket::bind(def, owner, policy, req);
}

#[cfg(reject_unbound)]
pub fn unbound(def: &CellDefinitionV1<HcsnEventConfigV1>, owner: &Owner, policy: HostPolicy, req: &CellUpdateRequestV1) {
    let _ = Ticket::bind(def, owner, policy, req);
}

#[cfg(reject_private_port)]
pub fn private_port<T>(_: codex_hepta_neuron::hcsn_role_editor::Worker<'_, T>) {}

#[cfg(reject_reuse)]
pub fn reused(ticket: Ticket) {
    drop(ticket);
    drop(ticket);
}
