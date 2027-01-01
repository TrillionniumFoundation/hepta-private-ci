//! Complete typed transport for both projection digest domains.
//!
//! HIA owns field sequencing, canonical framing, signed byte order and SHA-256.
//! Rust sends original values as a little-endian typed tape. A chunk can end at
//! any byte, including inside a length, number or UTF-8 value. The fixed chunk
//! capacity is never a bound on the complete projection or any text field.
//!
//! Workspace comparisons below check this private synchronous call's progress.
//! They do not authenticate arbitrary externally supplied hash state.

use codex_hepta_contracts::Sha256Digest;

use crate::CognitiveStoreError;
use crate::cognitive_kg_store::ProjectionEdge;
use crate::cognitive_kg_store::ProjectionHead;
use crate::cognitive_kg_store::ProjectionNode;

#[path = "memory_projection_digest_memo_native.rs"]
mod memo;

const HEADER_BYTES: usize = 64;
const REPLY_BYTES: usize = 160;
const WORKSPACE_BYTES: usize = 608;
const CHUNK_BYTES: usize = 65_536;
const MAX_SOURCE_BYTES: usize = 1_048_576;
const MAX_SHA_BYTES: u64 = (1_u64 << 61) - 1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Domain {
    Heads = 1,
    Output = 2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Action {
    Begin = 1,
    Chunk = 2,
    Finish = 3,
}

#[derive(Clone, Copy)]
enum Field {
    Text,
    Number,
    Optional,
}

const HEAD_FIELDS: [Field; 6] = [
    Field::Text,
    Field::Number,
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Text,
];
const NODE_FIELDS: [Field; 10] = [
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Number,
    Field::Optional,
    Field::Text,
    Field::Number,
    Field::Text,
    Field::Number,
];
const EDGE_FIELDS: [Field; 11] = [
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Text,
    Field::Number,
    Field::Optional,
    Field::Text,
    Field::Number,
    Field::Text,
    Field::Number,
];

fn boundary(message: impl Into<String>) -> CognitiveStoreError {
    CognitiveStoreError::NativeBoundary(message.into())
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, CognitiveStoreError> {
    let end = offset
        .checked_add(8)
        .ok_or_else(|| boundary("projection digest word offset overflow"))?;
    let value: [u8; 8] = bytes
        .get(offset..end)
        .ok_or_else(|| boundary("projection digest reply or workspace is truncated"))?
        .try_into()
        .map_err(|_| boundary("projection digest word has the wrong extent"))?;
    Ok(u64::from_le_bytes(value))
}

struct Session {
    domain: Domain,
    first: u64,
    second: u64,
    sequence: u64,
    typed_bytes: u64,
    chunk_bytes: usize,
    packet: Vec<u8>,
    reply: [u8; REPLY_BYTES],
    workspace: [u8; WORKSPACE_BYTES],
    memo: Option<memo::Lease>,
}

impl Session {
    #[cfg(test)]
    fn start(
        domain: Domain,
        first_count: usize,
        second_count: usize,
        chunk_bytes: usize,
    ) -> Result<Self, CognitiveStoreError> {
        Self::start_with_memo(domain, first_count, second_count, chunk_bytes, false)
    }

    fn start_cached(
        domain: Domain,
        first_count: usize,
        second_count: usize,
        chunk_bytes: usize,
    ) -> Result<Self, CognitiveStoreError> {
        Self::start_with_memo(domain, first_count, second_count, chunk_bytes, true)
    }

    fn start_with_memo(
        domain: Domain,
        first_count: usize,
        second_count: usize,
        chunk_bytes: usize,
        use_memo: bool,
    ) -> Result<Self, CognitiveStoreError> {
        Self::start_with_owner(domain, first_count, second_count, chunk_bytes, || {
            if use_memo {
                memo::Lease::acquire()
            } else {
                Ok(None)
            }
        })
    }

    fn start_with_owner(
        domain: Domain,
        first_count: usize,
        second_count: usize,
        chunk_bytes: usize,
        owner: impl FnOnce() -> Result<Option<memo::Lease>, CognitiveStoreError>,
    ) -> Result<Self, CognitiveStoreError> {
        if chunk_bytes == 0 || chunk_bytes > MAX_SOURCE_BYTES - HEADER_BYTES {
            return Err(boundary("projection digest chunk extent is invalid"));
        }
        let first = u64::try_from(first_count)
            .map_err(|_| boundary("projection digest first row count is not representable"))?;
        let second = u64::try_from(second_count)
            .map_err(|_| boundary("projection digest second row count is not representable"))?;
        let mut packet = Vec::with_capacity(HEADER_BYTES + chunk_bytes);
        packet.resize(HEADER_BYTES, 0);
        let memo = owner()?;
        let mut session = Self {
            domain,
            first,
            second,
            sequence: 0,
            typed_bytes: 0,
            chunk_bytes,
            packet,
            reply: [0; REPLY_BYTES],
            workspace: [0; WORKSPACE_BYTES],
            memo,
        };
        session.exchange(Action::Begin)?;
        Ok(session)
    }

    fn exchange(&mut self, action: Action) -> Result<(), CognitiveStoreError> {
        let payload = u64::try_from(self.packet.len() - HEADER_BYTES)
            .map_err(|_| boundary("projection digest chunk length is not representable"))?;
        let expected_sequence = self
            .sequence
            .checked_add(1)
            .ok_or_else(|| boundary("projection digest sequence overflow"))?;
        let expected_typed = self
            .typed_bytes
            .checked_add(payload)
            .ok_or_else(|| boundary("projection digest typed extent overflow"))?;
        let header = [
            if self.memo.is_some() {
                memo::CACHED_VERSION
            } else {
                1
            },
            action as u64,
            self.domain as u64,
            self.sequence,
            self.first,
            self.second,
            payload,
            self.typed_bytes,
        ];
        for (destination, value) in self.packet[..HEADER_BYTES].chunks_exact_mut(8).zip(header) {
            destination.copy_from_slice(&value.to_le_bytes());
        }
        let written = if let Some(memo) = self.memo.as_mut() {
            memo.exchange(&self.packet, &mut self.reply, &mut self.workspace)?
        } else {
            codex_utils_hia_native::memory_projection_digest(
                &self.packet,
                &mut self.reply,
                &mut self.workspace,
            )
            .map_err(|error| boundary(format!("projection digest native ABI: {error}")))?
        };
        self.admit(action, written, expected_sequence, expected_typed)?;
        self.sequence = expected_sequence;
        self.typed_bytes = expected_typed;
        self.packet.truncate(HEADER_BYTES);
        Ok(())
    }

    fn admit(
        &self,
        action: Action,
        written: u32,
        expected_sequence: u64,
        expected_typed: u64,
    ) -> Result<(), CognitiveStoreError> {
        if written != REPLY_BYTES as u32 {
            return Err(boundary("projection digest native reply length is invalid"));
        }
        let life = if action == Action::Finish { 2 } else { 1 };
        let header = [
            (0, 1),
            (8, action as u64),
            (16, expected_sequence),
            (24, self.domain as u64),
            (32, expected_typed),
            (96, self.first),
            (104, self.second),
            (144, life),
            (152, 0),
        ];
        for (offset, expected) in header {
            if word(&self.reply, offset)? != expected {
                return Err(boundary("projection digest native reply identity changed"));
            }
        }
        if word(&self.workspace, 0)? != 1 || word(&self.workspace, 56)? != 0 {
            return Err(boundary("projection digest workspace header is invalid"));
        }
        for (reply_offset, workspace_offset) in [
            (16, 40),
            (24, 32),
            (32, 48),
            (40, 16),
            (48, 128),
            (56, 136),
            (64, 144),
            (72, 152),
            (80, 160),
            (88, 176),
            (96, 184),
            (104, 192),
            (144, 8),
        ] {
            if word(&self.reply, reply_offset)? != word(&self.workspace, workspace_offset)? {
                return Err(boundary(
                    "projection digest reply disagrees with its private workspace",
                ));
            }
        }
        if self.workspace[200..320].iter().any(|byte| *byte != 0) {
            return Err(boundary(
                "projection digest workspace reserved bytes changed",
            ));
        }
        let total = word(&self.reply, 40)?;
        let buffered = word(&self.workspace, 24)?;
        let expected_buffered = if action == Action::Finish {
            0
        } else {
            total & 63
        };
        if total > MAX_SHA_BYTES || expected_typed > total || buffered != expected_buffered {
            return Err(boundary(
                "projection digest complete byte progress is invalid",
            ));
        }
        self.admit_cursor(action, total)?;
        if action == Action::Finish {
            let mut state_digest = [0_u8; 32];
            for (index, destination) in state_digest.chunks_exact_mut(8).enumerate() {
                destination.copy_from_slice(&word(&self.workspace, 320 + 8 * index)?.to_be_bytes());
            }
            if self.reply[112..144] != state_digest {
                return Err(boundary(
                    "projection digest final bytes disagree with its private state",
                ));
            }
        } else if self.reply[112..144].iter().any(|byte| *byte != 0) {
            return Err(boundary("projection digest returned premature final bytes"));
        }
        Ok(())
    }

    fn admit_cursor(&self, action: Action, total: u64) -> Result<(), CognitiveStoreError> {
        let phase = word(&self.reply, 48)?;
        let row = word(&self.reply, 56)?;
        let field = word(&self.reply, 64)?;
        let stage = word(&self.reply, 72)?;
        let remaining = word(&self.reply, 80)?;
        let have = word(&self.reply, 88)?;
        let accum = word(&self.workspace, 168)?;
        if action == Action::Begin {
            let domain_bytes = match self.domain {
                Domain::Heads => b"hepta:cognitive:kg-projection-input:v1".len(),
                Domain::Output => b"hepta:cognitive:kg-projection-output:v1".len(),
            };
            if (phase, row, field, stage, remaining, have, accum) != (0, 0, 0, 0, 0, 0, 0)
                || total != 8 + domain_bytes as u64
            {
                return Err(boundary("projection digest begin state is invalid"));
            }
        }
        if phase == 4 {
            if (row, field, stage, remaining, have, accum) == (0, 0, 0, 0, 0, 0) {
                return Ok(());
            }
            return Err(boundary("projection digest complete cursor is invalid"));
        }
        if action == Action::Finish || remaining > MAX_SHA_BYTES - total {
            return Err(boundary(
                "projection digest finished before its complete typed population",
            ));
        }
        let field_index = usize::try_from(field)
            .map_err(|_| boundary("projection digest field index is not representable"))?;
        let kind = match phase {
            0 if row == 0 && field == 0 => Some(&Field::Text),
            1 if self.domain == Domain::Heads && row < self.first => HEAD_FIELDS.get(field_index),
            2 if self.domain == Domain::Output && row < self.first => NODE_FIELDS.get(field_index),
            3 if self.domain == Domain::Output && row < self.second => EDGE_FIELDS.get(field_index),
            _ => None,
        }
        .ok_or_else(|| boundary("projection digest cursor is outside the complete source rows"))?;
        let valid = match stage {
            0 => have <= 7 && remaining == 0 && accum >> (have * 8) == 0,
            1 => matches!(kind, Field::Text) && remaining > 0 && have == 0 && accum == 0,
            2 => matches!(kind, Field::Optional) && remaining == 0 && have == 0 && accum == 0,
            _ => false,
        };
        if !valid {
            return Err(boundary("projection digest partial typed value is invalid"));
        }
        Ok(())
    }

    fn feed(&mut self, mut bytes: &[u8]) -> Result<(), CognitiveStoreError> {
        while !bytes.is_empty() {
            let room = self.chunk_bytes - (self.packet.len() - HEADER_BYTES);
            let take = room.min(bytes.len());
            self.packet.extend_from_slice(&bytes[..take]);
            bytes = &bytes[take..];
            if self.packet.len() - HEADER_BYTES == self.chunk_bytes {
                self.exchange(Action::Chunk)?;
            }
        }
        Ok(())
    }

    fn text(&mut self, value: &str) -> Result<(), CognitiveStoreError> {
        let length = u64::try_from(value.len())
            .map_err(|_| boundary("projection digest text length is not representable"))?;
        self.feed(&length.to_le_bytes())?;
        self.feed(value.as_bytes())
    }

    fn number(&mut self, value: i64) -> Result<(), CognitiveStoreError> {
        self.feed(&value.to_le_bytes())
    }

    fn optional(&mut self, value: Option<i64>) -> Result<(), CognitiveStoreError> {
        match value {
            None => self.feed(&[0]),
            Some(value) => {
                self.feed(&[1])?;
                self.number(value)
            }
        }
    }

    fn finish(mut self) -> Result<Sha256Digest, CognitiveStoreError> {
        if self.packet.len() != HEADER_BYTES {
            self.exchange(Action::Chunk)?;
        }
        self.exchange(Action::Finish)?;
        let digest: [u8; 32] = self.reply[112..144]
            .try_into()
            .map_err(|_| boundary("projection digest final extent is invalid"))?;
        if let Some(memo) = self.memo.as_mut() {
            memo.release()?;
        }
        Ok(Sha256Digest::from_sha256_output(digest.into()))
    }
}

pub(super) fn input_heads_digest(
    scope: &str,
    heads: &[ProjectionHead],
) -> Result<Sha256Digest, CognitiveStoreError> {
    input_with_chunks(scope, heads, CHUNK_BYTES)
}

fn input_with_chunks(
    scope: &str,
    heads: &[ProjectionHead],
    chunk_bytes: usize,
) -> Result<Sha256Digest, CognitiveStoreError> {
    let mut session = Session::start_cached(
        Domain::Heads,
        heads.len(),
        /*second_count*/ 0,
        chunk_bytes,
    )?;
    session.text(scope)?;
    for head in heads {
        session.text(&head.memory_id)?;
        session.number(head.revision)?;
        session.text(&head.content_sha256)?;
        session.text(&head.verification)?;
        session.text(&head.lifecycle)?;
        session.text(&head.fact_set_sha256)?;
    }
    session.finish()
}

pub(super) fn output_digest(
    scope: &str,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<Sha256Digest, CognitiveStoreError> {
    output_with_chunks(scope, nodes, edges, CHUNK_BYTES)
}

fn output_with_chunks(
    scope: &str,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
    chunk_bytes: usize,
) -> Result<Sha256Digest, CognitiveStoreError> {
    let mut session = Session::start_cached(Domain::Output, nodes.len(), edges.len(), chunk_bytes)?;
    session.text(scope)?;
    for node in nodes {
        session.text(&node.node_id)?;
        session.text(&node.canonical_entity_id)?;
        session.text(&node.entity_type)?;
        session.text(&node.label)?;
        session.number(node.valid_from)?;
        session.optional(node.valid_to)?;
        session.text(&node.memory_id)?;
        session.number(node.memory_revision)?;
        session.text(&node.source_id)?;
        session.number(node.source_revision)?;
    }
    for edge in edges {
        session.text(&edge.edge_id)?;
        session.text(&edge.canonical_relation_id)?;
        session.text(&edge.from_node_id)?;
        session.text(&edge.to_node_id)?;
        session.text(&edge.relation)?;
        session.number(edge.valid_from)?;
        session.optional(edge.valid_to)?;
        session.text(&edge.memory_id)?;
        session.number(edge.memory_revision)?;
        session.text(&edge.source_id)?;
        session.number(edge.source_revision)?;
    }
    session.finish()
}

#[cfg(test)]
#[path = "memory_projection_digest_native_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "memory_projection_digest_memo_tests.rs"]
mod memo_tests;
