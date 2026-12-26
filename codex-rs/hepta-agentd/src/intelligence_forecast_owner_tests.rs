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
    let key = 104_u64;
    assert_eq!(
        owner.partition_read_intent(key, ready),
        Err(Fault::Rejected(Error::Stale))
    );
    let pending = owner.record(a, ready).expect("first");
    assert_eq!(pending.sequence, 2);
    assert_eq!(owner.record(a, ready), Ok(pending));
    let plan = owner.partition_read_intent(key, ready).expect("issued");
    assert_eq!(plan.first_partition(), Outcome::Positive);
    assert_eq!(plan.as_bytes().len(), 189);
    drop(owner);
    let mut restored = open(path, objective);
    assert_eq!(restored.partition_read_intent(key, ready), Ok(plan.clone()));
    check_partition_returns(&restored, &plan, a);
    let copy = tempfile::tempdir().expect("detached witness");
    let dir = copy.path();
    let pins = || rw(dir, "pins");
    let file = dir.join("pins");
    File::create_new(&file).expect("reserve");
    let resume = || restored.resume_partition_read(pins(), plan.as_bytes());
    assert_eq!(resume(), Err(Fault::InvalidCheckpoint));
    assert!(read(&file).expect("still empty").is_empty());
    assert_eq!(restored.pin_partition_read(pins(), &plan), Ok(()));
    let before = read(&file).expect("pinned");
    assert_eq!(resume(), Ok(plan.clone()));
    assert_eq!(restored.pin_partition_read(pins(), &plan), Ok(()));
    let changed = restored
        .partition_read_intent(key + 1, ready)
        .expect("same prediction");
    assert_eq!(
        restored.pin_partition_read(pins(), &changed),
        Err(Fault::Rejected(Error::Binding))
    );
    assert_eq!(
        restored.resume_partition_read(pins(), changed.as_bytes()),
        Err(Fault::Rejected(Error::Binding))
    );
    assert_eq!(read(&file).expect("unchanged"), before);
    write(&file, &before[..before.len() - 1]).expect("truncated");
    assert_eq!(resume(), Err(Fault::InvalidCheckpoint));
    write(
        &file,
        restored
            .qualification_witness_bytes()
            .expect("data witness"),
    )
    .expect("wrong stream");
    let resume = || restored.resume_partition_read(pins(), plan.as_bytes());
    assert_eq!(resume(), Err(Fault::InvalidCheckpoint));
    assert_eq!(restored.anchor(), Ok(pending));
    assert_eq!(restored.history().expect("live").pending(), Some(a));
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
    let plan = owner
        .partition_read_intent(/*key*/ 105, ready)
        .expect("second");
    let no_first = File::create_new(scratch.join("gap.pins")).expect("absent first");
    assert_eq!(
        owner.pin_partition_read(no_first, &plan),
        Err(Fault::InvalidCheckpoint)
    );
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

fn check_partition_returns(
    owner: &Owner,
    intent: &crate::AgentdForecastReadIntentV1,
    forecast: Forecast,
) {
    let positive = [1_u8; 16];
    let negative = [2_u8; 16];
    let empty_high = [3_u8; 16];
    let empty_low = [4_u8; 16];
    let verify = |key: u64, side: Outcome, reply: &[u8; 16]| {
        assert_eq!(key, 104);
        match (side, *reply) {
            (Outcome::Positive, r) if r == positive => Ok(Some(Outcome::Positive)),
            (Outcome::Negative, r) if r == negative => Ok(Some(Outcome::Negative)),
            (Outcome::Positive, r) if r == empty_high => Ok(None),
            (Outcome::Negative, r) if r == empty_low => Ok(None),
            _ => Err(Error::Binding),
        }
    };
    let raw = intent.as_bytes();
    let review = |r: &[[u8; 16]]| owner.verify_partition_read(intent.digest(), raw, r, verify);
    let binding = Err(Fault::Rejected(Error::Binding));
    let pending = Err(Fault::Rejected(Error::Pending));
    assert_eq!(review(&[]), pending);
    assert_eq!(review(&[empty_high]), pending);
    assert_eq!(review(&[empty_high, empty_low]), Ok(None));
    assert_eq!(review(&[negative]), binding);
    assert_eq!(review(&[empty_high, positive]), binding);
    assert_eq!(review(&[positive, empty_low]), binding);
    assert_eq!(review(&[positive, negative, empty_low]), binding);
    assert_eq!(
        owner.verify_partition_read(intent.digest(), raw, &[positive], |_, _, _| {
            Ok(Some(Outcome::Negative))
        }),
        binding
    );
    for end in 0..raw.len() {
        assert_eq!(
            owner.verify_partition_read(intent.digest(), &raw[..end], &[positive], verify),
            binding
        );
    }
    for index in [0, 4, 12, 13, 45, 77, 85, 93, 125, 157] {
        let mut altered = raw.to_vec();
        altered[index] ^= 1;
        assert_eq!(
            owner.verify_partition_read(intent.digest(), &altered, &[positive], verify),
            binding
        );
        if index != 4 && index != 12 {
            let mismatched = Digest32::of_bytes(&altered);
            assert_eq!(
                owner.verify_partition_read(mismatched, &altered, &[positive], verify),
                binding
            );
        }
    }
    let initial = review(&[positive]).expect("verified").expect("first");
    assert_eq!(initial.outcome, Outcome::Positive);
    let fallback = review(&[empty_high, negative])
        .expect("verified")
        .expect("second");
    assert_eq!(fallback.outcome, Outcome::Negative);
    assert_eq!(fallback.prediction_digest, forecast.identity_digest());
    let bytes = [raw, &empty_high, &negative].concat();
    assert_eq!(fallback.evidence_digest, Digest32::of_bytes(&bytes));
}
