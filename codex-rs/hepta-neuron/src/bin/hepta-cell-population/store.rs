//! Single-journal reference owner. File locking serializes complete cohort pins.
//! This is local durability, not an independent anti-rollback witness or authority.

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;

use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;

use super::models::Context;
use super::models::Population;
use super::models::Result;
use super::models::digest;

pub const MAX_COMMAND_BYTES: usize = 262_144;
const MAX_JOURNAL_BYTES: u64 = 8 * 1024 * 1024;
const MAX_INSTALLS: usize = 64;
const MAX_REQUESTS: usize = 128;
const DOMAIN: &str = "hepta.native-population.journal.v1";

#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(tag = "operation", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    Install {
        operation_id: String,
        expected_selection: Option<String>,
        population: Population,
    },
    Open {
        request_id: String,
        context: Context,
        input_q24: Vec<i64>,
    },
    Session {
        request_id: String,
        context: Context,
    },
    Evaluate {
        request_id: String,
        context: Context,
        cell_id: String,
    },
    Current,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Selection {
    population_digest: String,
    epoch: u64,
    selection_digest: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Session {
    request_id: String,
    context: Context,
    input_q24: Vec<i64>,
    selection: Selection,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    previous: String,
    command: Command,
    digest: String,
}

#[derive(Default)]
struct State {
    current: Option<Selection>,
    populations: BTreeMap<String, Population>,
    installs: BTreeMap<String, (Command, Value)>,
    sessions: BTreeMap<String, Session>,
}

impl State {
    fn session(&self, request_id: &str, context: &Context) -> Result<&Session> {
        let session = self
            .sessions
            .get(request_id)
            .ok_or("request not retained")?;
        if &session.context != context {
            return Err("request context differs".into());
        }
        Ok(session)
    }

    fn view(&self, session: &Session) -> Result<Value> {
        let population = self
            .populations
            .get(&session.selection.population_digest)
            .ok_or("population not retained")?;
        Ok(
            json!({"request_id":session.request_id, "session_digest":digest(session)?,
            "context":session.context, "selection":session.selection, "input_q24":session.input_q24,
            "versions":population.versions()?}),
        )
    }

    fn execute(&mut self, command: &Command) -> Result<(Value, bool)> {
        match command {
            Command::Install {
                operation_id,
                expected_selection,
                population,
            } => {
                codex_hepta_types::StableId::new(operation_id.clone())?;
                if let Some((original, receipt)) = self.installs.get(operation_id) {
                    if original != command {
                        return Err("installation operation conflict".into());
                    }
                    return Ok((receipt.clone(), false));
                }
                if self.installs.len() >= MAX_INSTALLS {
                    return Err("installation capacity".into());
                }
                if self.current.as_ref().map(|v| &v.selection_digest) != expected_selection.as_ref()
                {
                    return Err("stale population selection".into());
                }
                population.validate()?;
                if let Some(current) = &self.current
                    && !population.compatible(&self.populations[&current.population_digest])
                {
                    return Err("population roster or input context changed".into());
                }
                let population_digest = digest(population)?;
                let epoch = self
                    .current
                    .as_ref()
                    .map_or(0, |value| value.epoch)
                    .checked_add(1)
                    .ok_or("epoch exhausted")?;
                let selection = Selection {
                    population_digest: population_digest.clone(),
                    epoch,
                    selection_digest: digest(&(
                        DOMAIN,
                        expected_selection,
                        operation_id,
                        &population_digest,
                        epoch,
                    ))?,
                };
                let receipt = json!({"selection":selection, "versions":population.versions()?});
                self.populations
                    .insert(population_digest, population.clone());
                self.current = Some(selection);
                self.installs
                    .insert(operation_id.clone(), (command.clone(), receipt.clone()));
                Ok((receipt, true))
            }
            Command::Open {
                request_id,
                context,
                input_q24,
            } => {
                codex_hepta_types::StableId::new(request_id.clone())?;
                if self.sessions.contains_key(request_id) {
                    let session = self.session(request_id, context)?;
                    if &session.input_q24 != input_q24 {
                        return Err("request input conflict".into());
                    }
                    return Ok((self.view(session)?, false));
                }
                if self.sessions.len() >= MAX_REQUESTS {
                    return Err("request capacity".into());
                }
                let selection = self
                    .current
                    .as_ref()
                    .ok_or("no population installed")?
                    .clone();
                let population = &self.populations[&selection.population_digest];
                if &population.context != context {
                    return Err("population context differs".into());
                }
                population.validate_input(input_q24)?;
                let session = Session {
                    request_id: request_id.clone(),
                    context: context.clone(),
                    input_q24: input_q24.clone(),
                    selection,
                };
                let view = self.view(&session)?;
                self.sessions.insert(request_id.clone(), session);
                Ok((view, true))
            }
            Command::Session {
                request_id,
                context,
            } => Ok((self.view(self.session(request_id, context)?)?, false)),
            Command::Evaluate {
                request_id,
                context,
                cell_id,
            } => {
                let session = self.session(request_id, context)?;
                let population = &self.populations[&session.selection.population_digest];
                Ok((
                    json!({"session":self.view(session)?, "output":population.evaluate(request_id, cell_id, &session.input_q24)?}),
                    false,
                ))
            }
            Command::Current => match &self.current {
                Some(selection) => Ok((
                    json!({"selection":selection,
                    "versions":self.populations[&selection.population_digest].versions()?}),
                    false,
                )),
                None => Err("no population installed".into()),
            },
        }
    }
}

pub struct Store {
    file: File,
    state: State,
    head: String,
    healthy: bool,
}

impl Store {
    pub fn open(path: &Path) -> Result<Self> {
        let mut file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)?;
        file.lock()?;
        if !file.metadata()?.is_file() {
            return Err("journal must be a regular file".into());
        }
        let mut bytes = Vec::new();
        Read::by_ref(&mut file)
            .take(MAX_JOURNAL_BYTES + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX_JOURNAL_BYTES {
            return Err("journal capacity".into());
        }
        let complete = bytes
            .iter()
            .rposition(|byte| *byte == b'\n')
            .map_or(0, |position| position + 1);
        if bytes.len() - complete > MAX_COMMAND_BYTES + 1024 {
            return Err("journal tail capacity".into());
        }
        let mut state = State::default();
        let mut head = digest(&DOMAIN)?;
        for line in bytes[..complete].split_inclusive(|byte| *byte == b'\n') {
            if line.len() > MAX_COMMAND_BYTES + 1024 {
                return Err("journal frame capacity".into());
            }
            let frame: Frame = serde_json::from_slice(line)?;
            if frame.previous != head
                || frame.digest != digest(&(DOMAIN, &frame.previous, &frame.command))?
            {
                return Err("journal chain mismatch".into());
            }
            if !state.execute(&frame.command)?.1 {
                return Err("journal contains a non-mutation".into());
            }
            head = frame.digest;
        }
        // A complete invalid frame fails above. Only an uncommitted tail lacking
        // its newline delimiter is discarded; complete lost replies are retained.
        if complete != bytes.len() {
            file.set_len(complete as u64)?;
        }
        // A previous failed synchronization can leave a complete frame or a new
        // name visible. Re-establish both before returning any retained receipt.
        file.sync_all()?;
        sync_parent_directory(path)?;
        file.seek(SeekFrom::End(0))?;
        Ok(Self {
            file,
            state,
            head,
            healthy: true,
        })
    }

    pub fn execute(&mut self, mut command: Command) -> Result<Value> {
        if !self.healthy {
            return Err("journal requires recovery".into());
        }
        if let Command::Install { population, .. } = &mut command {
            population
                .heads
                .sort_by(|left, right| left.cell_id.cmp(&right.cell_id));
        }
        let (reply, changed) = self.state.execute(&command)?;
        if changed {
            self.healthy = false;
            let digest = digest(&(DOMAIN, &self.head, &command))?;
            let frame = Frame {
                previous: self.head.clone(),
                command,
                digest: digest.clone(),
            };
            let mut bytes = serde_json::to_vec(&frame)?;
            bytes.push(b'\n');
            if bytes.len() > MAX_COMMAND_BYTES + 1024
                || self.file.metadata()?.len() + bytes.len() as u64 > MAX_JOURNAL_BYTES
            {
                return Err("journal capacity".into());
            }
            self.file.write_all(&bytes)?;
            self.file.sync_all()?;
            self.head = digest;
            self.healthy = true;
        }
        Ok(reply)
    }
}

// Resolve after opening/creating the journal: the existing file-symlink
// behavior includes a dangling link whose target is created by OpenOptions.
// A bare relative name resolves from '.', so its real parent is synchronized.
// As with the journal's cooperating File-lock protocol, callers retain the
// namespace while using it; this is not protection against external renames.
#[cfg(any(unix, windows))]
fn sync_parent_directory(path: &Path) -> Result<()> {
    let resolved = path.canonicalize()?;
    let parent = resolved.parent().ok_or("journal has no parent directory")?;
    #[cfg(unix)]
    let directory = File::open(parent)?;
    #[cfg(windows)]
    let directory = {
        use std::os::windows::fs::OpenOptionsExt;

        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        // This is the resolved ordinary directory, not a private-state owner.
        // Do not add an ACL/NTFS policy or a success fallback on flush failure.
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
            .open(parent)?
    };
    if !directory.metadata()?.is_dir() {
        return Err("journal parent must be a directory".into());
    }
    directory.sync_all()?;
    Ok(())
}

#[cfg(not(any(unix, windows)))]
fn sync_parent_directory(_path: &Path) -> Result<()> {
    Err("journal directory synchronization is unsupported on this platform".into())
}
