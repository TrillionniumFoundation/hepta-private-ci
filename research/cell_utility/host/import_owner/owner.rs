//! Explicit, short-lived local authorization for one completed import.
//! The embedding supplies current consent and confirms successful use separately.
use super::api::{
    ExternalSessionObservationBinding, ExternalSessionObservationDisposition as Outcome,
    ExternalSessionObservationOwner, ExternalSessionObservationRequest,
    ExternalSessionObservationRevision,
};
use codex_external_agent_migration::sessions::{
    ExternalAgentSessionMigration, ExternalSessionObservation, SessionMetadataMode,
};
use codex_hepta_neuron::{HeadLearningContractV1, HeadStatisticsV1, HeadTrainingRowV1};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use std::io;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{Duration, Instant};

const Q: i64 = 1 << 24;
const MAX_BYTES: u64 = 1_048_576;
const MAX_LINES: usize = 2048;

fn denied() -> io::Error {
    io::Error::new(
        io::ErrorKind::PermissionDenied,
        "local import was not accepted",
    )
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum View {
    DisplayOnly,
    ObserveAndHoldKinds,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Completion {
    Rejected,
    AcceptedWithoutLearning,
    AcceptedAndApprovedForLearning,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Last {
    Start,
    Text,
    Tool,
}

impl Last {
    fn index(self) -> usize {
        match self {
            Self::Start => 0,
            Self::Text => 1,
            Self::Tool => 2,
        }
    }
}

#[derive(Deserialize)]
struct Record {
    #[serde(rename = "type")]
    kind: String,
    message: Message,
    cwd: Option<PathBuf>,
    #[serde(rename = "isMeta", default)]
    meta: bool,
    #[serde(rename = "isSidechain", default)]
    sidechain: bool,
}

#[derive(Deserialize)]
struct Message {
    content: Content,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum Content {
    Text(String),
    Blocks(Vec<Block>),
}

#[derive(Deserialize)]
struct Block {
    #[serde(rename = "type")]
    kind: String,
    id: String,
    name: String,
    // Check the structural shape only. Do not retain, infer or execute arguments.
    #[serde(rename = "input")]
    _input: BTreeMap<String, serde::de::IgnoredAny>,
}

fn project(text: &str, cwd: &Path) -> io::Result<Vec<Last>> {
    let mut kinds = Vec::new();
    let mut started = false;
    let mut calls = BTreeSet::new();
    for (i, line) in text.lines().enumerate() {
        if i >= MAX_LINES {
            return Err(denied());
        }
        let event: Record = serde_json::from_str(line).map_err(|_| denied())?;
        if event.meta
            || event.sidechain
            || (i == 0 && event.cwd.is_none())
            || event.cwd.as_deref().is_some_and(|p| p != cwd)
        {
            return Err(denied());
        }
        match (event.kind.as_str(), event.message.content) {
            ("user", Content::Text(s)) if !s.trim().is_empty() => started = true,
            ("assistant", Content::Text(s)) if started && !s.trim().is_empty() => {
                kinds.push(Last::Text);
            }
            ("assistant", Content::Blocks(blocks)) if started && !blocks.is_empty() => {
                for block in blocks {
                    if block.kind != "tool_use"
                        || block.id.trim().is_empty()
                        || block.name.trim().is_empty()
                        || !calls.insert(block.id)
                    {
                        return Err(denied());
                    }
                }
                kinds.push(Last::Tool);
            }
            _ => return Err(denied()),
        }
    }
    if kinds.is_empty() {
        return Err(denied());
    }
    Ok(kinds)
}

fn moments(kinds: &[Last]) -> io::Result<HeadStatisticsV1> {
    let id = |s: &str| Digest32::of_bytes(s.as_bytes());
    let contract = HeadLearningContractV1 {
        encoder_digest: id("study.external.observed.previous-assistant.v1"),
        feature_schema_digest: id("start,text,tool"),
        normalization_digest: id("unit-indicator-q24"),
        target_units_digest: id("text,tool-one-hot-q24"),
        objective_digest: id("conditional-frequency-v1"),
        prior_digest: id("one-count-per-output"),
        generation: Generation::new(1).map_err(|_| denied())?,
        feature_width: 3,
        action_ids: ["text", "tool"]
            .into_iter()
            .map(|s| StableId::new(s.to_owned()).map_err(|_| denied()))
            .collect::<io::Result<_>>()?,
    };
    let mut prior = Last::Start;
    let mut rows = Vec::with_capacity(kinds.len());
    for (i, &next) in kinds.iter().enumerate() {
        let mut features_q24 = vec![0; 3];
        features_q24[prior.index()] = Q;
        let targets_q24 = match next {
            Last::Start => return Err(denied()),
            Last::Text => vec![Q, 0],
            Last::Tool => vec![0, Q],
        };
        // Local to this one grant. These statistics must never be merged or exported.
        rows.push(HeadTrainingRowV1 {
            sample_id: id(&format!("single-import-local-row-{i}")),
            features_q24,
            targets_q24,
        });
        prior = next;
    }
    HeadStatisticsV1::from_rows(contract, &rows).map_err(|_| denied())
}

struct Scope {
    home: PathBuf,
    selected: ExternalAgentSessionMigration,
    canonical: PathBuf,
    revision: ExternalSessionObservationRevision,
}

enum Phase {
    Display,
    Ready(Scope),
    Pending { import: String, kinds: Vec<Last> },
    Learned(HeadStatisticsV1),
    Closed,
}

pub struct SessionCell {
    until: Instant,
    phase: Mutex<Phase>,
}

impl SessionCell {
    /// Called only by the trusted local embedding. No path reads occur here.
    pub fn new(
        home: PathBuf,
        selected: ExternalAgentSessionMigration,
        canonical: PathBuf,
        revision: ExternalSessionObservationRevision,
        ttl: Duration,
        permission: View,
    ) -> io::Result<Self> {
        if ttl.is_zero() || ttl > Duration::from_secs(900) {
            return Err(denied());
        }
        let phase = match permission {
            View::DisplayOnly => Phase::Display,
            View::ObserveAndHoldKinds => {
                if !home.is_absolute()
                    || !canonical.is_absolute()
                    || !selected.cwd.is_absolute()
                    || !selected.path.is_absolute()
                    || revision.display_timestamp_fallback.is_some()
                    || !(1..=MAX_BYTES).contains(&revision.source_bytes)
                {
                    return Err(denied());
                }
                Phase::Ready(Scope {
                    home,
                    selected,
                    canonical,
                    revision,
                })
            }
        };
        Ok(Self {
            until: Instant::now() + ttl,
            phase: Mutex::new(phase),
        })
    }

    fn current(&self) -> io::Result<std::sync::MutexGuard<'_, Phase>> {
        let mut guard = self.phase.lock().map_err(|_| denied())?;
        if Instant::now() >= self.until {
            *guard = Phase::Closed;
            return Err(denied());
        }
        Ok(guard)
    }

    /// Consume the sole pending batch. Wrong IDs and refusals discard it.
    pub fn complete(&self, import_id: &str, decision: Completion) -> io::Result<usize> {
        let mut guard = self.current()?;
        if !matches!(*guard, Phase::Pending { .. }) {
            return Err(denied());
        }
        let Phase::Pending { import, kinds } = std::mem::replace(&mut *guard, Phase::Closed) else {
            return Err(denied());
        };
        if import != import_id {
            return Err(denied());
        }
        if decision != Completion::AcceptedAndApprovedForLearning {
            return Ok(0);
        }
        let stats = moments(&kinds)?;
        if Instant::now() >= self.until {
            return Err(denied());
        }
        let count = stats.sample_count();
        *guard = Phase::Learned(stats);
        Ok(count)
    }

    /// Return the local posterior predictive share only to the owning embedding.
    pub fn tool_share(&self, previous: Last) -> io::Result<(u64, u64)> {
        let guard = self.current()?;
        let Phase::Learned(stats) = &*guard else {
            return Err(denied());
        };
        let i = previous.index();
        let total = stats.gram_q48()[i * 4 + i] >> 48;
        let tools = stats.rhs_q48()[4 + i] >> 48;
        if !(0..=total).contains(&tools) || total > MAX_LINES as i128 {
            return Err(denied());
        }
        Ok((tools as u64 + 1, total as u64 + 2))
    }

    /// Wait for an in-flight capture, then discard all pending or learned state.
    pub fn withdraw(&self) {
        let mut guard = self.phase.lock().unwrap_or_else(|e| e.into_inner());
        *guard = Phase::Closed;
    }
}

impl ExternalSessionObservationOwner for SessionCell {
    fn with_authorized_observation(
        &self,
        request: &ExternalSessionObservationRequest,
        capture: &mut dyn FnMut(
            &ExternalSessionObservationBinding,
        ) -> io::Result<ExternalSessionObservation>,
    ) -> io::Result<Outcome> {
        let mut guard = self.current()?;
        if matches!(*guard, Phase::Display) {
            return Ok(Outcome::DisplayOnly);
        }
        if !matches!(*guard, Phase::Ready(_)) {
            return Err(denied());
        }
        let Phase::Ready(scope) = std::mem::replace(&mut *guard, Phase::Closed) else {
            return Err(denied());
        };
        if request.codex_home() != scope.home
            || request.selected_session() != &scope.selected
            || request.canonical_source_path() != scope.canonical
            || request.metadata_mode() != SessionMetadataMode::Embedded
            || request.import_id().is_empty()
        {
            return Err(denied());
        }
        let observed =
            capture(&request.bind_revision(scope.revision.clone())).map_err(|_| denied())?;
        if observed.source_path() != scope.canonical
            || observed.display_cwd_fallback().is_some()
            || observed.source_text().len() as u64 != scope.revision.source_bytes
            || Digest32::of_bytes(observed.source_text().as_bytes())
                != Digest32::from_array(scope.revision.content_sha256)
            || observed.metadata_mode() != SessionMetadataMode::Embedded
            || observed.display_timestamp_fallback().is_some()
        {
            return Err(denied());
        }
        let kinds = project(observed.source_text(), &scope.selected.cwd)?;
        if Instant::now() >= self.until {
            return Err(denied());
        }
        *guard = Phase::Pending {
            import: request.import_id().to_owned(),
            kinds,
        };
        Ok(Outcome::Captured)
    }
}
