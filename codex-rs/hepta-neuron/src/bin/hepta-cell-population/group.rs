//! Explicit v2 transaction profile. A v1 prefix remains readable in this mode.
//! All changes are first applied to a private owner held under one file lock.
//! A failed call drops that owner. No state escapes until the frame is synced.

use super::Command;
use super::MAX_COMMAND_BYTES;
use super::MAX_JOURNAL_BYTES;
use super::Result;
use super::State;
use super::Store;
use super::digest;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use std::io::Write;
use std::path::Path;

const DOMAIN: &str = "hepta.native-population.module-group.v2";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct GroupFrame {
    schema: String,
    previous: String,
    mutations: Vec<Command>,
    digest: String,
}

// New requests must be admitted together. Never complete a partially
// pre-existing set of v1 child IDs by adding just the missing subset.
fn validate(mutations: &[Command]) -> Result<()> {
    let requests = match mutations {
        [Command::Install { .. }, rest @ ..] => rest,
        rest => rest,
    };
    let [
        Command::Open {
            request_id,
            context,
            ..
        },
        _,
        _,
        _,
    ] = requests
    else {
        return Err("expected a complete four-part route".into());
    };
    let group = request_id
        .strip_suffix("-0")
        .ok_or("missing first module part")?;
    codex_hepta_types::StableId::new(group)?;
    for (index, command) in requests.iter().enumerate() {
        let Command::Open {
            request_id,
            context: owner,
            input_q24,
        } = command
        else {
            return Err("expected a route session".into());
        };
        if request_id != &format!("{group}-{index}")
            || owner != context
            || input_q24.len() != 64
            || input_q24
                .iter()
                .any(|x| x % (1 << 21) != 0 || !(-(1 << 24)..=(1 << 24)).contains(x))
        {
            return Err("unexpected module session group".into());
        }
    }
    Ok(())
}

impl GroupFrame {
    pub(super) fn replay(self, state: &mut State, head: &str) -> Result<String> {
        if self.schema != DOMAIN
            || self.previous != head
            || self.digest != digest(&(DOMAIN, head, &self.mutations))?
        {
            return Err("module group journal mismatch".into());
        }
        validate(&self.mutations)?;
        for command in &self.mutations {
            if !state.execute(command)?.1 {
                return Err("module group contains a non-mutation".into());
            }
        }
        Ok(self.digest)
    }
}

impl Store {
    pub(crate) fn module_call(
        path: &Path,
        grouped: bool,
        body: impl FnOnce(&mut Self) -> Result<Value>,
    ) -> Result<Value> {
        let mut owner = Self::open_profile(path, grouped)?;
        let result = body(&mut owner)?;
        if let Some(changes) = owner.pending.take()
            && !changes.is_empty()
        {
            owner.append_group(changes)?;
        }
        Ok(result)
    }

    fn append_group(&mut self, mutations: Vec<Command>) -> Result<()> {
        validate(&mutations)?;
        let frame = GroupFrame {
            schema: DOMAIN.to_string(),
            previous: self.head.clone(),
            digest: digest(&(DOMAIN, &self.head, &mutations))?,
            mutations,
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
        Ok(())
    }
}
