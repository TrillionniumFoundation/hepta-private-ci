//! Run one already specified Fashion stage per process. After Start the
//! producer exits with its retained observation, without committing it.
//! ReadBack derives the same receipt without re-entering any Python stage.
use super::*;
use codex_hepta_agentd::AgentdLearningActionV1 as Action;
use codex_hepta_agentd::AgentdLearningBindingV1 as Binding;
use codex_hepta_agentd::AgentdLearningOwnerV1 as Owner;
use std::cell::Cell;
use std::cell::RefCell;
use std::ffi::OsString;
use std::fs::File;
use std::fs::OpenOptions;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Phase {
    Start,
    ReadBack,
    Seal,
    Review,
}

pub(super) struct Split {
    generation: i64,
    phase: Phase,
    index: usize,
    cursor: Cell<usize>,
    witness: PathBuf,
    payload: PathBuf,
    owner: RefCell<Option<Owner>>,
    ports: RefCell<Vec<String>>,
}

fn rw(p: &Path, create: bool) -> File {
    OpenOptions::new()
        .create_new(create)
        .read(true)
        .write(true)
        .open(p)
        .expect("stage file")
}

impl Split {
    pub(super) fn replay(&self) -> bool {
        self.phase != Phase::Start || self.cursor.get() != self.index
    }

    pub(super) fn port(&self, name: &str) {
        assert!(!self.replay());
        self.ports.borrow_mut().push(name.to_owned());
    }

    fn create(&self) -> bool {
        self.phase == Phase::Start && self.index == 0
    }

    pub(super) fn enter(&self, c: &Coordinator, scope: &FrozenLearningScopeV2) {
        let snapshot = c.snapshot();
        let binding = Binding {
            request: snapshot.request.clone(),
            owners: snapshot.owners.clone(),
            scope: scope.clone(),
        };
        let fresh = self.create();
        let data = rw(&self.payload, fresh);
        let external = rw(&self.witness, fresh);
        let owner = if fresh {
            Owner::initialize(data, external, binding)
        } else {
            Owner::recover(data, external, binding)
        }
        .expect("learning owner");
        let prior = owner.snapshot().expect("durable history");
        assert_eq!(prior.receipts.len(), self.index);
        assert_eq!(
            owner.selected().expect("selection gate").is_some(),
            prior
                .receipts
                .iter()
                .any(|r| matches!(&r.observation, Obs::Selection { .. }))
        );
        *self.owner.borrow_mut() = Some(owner);
        if self.index == 0 {
            self.prepare(c);
        }
    }

    fn prepare(&self, c: &Coordinator) {
        let mut holder = self.owner.borrow_mut();
        let owner = holder.as_mut().expect("opened");
        assert_eq!(owner.snapshot().expect("prefix"), c.snapshot());
        let desired = match self.phase {
            Phase::Start => Action::Start(c.next_stage().expect("dispatchable")),
            Phase::ReadBack => Action::ReadBack(c.next_stage().expect("pending receipt")),
            Phase::Seal | Phase::Review => {
                assert_eq!(c.next_stage(), None);
                assert_eq!(owner.selected().expect("selected"), c.next_task_bundle());
                Action::Complete
            }
        };
        assert_eq!(owner.reserve(now()).expect("intent"), desired);
    }

    pub(super) fn observe(&self, c: &Coordinator) {
        let snapshot = c.snapshot();
        let i = self.cursor.get();
        let r = &snapshot.receipts[i];
        assert_eq!(i + 1, snapshot.receipts.len());
        if i < self.index {
            let saved = self.owner.borrow();
            let history = saved.as_ref().expect("owner").snapshot().expect("prefix");
            assert_eq!(&history.receipts[i], r);
            drop(saved);
            self.cursor.set(i + 1);
            if i + 1 == self.index {
                self.prepare(c);
            }
            return;
        }
        assert_eq!(i, self.index);
        let mut holder = self.owner.borrow_mut();
        let owner = holder.as_mut().expect("owner");
        match self.phase {
            Phase::ReadBack => {
                assert!(self.ports.borrow().is_empty());
                assert!(
                    owner
                        .acknowledge(r.clone(), now())
                        .expect("first confirmation")
                );
                assert!(
                    !owner
                        .acknowledge(r.clone(), now())
                        .expect("duplicate confirmation")
                );
                assert_eq!(owner.snapshot().expect("committed"), snapshot);
            }
            Phase::Start => {
                assert_eq!(owner.snapshot().expect("pending").receipts.len(), i);
                assert_eq!(
                    owner.reserve(now()).expect("read only"),
                    Action::ReadBack(r.observation.stage())
                );
            }
            Phase::Seal | Phase::Review => panic!("unfinished prefix"),
        }
        let output = json!({"generation":self.generation,"stage":format!("{:?}",r.observation.stage()),
            "index":i,"phase":format!("{:?}",self.phase),"ports":*self.ports.borrow(),
            "receipt":snapshot.head_digest.to_string(),"committed":owner.snapshot().expect("ok").receipts.len(),
            "selected":owner.selected().expect("selected").map(|b|b.digest().expect("bundle").to_string())});
        drop(holder);
        drop(self.owner.replace(None));
        println!("{output}");
        std::process::exit(0);
    }

    pub(super) fn write_summary(&self) -> bool {
        self.phase == Phase::Seal && self.cursor.get() == self.index
    }
}

/// handoff python code libs data home witness_root generation index start|read|seal|review
pub(super) fn run(args: &[OsString]) {
    assert_eq!(args.len(), 10);
    let home = PathBuf::from(&args[5]);
    let witnesses = PathBuf::from(&args[6]);
    let generation = args[7]
        .to_str()
        .expect("generation")
        .parse::<i64>()
        .expect("integer");
    let index = args[8]
        .to_str()
        .expect("index")
        .parse::<usize>()
        .expect("integer");
    let phase = match args[9].to_str() {
        Some("start") => Phase::Start,
        Some("read") => Phase::ReadBack,
        Some("seal") => Phase::Seal,
        Some("review") => Phase::Review,
        _ => panic!("phase"),
    };
    assert!((1..=2).contains(&generation) && index <= 7);
    let mut prior = None;
    let mut cycles = Vec::new();
    for g in 1..=generation {
        let name = if g == 1 { "first" } else { "second" };
        let root = home.join(name);
        let active = g == generation;
        let step = Split {
            generation: g,
            index: if active { index } else { 7 },
            phase: if active { phase } else { Phase::Review },
            cursor: Cell::new(0),
            witness: witnesses.join(name),
            payload: root.join("receipts.bin"),
            owner: RefCell::new(None),
            ports: RefCell::new(Vec::new()),
        };
        if step.create() {
            std::fs::create_dir(&root).expect("unique generation");
        }
        let run = Run {
            python: args[1].clone().into(),
            code: args[2].clone().into(),
            libs: args[3].clone().into(),
            data: args[4].clone().into(),
            root,
            generation: g,
            replay: true,
            split: Some(step),
        };
        let code = run.code_pin();
        let (parent, bytes) = prior
            .take()
            .unwrap_or_else(|| (initial(&run, code), run.read("init.bin")));
        run.snapshot("parent.bin", &bytes);
        let (selected, report) = cycle(&run, &parent, code);
        let check = run.split.as_ref().expect("split");
        assert!(matches!(check.phase, Phase::Seal | Phase::Review));
        assert_eq!(check.cursor.get(), check.index);
        assert!(check.ports.borrow().is_empty());
        prior = Some((selected, run.read("selected.bin")));
        cycles.push(report);
    }
    println!(
        "{}",
        json!({"cycles":cycles,"phase":format!("{phase:?}"),"ports":[]})
    );
}
