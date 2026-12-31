use super::super::PlannerJournalEntryV1;
use super::super::PlannerJournalError;
use super::super::PlannerJournalHeadV1;
use super::transport::Fault;
use super::transport::MAX_RECORDS;
use super::transport::Mode;
use super::transport::RECORD;
use super::transport::REPLY;
use super::transport::REQUEST;
use super::transport::Request;
use super::transport::WORKSPACE;
use super::transport::digest;
use super::transport::entry;
use super::transport::word;
use codex_hepta_types::Digest32;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Reply {
    pub(super) error: Option<PlannerJournalError>,
    pub(super) head: PlannerJournalHeadV1,
    pub(super) selected: Option<Digest32>,
    pub(super) contains: bool,
    pub(super) appended: bool,
    pub(super) entries: Vec<PlannerJournalEntryV1>,
    pub(super) wire: Vec<u8>,
}

fn require(value: bool, fault: Fault) -> Result<(), Fault> {
    if value { Ok(()) } else { Err(fault) }
}

fn code(status: u64, detail: u64) -> Result<PlannerJournalError, Fault> {
    use PlannerJournalError::*;
    require(status == 10 || detail == 0, Fault::Metadata)?;
    Ok(match status {
        1 => EmptyDigest,
        2 => RecordLimitExceeded,
        3 => IdentityConflict,
        4 => DuplicateSerializedIdentity,
        5 => CorruptHeader,
        6 => Truncated,
        7 => CorruptSequence,
        8 => CorruptPredecessor,
        9 => CorruptEntryDigest,
        10 if (4..=255).contains(&detail) => UnknownKind(detail as u8),
        11 => InvalidSnapshotRecord,
        12 => InvalidDecisionRecord,
        13 => DecisionNotRecorded,
        14 => RevocationTargetNotRecorded,
        15 => RevokedPlan,
        _ => return Err(Fault::Metadata),
    })
}

fn matches_workspace(workspace: &[u8], value: Digest32) -> Result<(), Fault> {
    for (index, chunk) in value.as_array().chunks_exact(8).enumerate() {
        require(
            chunk == word(workspace, 320 + index * 8).to_be_bytes(),
            Fault::Workspace,
        )?;
    }
    Ok(())
}

fn unchanged_workspace(workspace: &[u8]) -> Result<(), Fault> {
    require(workspace.iter().all(|value| *value == 0), Fault::Workspace)
}

fn matches_head(
    head: PlannerJournalHeadV1,
    last: Option<&PlannerJournalEntryV1>,
) -> Result<(), Fault> {
    let expected = last.map_or_else(PlannerJournalHeadV1::empty, |value| PlannerJournalHeadV1 {
        sequence: value.sequence,
        entry_digest: value.entry_digest,
    });
    require(head == expected, Fault::Metadata)
}

fn raw_entry(request: &Request, index: usize) -> Result<PlannerJournalEntryV1, Fault> {
    require(index < request.records, Fault::Entry)?;
    let offset = REQUEST + RECORD * index;
    entry(
        request
            .bytes
            .get(offset..offset + RECORD)
            .ok_or(Fault::Frame)?,
    )
}

fn previous_head(request: &Request, head: PlannerJournalHeadV1) -> Result<(), Fault> {
    if request.records == 0 {
        matches_head(head, None)
    } else {
        matches_head(head, Some(&raw_entry(request, request.records - 1)?))
    }
}

fn matches_wire_entry(raw: &[u8], value: &PlannerJournalEntryV1) -> Result<(), Fault> {
    require(raw.len() == 137, Fault::Frame)?;
    require(
        raw[..8] == value.sequence.to_be_bytes() && raw[8] == value.kind.tag(),
        Fault::Entry,
    )?;
    for (index, value) in [
        value.identity_digest,
        value.payload_digest,
        value.predecessor_entry_digest,
        value.entry_digest,
    ]
    .into_iter()
    .enumerate()
    {
        require(
            &raw[9 + 32 * index..41 + 32 * index] == value.as_array(),
            Fault::Entry,
        )?;
    }
    Ok(())
}

fn error_reply(
    request: &Request,
    bytes: &[u8],
    written: usize,
    workspace: &[u8],
) -> Result<Reply, Fault> {
    let status = word(bytes, 8);
    let error = code(status, word(bytes, 152))?;
    require(
        written == REPLY && bytes[32..136].iter().all(|v| *v == 0) && word(bytes, 136) == u64::MAX,
        Fault::Metadata,
    )?;
    let index = word(bytes, 144);
    match request.mode {
        Mode::Append => {
            require(
                matches!(status, 1 | 2 | 3 | 11 | 12 | 13 | 14 | 15),
                Fault::Metadata,
            )?;
            unchanged_workspace(workspace)?;
            if status == 3 {
                require(index < request.records as u64, Fault::Metadata)?;
                let previous = raw_entry(request, index as usize)?;
                require(
                    previous.identity_digest == digest(&request.bytes, 40),
                    Fault::Entry,
                )?;
            } else {
                require(index == u64::MAX, Fault::Metadata)?;
            }
        }
        Mode::Reopen => {
            require(status != 3, Fault::Metadata)?;
            if matches!(status, 2 | 5 | 6) {
                require(index == u64::MAX, Fault::Metadata)?;
                unchanged_workspace(workspace)?;
            } else {
                require(index < request.records as u64, Fault::Metadata)?;
                if index == 0 && matches!(status, 7 | 8 | 10) {
                    unchanged_workspace(workspace)?;
                }
            }
        }
        Mode::Export | Mode::Query => return Err(Fault::Metadata),
    }
    Ok(Reply {
        error: Some(error),
        head: PlannerJournalHeadV1::empty(),
        selected: None,
        contains: false,
        appended: false,
        entries: Vec::new(),
        wire: Vec::new(),
    })
}

pub(super) fn admit(
    request: &Request,
    bytes: &[u8],
    workspace: &[u8],
    written: u32,
) -> Result<Reply, Fault> {
    let written = written as usize;
    require(
        request.bytes.len() >= REQUEST
            && request.records <= MAX_RECORDS
            && bytes.len() == request.capacity
            && written >= REPLY
            && written <= bytes.len()
            && workspace.len() == WORKSPACE,
        Fault::Frame,
    )?;
    require(
        bytes[written..].iter().all(|value| *value == 0),
        Fault::Frame,
    )?;
    require(
        workspace[192..320].iter().all(|value| *value == 0),
        Fault::Workspace,
    )?;
    require(
        word(bytes, 0) == 1
            && word(bytes, 16) == request.mode as u64
            && word(bytes, 24) == request.bytes.len() as u64
            && bytes[160..320] == request.bytes[..REQUEST],
        Fault::Metadata,
    )?;
    if word(bytes, 8) != 0 {
        return error_reply(request, bytes, written, workspace);
    }
    require(
        word(bytes, 144) == u64::MAX
            && word(bytes, 152) == 0
            && word(bytes, 32) <= MAX_RECORDS as u64
            && word(bytes, 80) <= 1
            && word(bytes, 120) <= 1
            && word(bytes, 128) <= 1,
        Fault::Metadata,
    )?;
    let count = word(bytes, 32) as usize;
    let head = PlannerJournalHeadV1 {
        sequence: word(bytes, 40),
        entry_digest: digest(bytes, 48),
    };
    let selected = match word(bytes, 80) {
        0 => {
            require(digest(bytes, 88).is_zero(), Fault::Metadata)?;
            None
        }
        1 => {
            let value = digest(bytes, 88);
            require(!value.is_zero(), Fault::Metadata)?;
            Some(value)
        }
        _ => return Err(Fault::Metadata),
    };
    let mut reply = Reply {
        error: None,
        head,
        selected,
        contains: word(bytes, 120) == 1,
        appended: word(bytes, 128) == 1,
        entries: Vec::new(),
        wire: Vec::new(),
    };
    if request.mode != Mode::Append {
        require(
            !reply.appended && word(bytes, 136) == u64::MAX,
            Fault::Metadata,
        )?;
    }
    if request.mode != Mode::Query {
        require(!reply.contains, Fault::Metadata)?;
    }
    match request.mode {
        Mode::Query => {
            require(count == request.records && written == REPLY, Fault::Frame)?;
            previous_head(request, head)?;
            unchanged_workspace(workspace)?;
        }
        Mode::Export => {
            require(
                count == request.records && written == REPLY + 12 + 137 * count,
                Fault::Frame,
            )?;
            previous_head(request, head)?;
            unchanged_workspace(workspace)?;
            let wire = &bytes[REPLY..written];
            require(
                &wire[..8] == b"HCPJNL01" && wire[8..12] == (count as u32).to_be_bytes(),
                Fault::Metadata,
            )?;
            for index in 0..count {
                matches_wire_entry(
                    &wire[12 + index * 137..12 + (index + 1) * 137],
                    &raw_entry(request, index)?,
                )?;
            }
            reply.wire = wire.to_vec();
        }
        Mode::Append => {
            require(
                written == REPLY + RECORD && count == request.records + usize::from(reply.appended),
                Fault::Frame,
            )?;
            let returned = entry(&bytes[REPLY..written])?;
            require(
                u64::from(returned.kind.tag()) == word(&request.bytes, 32)
                    && returned.identity_digest == digest(&request.bytes, 40)
                    && returned.payload_digest == digest(&request.bytes, 72),
                Fault::Entry,
            )?;
            if reply.appended {
                require(
                    word(bytes, 136) == request.records as u64 && returned.sequence == count as u64,
                    Fault::Metadata,
                )?;
                let predecessor = if request.records == 0 {
                    Digest32::ZERO
                } else {
                    raw_entry(request, request.records - 1)?.entry_digest
                };
                require(
                    returned.predecessor_entry_digest == predecessor,
                    Fault::Entry,
                )?;
                matches_head(head, Some(&returned))?;
                matches_workspace(workspace, returned.entry_digest)?;
            } else {
                let index = word(bytes, 136);
                require(index < request.records as u64, Fault::Metadata)?;
                require(
                    returned == raw_entry(request, index as usize)?,
                    Fault::Entry,
                )?;
                previous_head(request, head)?;
                unchanged_workspace(workspace)?;
            }
            reply.entries.push(returned);
        }
        Mode::Reopen => {
            require(
                count == request.records && written == REPLY + RECORD * count,
                Fault::Frame,
            )?;
            let wire = &request.bytes[REQUEST..];
            require(
                word(&request.bytes, 16) == (12 + 137 * count) as u64
                    && wire.len() == 12 + 137 * count,
                Fault::Frame,
            )?;
            require(
                &wire[..8] == b"HCPJNL01" && wire[8..12] == (count as u32).to_be_bytes(),
                Fault::Metadata,
            )?;
            for index in 0..count {
                let returned = entry(&bytes[REPLY + RECORD * index..REPLY + RECORD * (index + 1)])?;
                require(returned.sequence == index as u64 + 1, Fault::Entry)?;
                matches_wire_entry(&wire[12 + index * 137..12 + (index + 1) * 137], &returned)?;
                reply.entries.push(returned);
            }
            matches_head(head, reply.entries.last())?;
            if count > 0 {
                matches_workspace(workspace, head.entry_digest)?;
            } else {
                unchanged_workspace(workspace)?;
            }
        }
    }
    Ok(reply)
}
