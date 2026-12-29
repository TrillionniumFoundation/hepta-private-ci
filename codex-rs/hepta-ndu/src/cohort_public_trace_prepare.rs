//! Bounded full-source validation and identity. It never invents observations.

use super::*;

pub(super) fn prepare(
    owner: &mut EpisodePublicTraceV1,
    input: &PublicTraceSourceInputV1,
) -> Result<(), PublicTraceErrorV1> {
    owner.charge(HEADER_WORK)?;
    validate_header(input)?;
    let mut total_mark = 0_usize;
    let mut row_mark = [0_usize; PUBLIC_TRACE_MAX_RECORDS_V1];
    for (row, record) in input.records.iter().enumerate() {
        owner.charge(256 + 256 * record.events.len().min(PUBLIC_TRACE_MAX_EVENTS_V1) as u64)?;
        if record.events.is_empty()
            || record.events.len() > PUBLIC_TRACE_MAX_EVENTS_V1
            || !bounded_id(&record.sample_id)
            || !bounded_id(&record.private_next_state)
        {
            return Err(PublicTraceErrorV1::Shape);
        }
        for event in &record.events {
            if let PublicTraceSignalV1::Mark { kind, bytes } = &event.signal {
                if !bounded_id(kind) || bytes.len() > PUBLIC_TRACE_MAX_MARK_BYTES_V1 {
                    return Err(PublicTraceErrorV1::Shape);
                }
                total_mark = total_mark
                    .checked_add(bytes.len())
                    .ok_or(PublicTraceErrorV1::Arithmetic)?;
                row_mark[row] += bytes.len();
                if total_mark > PUBLIC_TRACE_MAX_TOTAL_MARK_BYTES_V1 {
                    return Err(PublicTraceErrorV1::Shape);
                }
            }
        }
    }
    let reserve = MAX_CANONICAL_BYTES
        + MAX_NODES * std::mem::size_of::<PublicTraceNodeV1>()
        + PUBLIC_TRACE_MAX_RECORDS_V1
            * (std::mem::size_of::<PublicTraceRecordInputV1>()
                + std::mem::size_of::<RiccatiIntervalV1>());
    owner.charge(reserve as u64)?;
    owner.preparation.canonical = Vec::with_capacity(MAX_CANONICAL_BYTES);
    owner.preparation.nodes = Vec::with_capacity(MAX_NODES);
    owner.preparation.records = Vec::with_capacity(PUBLIC_TRACE_MAX_RECORDS_V1);
    owner.preparation.terminal_values = Vec::with_capacity(PUBLIC_TRACE_MAX_RECORDS_V1);
    owner.preparation.origin = Some(input.origin.clone());
    owner.preparation.context = Some(input.context.clone());
    header(owner, input)?;
    build::begin(owner, &input.context)?;
    for (row, record) in input.records.iter().enumerate() {
        let payload = row_mark[row];
        let copy = std::mem::size_of::<PublicTraceRecordInputV1>()
            + 2 * MAX_ID_BYTES
            + record.events.len() * (std::mem::size_of::<PublicTraceEventInputV1>() + MAX_ID_BYTES)
            + payload;
        owner.charge(4 * copy as u64)?;
        owner.preparation.records.push(record.clone());
        row_header(owner, record)?;
        if record.evidence.is_zero() {
            return Err(PublicTraceErrorV1::Identity);
        }
        for previous in 0..row {
            owner.charge(512)?;
            let prior = &owner.preparation.records[previous];
            if prior.sample_id == record.sample_id {
                return Err(PublicTraceErrorV1::DuplicateSample { row });
            }
            if prior.evidence == record.evidence {
                return Err(PublicTraceErrorV1::DuplicateEvidence { row });
            }
        }
        let gross = match record.completion {
            PublicTraceCompletionV1::Complete { gross_assessment } => gross_assessment,
            PublicTraceCompletionV1::Unknown => {
                return Err(PublicTraceErrorV1::UnknownCompletion { row });
            }
            PublicTraceCompletionV1::RightCensored => {
                return Err(PublicTraceErrorV1::RightCensored { row });
            }
            PublicTraceCompletionV1::Missing => {
                return Err(PublicTraceErrorV1::MissingCompletion { row });
            }
        };
        let cost = build::insert(owner, row, record)?;
        owner.charge(TERMINAL_WORK)?;
        let net = crate::riccati_terminal_assessment_v1(gross, cost)
            .map_err(PublicTraceErrorV1::Numeric)?;
        owner.preparation.terminal_values.push(net);
        owner.preparation.validated += 1;
        owner.charge(0)?;
    }
    build::finish(owner)?;
    owner.charge(owner.preparation.canonical.len() as u64)?;
    owner.preparation.digest = Some(Digest32::of_bytes(&owner.preparation.canonical));
    owner.charge(0)?;
    owner.preparation.complete = true;
    Ok(())
}

fn bounded_id(id: &StableId) -> bool {
    let len = id.as_str().len();
    len != 0 && len <= MAX_ID_BYTES
}

fn validate_header(input: &PublicTraceSourceInputV1) -> Result<(), PublicTraceErrorV1> {
    if std::mem::size_of::<usize>() > 8
        || std::mem::size_of::<PublicTraceNodeV1>() > 1_024
        || std::mem::size_of::<PublicTraceRecordInputV1>() > 1_024
        || std::mem::size_of::<PublicTraceEventInputV1>() > 512
        || std::mem::size_of::<RiccatiIntervalV1>() > 64
        || std::mem::size_of::<Option<RiccatiIntervalV1>>() > 128
        || std::mem::size_of::<PublicTraceValuationAttemptV1>() > 512
    {
        return Err(PublicTraceErrorV1::Shape);
    }
    let context = &input.context;
    let origin = &input.origin;
    let public = context.public_bindings();
    if input.records.is_empty() || input.records.len() > PUBLIC_TRACE_MAX_RECORDS_V1 {
        return Err(PublicTraceErrorV1::Shape);
    }
    if [
        origin.source_id(),
        origin.model_id(),
        context.state_id(),
        context.action_id(),
    ]
    .into_iter()
    .any(|id| !bounded_id(id))
        || [
            origin.dataset(),
            origin.model_revision(),
            origin.disclosure(),
            origin.units(),
            origin.terminal_assessor(),
            public.information(),
            public.pending(),
            public.eligibility(),
            public.preference(),
        ]
        .into_iter()
        .any(Digest32::is_zero)
        || context.deadline() > crate::RICCATI_MAX_CLOCK_V1
        || context.start_clock() > context.deadline()
        || !(0..=4 * Q).contains(&context.accumulated_cost().raw())
        || context
            .held_preference()
            .iter()
            .any(|p| !(-Q..=Q).contains(&p.raw()))
    {
        return Err(PublicTraceErrorV1::Identity);
    }
    Ok(())
}

pub(super) fn append(
    owner: &mut EpisodePublicTraceV1,
    bytes: &[u8],
) -> Result<(), PublicTraceErrorV1> {
    owner.charge(1 + bytes.len() as u64)?;
    let next = owner
        .preparation
        .canonical
        .len()
        .checked_add(bytes.len())
        .ok_or(PublicTraceErrorV1::Arithmetic)?;
    if next > MAX_CANONICAL_BYTES {
        return Err(PublicTraceErrorV1::Shape);
    }
    owner.preparation.canonical.extend_from_slice(bytes);
    Ok(())
}

fn append_id(owner: &mut EpisodePublicTraceV1, id: &StableId) -> Result<(), PublicTraceErrorV1> {
    append(owner, &(id.as_str().len() as u32).to_be_bytes())?;
    append(owner, id.as_str().as_bytes())
}

fn header(
    owner: &mut EpisodePublicTraceV1,
    input: &PublicTraceSourceInputV1,
) -> Result<(), PublicTraceErrorV1> {
    append(
        owner,
        b"hepta.ndu.complete-public-trace.declared-source.v1\0",
    )?;
    append_id(owner, input.origin.source_id())?;
    append_id(owner, input.origin.model_id())?;
    for digest in [
        input.origin.dataset(),
        input.origin.model_revision(),
        input.origin.disclosure(),
        input.origin.units(),
        input.origin.terminal_assessor(),
    ] {
        append(owner, digest.as_array())?;
    }
    let context = &input.context;
    append_id(owner, context.state_id())?;
    append_id(owner, context.action_id())?;
    let public = context.public_bindings();
    for digest in [
        public.information(),
        public.pending(),
        public.eligibility(),
        public.preference(),
    ] {
        append(owner, digest.as_array())?;
    }
    append(owner, &[context.start_clock(), context.deadline()])?;
    append(owner, &context.accumulated_cost().raw().to_be_bytes())?;
    for value in context.held_preference() {
        append(owner, &value.raw().to_be_bytes())?;
    }
    append(owner, &(input.records.len() as u32).to_be_bytes())
}

fn row_header(
    owner: &mut EpisodePublicTraceV1,
    record: &PublicTraceRecordInputV1,
) -> Result<(), PublicTraceErrorV1> {
    append(owner, &[1])?;
    append_id(owner, &record.sample_id)?;
    append(owner, record.evidence.as_array())?;
    append_id(owner, &record.private_next_state)?;
    append(owner, &(record.events.len() as u32).to_be_bytes())?;
    match record.completion {
        PublicTraceCompletionV1::Complete { gross_assessment } => {
            append(owner, &[0])?;
            append(owner, &gross_assessment.raw().to_be_bytes())
        }
        PublicTraceCompletionV1::Unknown => append(owner, &[1]),
        PublicTraceCompletionV1::RightCensored => append(owner, &[2]),
        PublicTraceCompletionV1::Missing => append(owner, &[3]),
    }
}

/// The full key is compared byte-for-byte; digest collisions cannot merge nodes.
pub(super) fn event_key(
    owner: &mut EpisodePublicTraceV1,
    event: &PublicTraceEventInputV1,
) -> Result<Vec<u8>, PublicTraceErrorV1> {
    owner.charge(EVENT_WORK)?;
    let mut key = Vec::with_capacity(MAX_KEY_BYTES);
    key.push(event.at.tick);
    key.extend_from_slice(&event.at.ordinal.to_be_bytes());
    match &event.signal {
        PublicTraceSignalV1::PrepayStarted => key.push(0),
        PublicTraceSignalV1::StillPending => key.push(1),
        PublicTraceSignalV1::Mark { kind, bytes } => {
            key.push(2);
            key.extend_from_slice(&(kind.as_str().len() as u32).to_be_bytes());
            key.extend_from_slice(kind.as_str().as_bytes());
            key.extend_from_slice(&(bytes.len() as u32).to_be_bytes());
            key.extend_from_slice(bytes);
        }
        PublicTraceSignalV1::PaymentSettled { paid_fee } => {
            key.push(3);
            key.extend_from_slice(&paid_fee.raw().to_be_bytes());
        }
        PublicTraceSignalV1::ServiceStarted => key.push(4),
        PublicTraceSignalV1::ServiceDone => key.push(5),
        PublicTraceSignalV1::Acknowledged => key.push(6),
    }
    if key.len() > MAX_KEY_BYTES {
        return Err(PublicTraceErrorV1::Shape);
    }
    append(owner, &(key.len() as u32).to_be_bytes())?;
    append(owner, &key)?;
    match event.private_payment_receipt {
        Some(digest) => {
            append(owner, &[1])?;
            append(owner, digest.as_array())?;
        }
        None => append(owner, &[0])?,
    }
    Ok(key)
}
