//! Process-local failure cases use private copies of the qualification files.
use super::*;
use crate::AgentdForecastBindingV1 as Binding;
use crate::AgentdForecastOwnerV1 as Owner;
use crate::AgentdForecastStorageErrorV1 as Fault;
use codex_hepta_types::Generation;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::read;
use std::fs::write;

const DATA: &str = "forecast.slots";
const LOG: &str = "forecast.witness";

fn binding(objective: Digest32) -> Binding {
    Binding {
        scope: JournalScope {
            scope_digest: digest("forecast-owner-fixture"),
            objective_digest: objective,
        },
        generation: Generation::new(1).expect("generation"),
        max_records: 5,
        positive: id("action.read"),
        negative: id("action.read.alternate"),
    }
}

fn rw(path: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path.join(name))
        .expect("file")
}

fn recover_pair(path: &Path, b: Binding) -> Result<Owner, Fault> {
    Owner::recover(rw(path, DATA), rw(path, LOG), b)
}

pub(super) fn open(path: &Path, objective: Digest32) -> Owner {
    recover_pair(path, binding(objective)).expect("witnessed history")
}

fn start(path: &Path, objective: Digest32) -> Owner {
    let data = File::create_new(path.join(DATA)).expect("slots");
    let log = File::create_new(path.join(LOG)).expect("witness");
    Owner::initialize(data, log, binding(objective)).expect("provision")
}

pub(super) fn history(path: &Path, objective: Digest32, sequence: u64) -> History {
    let owner = open(path, objective);
    assert_eq!(owner.anchor().expect("current").sequence, sequence);
    let b = owner.history().expect("available").checkpoint_bytes();
    recover(&b, Digest32::of_bytes(&b)).expect("copy")
}

#[test]
fn forecast_owner_never_reinitializes_an_existing_pair() {
    let dir = tempfile::tempdir().expect("dir");
    let path = dir.path();
    let objective = digest("test-objective");
    let owner = start(path, objective);
    assert!(matches!(
        recover_pair(path, binding(objective)),
        Err(Fault::Unavailable)
    ));
    drop(owner);
    let before = read(path.join(LOG)).expect("witness");
    assert!(matches!(
        Owner::initialize(rw(path, DATA), rw(path, LOG), binding(objective)),
        Err(Fault::InvalidCheckpoint)
    ));
    let mut other = binding(objective);
    other.generation = Generation::new(2).expect("different generation");
    assert!(matches!(recover_pair(path, other), Err(Fault::Unavailable)));
    assert!(matches!(
        recover_pair(path, binding(digest("other-objective"))),
        Err(Fault::Unavailable)
    ));
    let mut other = binding(objective);
    other.positive = id("action.different");
    assert!(matches!(
        recover_pair(path, other),
        Err(Fault::Rejected(Error::Binding))
    ));
    assert_eq!(read(path.join(LOG)).expect("unchanged"), before);
    write(path.join(LOG), []).expect("blank witness");
    assert!(matches!(
        recover_pair(path, binding(objective)),
        Err(Fault::InvalidCheckpoint)
    ));
    assert!(read(path.join(LOG)).expect("still blank").is_empty());
}

pub(super) fn first(
    path: &Path,
    objective: Digest32,
    a: Forecast,
    ready: &AgentdPreparedCellRunV1,
) {
    let mut owner = start(path, objective);
    assert_eq!(owner.anchor().expect("initial").sequence, 1);
    let pending = owner.record(a, ready).expect("first");
    assert_eq!(pending.sequence, 2);
    assert_eq!(owner.record(a, ready), Ok(pending));
    let scratch = tempfile::tempdir().expect("dir");
    let mut other = start(scratch.path(), digest("unrelated-objective"));
    assert_eq!(other.record(a, ready), Err(Fault::Rejected(Error::Binding)));
    assert_eq!(other.anchor().expect("no record").sequence, 1);
}

pub(super) fn second(
    path: &Path,
    objective: Digest32,
    c: Forecast,
    ready: &AgentdPreparedCellRunV1,
    prior: Feedback,
) {
    let dir = tempfile::tempdir().expect("scratch");
    let scratch = dir.path();
    let data = scratch.join(DATA);
    let log = scratch.join(LOG);
    let before = read(path.join(DATA)).expect("after A");
    let ack = read(path.join(LOG)).expect("third");
    write(&data, &before).expect("copy");
    write(&log, &ack).expect("copy");
    let mut tiny = binding(objective);
    tiny.max_records = 4;
    let mut full = recover_pair(scratch, tiny).expect("reduced limit");
    assert_eq!(full.record(c, ready), Err(Fault::Full));
    assert_eq!(full.anchor().expect("unmodified").sequence, 3);
    drop(full);
    assert_eq!(read(&data).expect("unchanged"), before);
    assert_eq!(read(&log).expect("unchanged"), ack);
    #[cfg(unix)]
    {
        let mut broken = Owner::recover(
            File::open(&data).expect("read only"),
            rw(scratch, LOG),
            binding(objective),
        )
        .expect("recovery");
        assert_eq!(broken.record(c, ready), Err(Fault::Indeterminate));
        assert_eq!(broken.history(), Err(Fault::Indeterminate));
        assert_eq!(
            broken.settle(prior, &mut Invalid),
            Err(Fault::Indeterminate)
        );
        drop(broken);
        assert_eq!(read(&log).expect("old anchor"), ack);
    }
    let mut owner = open(path, objective);
    let pending = owner.record(c, ready).expect("second");
    assert_eq!(pending.sequence, 4);
    assert_eq!(owner.settle(prior, &mut Invalid), Ok(pending));
    drop(owner);
    let future = read(path.join(DATA)).expect("pending C");
    let latest = read(path.join(LOG)).expect("fourth");
    // Ignore both a torn write and a complete write before the next CAS.
    for length in [544, 545, 700, 1087, 1088] {
        write(&data, &future[..length]).expect("interrupted");
        let restored = history(scratch, objective, /*sequence*/ 3);
        assert_eq!(restored.pending(), None);
        assert_eq!(restored.head(), history_from_pending(path, objective));
    }
    write(&log, &latest).expect("new anchor");
    write(&data, &before).expect("old bytes");
    assert!(matches!(
        recover_pair(scratch, binding(objective)),
        Err(Fault::InvalidCheckpoint)
    ));
    write(&data, &future[..1087]).expect("short");
    assert!(matches!(
        recover_pair(scratch, binding(objective)),
        Err(Fault::InvalidCheckpoint)
    ));
    let mut corrupted = future.clone();
    corrupted[722] ^= 1;
    write(&data, &corrupted).expect("damaged");
    assert!(matches!(
        recover_pair(scratch, binding(objective)),
        Err(Fault::InvalidCheckpoint)
    ));
    write(&data, &future).expect("restore");
    write(&log, &latest[..latest.len() - 1]).expect("torn witness");
    assert!(matches!(
        recover_pair(scratch, binding(objective)),
        Err(Fault::Unavailable)
    ));
}

fn history_from_pending(path: &Path, objective: Digest32) -> Digest32 {
    history(path, objective, /*sequence*/ 4).head()
}
