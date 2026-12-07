use super::ExternalAgentSessionMigration;
use super::PendingSessionImport;
use super::SessionImportTarget;
use super::SessionMetadataMode;
use super::export::imported_session_from_parsed;
use super::records_cla;
use super::records_cur;
use super::validate_import_target;
use serde_json::Value as JsonValue;
use sha2::Digest;
use sha2::Sha256;
use std::fmt;
use std::fs::OpenOptions;
use std::io;
use std::io::BufReader;
use std::io::Cursor;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

const MAX_SOURCE_BYTES: usize = 8 * 1024 * 1024;
const MAX_RECORD_BYTES: usize = 1024 * 1024;
const MAX_SOURCE_RECORDS: usize = 16_384;
const MAX_TOOL_BLOCKS_PER_RECORD: usize = 1_024;

/// A prepared display import paired with the exact source bytes read for that import.
///
/// This is observation material, not permission to train, publish, execute a tool, or
/// update a model. It carries no verified teacher identity or task-success receipt.
/// Existing import APIs remain display-only; callers opt in through the separate
/// `prepare_observed_session_import` entry point.
#[derive(Debug)]
pub struct ObservedSessionImport {
    pending: Option<PendingSessionImport>,
    observation: ExternalSessionObservation,
}

impl ObservedSessionImport {
    pub fn pending_import(&self) -> Option<&PendingSessionImport> {
        self.pending.as_ref()
    }

    pub fn observation(&self) -> &ExternalSessionObservation {
        &self.observation
    }

    pub fn into_parts(self) -> (Option<PendingSessionImport>, ExternalSessionObservation) {
        (self.pending, self.observation)
    }
}

/// Exact, bounded UTF-8 JSONL bytes from one local file read, before display projection.
///
/// All source declarations, including identifiers, permission claims, metadata,
/// unsupported records and malformed JSON lines, remain in `source_text`. A digest
/// identifies these bytes; it does not authenticate their author or grant any right.
/// A pathname and unchanged file metadata do not prove an adversarially atomic snapshot.
/// Callers must separately obtain current permission before retention or further use.
/// This object is not written to model context, H7, training storage or a remote sink.
pub struct ExternalSessionObservation {
    source_path: PathBuf,
    source_text: String,
    content_sha256: String,
    metadata_mode: SessionMetadataMode,
    display_cwd_fallback: Option<PathBuf>,
    display_timestamp_fallback: Option<i64>,
}

impl fmt::Debug for ExternalSessionObservation {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ExternalSessionObservation")
            .field("source_path", &self.source_path)
            .field("source_bytes", &self.source_text.len())
            .field("content_sha256", &self.content_sha256)
            .field("metadata_mode", &self.metadata_mode)
            .finish_non_exhaustive()
    }
}

impl ExternalSessionObservation {
    pub fn source_path(&self) -> &Path {
        &self.source_path
    }

    pub fn source_text(&self) -> &str {
        &self.source_text
    }

    pub fn content_sha256(&self) -> &str {
        &self.content_sha256
    }

    pub fn metadata_mode(&self) -> SessionMetadataMode {
        self.metadata_mode
    }

    /// A display fallback, never a source-declared project directory.
    pub fn display_cwd_fallback(&self) -> Option<&Path> {
        self.display_cwd_fallback.as_deref()
    }

    /// File-mtime fallback used by the existing Cur display parser, not event time.
    pub fn display_timestamp_fallback(&self) -> Option<i64> {
        self.display_timestamp_fallback
    }

    pub fn records(&self) -> impl Iterator<Item = ObservedSourceRecord<'_>> {
        let mut byte_offset = 0;
        let mut prefix = Sha256::new();
        self.source_text
            .split_inclusive('\n')
            .enumerate()
            .map(move |(index, raw)| {
                prefix.update(raw.as_bytes());
                let record = ObservedSourceRecord {
                    source_sha256: &self.content_sha256,
                    source_prefix_sha256: format!("{:x}", prefix.clone().finalize()),
                    line_number: index + 1,
                    byte_offset,
                    raw,
                };
                byte_offset += raw.len();
                record
            })
    }

    /// Returns only bytes appended after an exact, newline-closed previous prefix.
    ///
    /// This checks observed material continuity, not physical-event identity, source
    /// authenticity, authorization or durable exactly-once processing. Original
    /// session/event/call declarations remain in the original JSON. A whole-file SHA
    /// is a revision commitment and must never be used to relabel its old prefix as
    /// new training samples. An unchanged read has an empty suffix, even if its old
    /// last line is unclosed. Only a strict append requires a closed old last line.
    /// A changed display timestamp fallback is reported separately from raw equality.
    /// The ordinary `append_existing_session` cold-thread and full display-prefix
    /// checks are still required for any display append; this method writes nothing.
    pub fn appended_records_since<'a>(
        &'a self,
        previous: &ExternalSessionObservation,
    ) -> io::Result<ObservedSourceSuffix<'a>> {
        if self.source_path != previous.source_path
            || self.metadata_mode != previous.metadata_mode
            || self.display_cwd_fallback != previous.display_cwd_fallback
            || !self.source_text.starts_with(previous.source_text.as_str())
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "source path, parser, fallback directory or original byte prefix changed",
            ));
        }
        if self.source_text.len() != previous.source_text.len()
            && !previous.source_text.is_empty()
            && !previous.source_text.ends_with('\n')
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "previous source ends with an unclosed record; no append cursor is established",
            ));
        }
        let relation = if self.source_text.len() != previous.source_text.len() {
            ObservedSourceRelation::Appended
        } else if self.display_timestamp_fallback != previous.display_timestamp_fallback {
            ObservedSourceRelation::UnchangedBytesWithDifferentDisplayContext
        } else {
            ObservedSourceRelation::SameObservation
        };
        Ok(ObservedSourceSuffix {
            current: self,
            start_line: previous.source_text.split_inclusive('\n').count(),
            start_byte: previous.source_text.len(),
            previous_content_sha256: previous.content_sha256.clone(),
            previous_display_timestamp_fallback: previous.display_timestamp_fallback,
            relation,
        })
    }
}

/// These relations describe recorded local material, never vendor or physical identity.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ObservedSourceRelation {
    SameObservation,
    UnchangedBytesWithDifferentDisplayContext,
    Appended,
}

/// A view of a verified raw-byte suffix. Re-reading it is allowed; consumption and
/// training deduplication still need a separate durable, authorized owner protocol.
#[derive(Debug)]
pub struct ObservedSourceSuffix<'a> {
    current: &'a ExternalSessionObservation,
    start_line: usize,
    start_byte: usize,
    previous_content_sha256: String,
    previous_display_timestamp_fallback: Option<i64>,
    relation: ObservedSourceRelation,
}

impl ObservedSourceSuffix<'_> {
    pub fn relation(&self) -> ObservedSourceRelation {
        self.relation
    }

    pub fn previous_content_sha256(&self) -> &str {
        &self.previous_content_sha256
    }

    pub fn source_content_sha256(&self) -> &str {
        self.current.content_sha256()
    }

    pub fn raw_suffix(&self) -> &str {
        &self.current.source_text[self.start_byte..]
    }

    pub fn display_timestamp_fallback_changed(&self) -> bool {
        self.previous_display_timestamp_fallback != self.current.display_timestamp_fallback
    }

    pub fn records(&self) -> impl Iterator<Item = ObservedSourceRecord<'_>> {
        self.current.records().skip(self.start_line)
    }
}

/// A byte location in the observed source, not a synthesized vendor event identifier.
#[derive(Debug)]
pub struct ObservedSourceRecord<'a> {
    source_sha256: &'a str,
    source_prefix_sha256: String,
    line_number: usize,
    byte_offset: usize,
    raw: &'a str,
}

impl ObservedSourceRecord<'_> {
    pub fn source_sha256(&self) -> &str {
        self.source_sha256
    }

    /// Hash of bytes through this record, stable under a verified suffix append.
    /// This is an observed-prefix identity, never a physical-execution identifier.
    pub fn source_prefix_sha256(&self) -> &str {
        &self.source_prefix_sha256
    }

    pub fn line_number(&self) -> usize {
        self.line_number
    }

    pub fn byte_offset(&self) -> usize {
        self.byte_offset
    }

    /// Includes the original CR/LF terminator, if any, without trimming or rewriting.
    pub fn raw(&self) -> &str {
        self.raw
    }

    pub fn is_line_terminated(&self) -> bool {
        self.raw.ends_with('\n')
    }

    /// A convenience view; raw bytes remain authoritative, including duplicate keys
    /// and numeric lexemes that `serde_json::Value` can normalize or reject.
    pub fn original_record(&self) -> Result<JsonValue, serde_json::Error> {
        serde_json::from_str(self.raw)
    }

    /// Selects only structured source blocks. Text that resembles an imported tool
    /// label remains text. A source claim of a result does not prove physical execution.
    /// Unknown blocks and parse failures remain recoverable through `raw`.
    pub fn tool_blocks(&self) -> io::Result<Vec<ObservedToolBlock>> {
        let mut record = self.original_record().map_err(io::Error::other)?;
        let Some(content) = record
            .get_mut("message")
            .and_then(|message| message.get_mut("content"))
            .and_then(JsonValue::as_array_mut)
        else {
            return Ok(Vec::new());
        };
        let mut tools = Vec::new();
        for (block_index, block) in content.iter_mut().enumerate() {
            let kind = match block.get("type").and_then(JsonValue::as_str) {
                Some("tool_use") => ObservedToolKind::Call,
                Some("tool_result") => ObservedToolKind::Result,
                _ => continue,
            };
            if tools.len() == MAX_TOOL_BLOCKS_PER_RECORD {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "source record contains too many tool blocks",
                ));
            }
            tools.push(ObservedToolBlock {
                source_sha256: self.source_sha256.to_string(),
                source_prefix_sha256: self.source_prefix_sha256.clone(),
                line_number: self.line_number,
                byte_offset: self.byte_offset,
                block_index,
                kind,
                original_block: block.take(),
            });
        }
        Ok(tools)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ObservedToolKind {
    Call,
    Result,
}

/// A source-declared tool block with all its fields retained, without display truncation.
#[derive(Debug, PartialEq)]
pub struct ObservedToolBlock {
    source_sha256: String,
    source_prefix_sha256: String,
    line_number: usize,
    byte_offset: usize,
    block_index: usize,
    kind: ObservedToolKind,
    original_block: JsonValue,
}

impl ObservedToolBlock {
    pub fn source_sha256(&self) -> &str {
        &self.source_sha256
    }

    pub fn source_prefix_sha256(&self) -> &str {
        &self.source_prefix_sha256
    }

    pub fn line_number(&self) -> usize {
        self.line_number
    }

    pub fn byte_offset(&self) -> usize {
        self.byte_offset
    }

    pub fn block_index(&self) -> usize {
        self.block_index
    }

    pub fn kind(&self) -> ObservedToolKind {
        self.kind
    }

    pub fn original_block(&self) -> &JsonValue {
        &self.original_block
    }

    /// Uses the original id/tool_use_id field, including its original JSON type.
    /// This does not establish uniqueness or a matching execution. Missing, duplicated
    /// or conflicting identifiers are never repaired or inferred by adjacency.
    pub fn original_call_id(&self) -> Option<&JsonValue> {
        match self.kind {
            ObservedToolKind::Call => self.original_block.get("id"),
            ObservedToolKind::Result => self.original_block.get("tool_use_id"),
        }
    }
}

/// Opts in to preserving the exact local source of an otherwise ordinary display import.
///
/// Reads at most 8 MiB plus one overflow-detection byte, rejects records above 1 MiB
/// or more than 16,384 records, and never returns truncated observation material.
/// The original Cla/Cur parser and import-target checks consume the same captured bytes.
/// No import is persisted here. A skipped/unsupported display history may still return
/// an observation. EOF and generated TurnComplete events never certify source success.
pub fn prepare_observed_session_import(
    codex_home: &Path,
    session: ExternalAgentSessionMigration,
    metadata_mode: SessionMetadataMode,
) -> io::Result<ObservedSessionImport> {
    let source_path = std::fs::canonicalize(&session.path)?;
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        // Refuse a FIFO through opened-handle metadata without waiting for a writer.
        // This also covers a path changed to a FIFO after canonicalization.
        options.custom_flags(libc::O_NONBLOCK);
    }
    let mut file = options.open(&source_path)?;
    let before = file.metadata()?;
    if !before.is_file() || before.len() > MAX_SOURCE_BYTES as u64 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "observation source is not a bounded regular file",
        ));
    }
    let modified_at = before.modified()?;
    let mut bytes = Vec::new();
    file.by_ref()
        .take((MAX_SOURCE_BYTES + 1) as u64)
        .read_to_end(&mut bytes)?;
    let after = file.metadata()?;
    if bytes.len() > MAX_SOURCE_BYTES
        || bytes.len() as u64 != before.len()
        || after.len() != before.len()
        || after.modified()? != modified_at
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "observation source changed or exceeded its byte limit",
        ));
    }
    let content_sha256 = format!("{:x}", Sha256::digest(&bytes));
    let source_text = String::from_utf8(bytes).map_err(io::Error::other)?;
    for (index, line) in source_text.split_inclusive('\n').enumerate() {
        if index >= MAX_SOURCE_RECORDS || line.len() > MAX_RECORD_BYTES {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "observation exceeds its record count or byte limit",
            ));
        }
    }
    let (display_cwd_fallback, display_timestamp_fallback) = match metadata_mode {
        SessionMetadataMode::Embedded => (None, None),
        SessionMetadataMode::MigrationFallback => (
            Some(session.cwd),
            modified_at
                .duration_since(std::time::UNIX_EPOCH)
                .ok()
                .and_then(|duration| i64::try_from(duration.as_secs()).ok()),
        ),
    };
    let observation = ExternalSessionObservation {
        source_path,
        source_text,
        content_sha256,
        metadata_mode,
        display_cwd_fallback,
        display_timestamp_fallback,
    };
    let reader = BufReader::new(Cursor::new(observation.source_text.as_bytes()));
    let parsed = match metadata_mode {
        SessionMetadataMode::Embedded => records_cla::parse_session_import(reader)?,
        SessionMetadataMode::MigrationFallback => records_cur::parse_session_import(
            reader,
            observation.display_cwd_fallback(),
            observation.display_timestamp_fallback,
        )?,
    };
    if parsed.content_sha256 != observation.content_sha256 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "display parser source digest differs from the observed bytes",
        ));
    }
    let pending = match imported_session_from_parsed(parsed)? {
        Some((imported, source_content_sha256, attributed_mcp_server_ids))
            if imported.cwd.is_dir() =>
        {
            validate_import_target(
                codex_home,
                PendingSessionImport {
                    source_path: observation.source_path.clone(),
                    source_content_sha256,
                    target: SessionImportTarget::New,
                    attributed_mcp_server_ids,
                    session: imported,
                },
            )?
        }
        Some(_) | None => None,
    };
    Ok(ObservedSessionImport {
        pending,
        observation,
    })
}

#[cfg(test)]
#[path = "observed_source_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "observed_source_open_tests.rs"]
mod open_tests;
