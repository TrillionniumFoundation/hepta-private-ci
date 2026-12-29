//! A trie of complete public event prefixes; no hidden-row policy splitting.

use super::*;

fn allocate_node(
    owner: &mut EpisodePublicTraceV1,
    at: PublicTraceInstantV1,
    phase: PublicTracePhaseV1,
    cost: FixedQ32,
    key: Vec<u8>,
) -> Result<usize, PublicTraceErrorV1> {
    owner.charge(
        (std::mem::size_of::<PublicTraceNodeV1>()
            + 2 * PUBLIC_TRACE_MAX_RECORDS_V1 * std::mem::size_of::<usize>()
            + 512) as u64,
    )?;
    if owner.preparation.nodes.len() >= MAX_NODES {
        return Err(PublicTraceErrorV1::Shape);
    }
    let index = owner.preparation.nodes.len();
    owner.preparation.nodes.push(PublicTraceNodeV1 {
        at,
        phase,
        cost,
        public_key: key,
        members: Vec::with_capacity(PUBLIC_TRACE_MAX_RECORDS_V1),
        children: Vec::with_capacity(PUBLIC_TRACE_MAX_RECORDS_V1),
    });
    Ok(index)
}

pub(super) fn begin(
    owner: &mut EpisodePublicTraceV1,
    context: &CohortContextInputV2,
) -> Result<(), PublicTraceErrorV1> {
    let index = allocate_node(
        owner,
        PublicTraceInstantV1 {
            tick: context.start_clock(),
            ordinal: 0,
        },
        PublicTracePhaseV1::Committed,
        context.accumulated_cost(),
        Vec::new(),
    )?;
    if index != 0 {
        return Err(PublicTraceErrorV1::Membership);
    }
    Ok(())
}

fn member(
    owner: &mut EpisodePublicTraceV1,
    node: usize,
    row: usize,
) -> Result<(), PublicTraceErrorV1> {
    owner.charge(16)?;
    let members = &mut owner.preparation.nodes[node].members;
    if members.len() >= PUBLIC_TRACE_MAX_RECORDS_V1
        || members.last().is_some_and(|previous| *previous >= row)
    {
        return Err(PublicTraceErrorV1::Membership);
    }
    members.push(row);
    Ok(())
}

pub(super) fn insert(
    owner: &mut EpisodePublicTraceV1,
    row: usize,
    record: &PublicTraceRecordInputV1,
) -> Result<FixedQ32, PublicTraceErrorV1> {
    let deadline = owner
        .preparation
        .context
        .as_ref()
        .ok_or(PublicTraceErrorV1::Identity)?
        .deadline();
    let mut node = 0_usize;
    member(owner, node, row)?;
    for (event_index, event) in record.events.iter().enumerate() {
        owner.charge(128)?;
        let previous = &owner.preparation.nodes[node];
        let same_tick = event.at.tick == previous.at.tick;
        let clock_ok = if same_tick {
            previous.at.ordinal.checked_add(1) == Some(event.at.ordinal)
        } else {
            event.at.tick > previous.at.tick
                && event.at.ordinal == 0
                && event.at.tick - previous.at.tick <= 9
        };
        if !clock_ok || event.at.tick > deadline {
            return Err(PublicTraceErrorV1::Clock {
                row,
                event: event_index,
            });
        }
        let (phase, cost) = advance(previous.phase, previous.cost, event, row, event_index)?;
        let key = prepare::event_key(owner, event)?;
        let children = owner.preparation.nodes[node].children.len();
        if let Some(&first) = owner.preparation.nodes[node].children.first()
            && owner.preparation.nodes[first].at != event.at
        {
            return Err(PublicTraceErrorV1::NextBoundary { node });
        }
        let mut found = None;
        for position in 0..children {
            let child = owner.preparation.nodes[node].children[position];
            let length = owner.preparation.nodes[child].public_key.len();
            owner.charge(16 + length as u64 + key.len() as u64)?;
            if owner.preparation.nodes[child].public_key == key {
                found = Some(child);
                break;
            }
        }
        let child = match found {
            Some(child) => {
                let existing = &owner.preparation.nodes[child];
                if existing.phase != phase || existing.cost != cost {
                    return Err(PublicTraceErrorV1::Membership);
                }
                child
            }
            None => {
                if children >= PUBLIC_TRACE_MAX_RECORDS_V1 {
                    return Err(PublicTraceErrorV1::Shape);
                }
                let child = allocate_node(owner, event.at, phase, cost, key)?;
                owner.charge(16)?;
                owner.preparation.nodes[node].children.push(child);
                child
            }
        };
        member(owner, child, row)?;
        node = child;
    }
    let terminal = &owner.preparation.nodes[node];
    if terminal.phase != PublicTracePhaseV1::Complete {
        return Err(PublicTraceErrorV1::Incomplete);
    }
    Ok(terminal.cost)
}

fn advance(
    phase: PublicTracePhaseV1,
    cost: FixedQ32,
    event: &PublicTraceEventInputV1,
    row: usize,
    index: usize,
) -> Result<(PublicTracePhaseV1, FixedQ32), PublicTraceErrorV1> {
    let phase_error = PublicTraceErrorV1::Phase { row, event: index };
    let payment_error = PublicTraceErrorV1::Payment { row, event: index };
    if phase == PublicTracePhaseV1::Complete {
        return Err(phase_error);
    }
    if !matches!(&event.signal, PublicTraceSignalV1::PaymentSettled { .. })
        && event.private_payment_receipt.is_some()
    {
        return Err(payment_error);
    }
    let next = match &event.signal {
        PublicTraceSignalV1::PrepayStarted if phase == PublicTracePhaseV1::Committed => {
            PublicTracePhaseV1::PrepayPending
        }
        PublicTraceSignalV1::StillPending
            if matches!(
                phase,
                PublicTracePhaseV1::PrepayPending | PublicTracePhaseV1::ServicePending
            ) =>
        {
            phase
        }
        PublicTraceSignalV1::Mark { .. } => phase,
        PublicTraceSignalV1::PaymentSettled { paid_fee } => {
            if phase != PublicTracePhaseV1::PrepayPending
                || event.private_payment_receipt.is_none_or(Digest32::is_zero)
            {
                return Err(payment_error);
            }
            let total = cost
                .raw()
                .checked_add(paid_fee.raw())
                .ok_or(PublicTraceErrorV1::Arithmetic)?;
            if !(0..=4 * Q).contains(&paid_fee.raw()) || !(0..=4 * Q).contains(&total) {
                return Err(PublicTraceErrorV1::CostDomain { row, event: index });
            }
            return Ok((PublicTracePhaseV1::PrepaySettled, FixedQ32::from_raw(total)));
        }
        PublicTraceSignalV1::ServiceStarted if phase == PublicTracePhaseV1::PrepaySettled => {
            PublicTracePhaseV1::ServicePending
        }
        PublicTraceSignalV1::ServiceDone if phase == PublicTracePhaseV1::ServicePending => {
            PublicTracePhaseV1::AwaitingAcknowledgement
        }
        PublicTraceSignalV1::Acknowledged
            if phase == PublicTracePhaseV1::AwaitingAcknowledgement =>
        {
            PublicTracePhaseV1::Complete
        }
        PublicTraceSignalV1::PrepayStarted
        | PublicTraceSignalV1::StillPending
        | PublicTraceSignalV1::ServiceStarted
        | PublicTraceSignalV1::ServiceDone
        | PublicTraceSignalV1::Acknowledged => return Err(phase_error),
    };
    Ok((next, cost))
}

/// A second bounded pass checks every partition against original row indices.
pub(super) fn finish(owner: &mut EpisodePublicTraceV1) -> Result<(), PublicTraceErrorV1> {
    let rows = owner.preparation.records.len();
    if owner.preparation.validated != rows
        || owner.preparation.terminal_values.len() != rows
        || owner.preparation.nodes.is_empty()
    {
        return Err(PublicTraceErrorV1::Membership);
    }
    for node in 0..owner.preparation.nodes.len() {
        owner.charge(256)?;
        let mut parent = [false; PUBLIC_TRACE_MAX_RECORDS_V1];
        let mut seen = [false; PUBLIC_TRACE_MAX_RECORDS_V1];
        let mass = owner.preparation.nodes[node].members.len();
        if mass == 0 {
            return Err(PublicTraceErrorV1::Membership);
        }
        for position in 0..mass {
            owner.charge(8)?;
            let row = owner.preparation.nodes[node].members[position];
            if row >= rows || parent[row] {
                return Err(PublicTraceErrorV1::Membership);
            }
            parent[row] = true;
        }
        if node == 0 && mass != rows {
            return Err(PublicTraceErrorV1::Membership);
        }
        let children = owner.preparation.nodes[node].children.len();
        let complete = owner.preparation.nodes[node].phase == PublicTracePhaseV1::Complete;
        if (children == 0) != complete {
            return Err(PublicTraceErrorV1::Membership);
        }
        let mut next_at = None;
        for position in 0..children {
            owner.charge(64)?;
            let child = owner.preparation.nodes[node].children[position];
            if child <= node || child >= owner.preparation.nodes.len() {
                return Err(PublicTraceErrorV1::Membership);
            }
            let at = owner.preparation.nodes[child].at;
            if next_at.is_some_and(|previous| previous != at) {
                return Err(PublicTraceErrorV1::NextBoundary { node });
            }
            next_at = Some(at);
            for offset in 0..owner.preparation.nodes[child].members.len() {
                owner.charge(8)?;
                let row = owner.preparation.nodes[child].members[offset];
                if row >= rows || !parent[row] || seen[row] {
                    return Err(PublicTraceErrorV1::Membership);
                }
                seen[row] = true;
            }
        }
        if !complete && parent != seen {
            return Err(PublicTraceErrorV1::Membership);
        }
    }
    Ok(())
}
