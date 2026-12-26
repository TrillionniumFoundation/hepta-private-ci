//! Test-only task protocol. The peer scores one observed action at a time.
use super::*;
use std::collections::BTreeSet;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

pub(super) const DEFERRED: &str = "HEPTA_TEST_CACHE_DEFERRED";

pub(super) struct Assignment {
    peer: Questions,
    slot: u8,
    pub(super) tasks: [String; 9],
}

fn validate(tasks: &[String; 9]) -> TestResult<()> {
    let mut unique = BTreeSet::new();
    for text in tasks {
        let digest: Digest32 = text.parse()?;
        if digest == Digest32::ZERO || digest.to_string() != *text || !unique.insert(digest) {
            return Err("invalid task assignment".into());
        }
    }
    Ok(())
}

fn binary(question: &str, [echo, score]: [String; 2]) -> Result<bool, String> {
    if echo != question {
        return Err("mismatched task response".to_string());
    }
    match score.as_str() {
        "1" => Ok(true),
        "0" => Ok(false),
        _ => Err("non-binary response".to_string()),
    }
}

impl Assignment {
    pub(super) fn open(peer: &Questions, slot: u8) -> TestResult<Self> {
        let tasks = peer.ask(&format!("I {slot}"))?;
        validate(&tasks)?;
        Ok(Self {
            peer: peer.clone(),
            slot,
            tasks,
        })
    }

    pub(super) fn after(
        &self,
        index: usize,
        role: &str,
        expected: &'static str,
    ) -> observer::ObserverMode {
        let peer = self.peer.clone();
        let msg = format!(
            "S {} {index} {} {role} {expected}",
            self.slot, self.tasks[index]
        );
        let once = AtomicBool::new(false);
        observer::ObserverMode::DeferredMatch {
            expected,
            score: Arc::new(move || {
                if once.swap(true, Ordering::SeqCst) {
                    return Err("score already requested".to_string());
                }
                let response = peer.ask(&msg).map_err(|e| e.to_string())?;
                binary(&msg, response)
            }),
        }
    }
}

#[test]
fn deferred_task_and_score_identity() -> TestResult<()> {
    let mut rows = std::array::from_fn(|i| Digest32::of_bytes(&[i as u8]).to_string());
    validate(&rows)?;
    let last = rows[8].clone();
    rows[8] = rows[1].clone();
    assert!(validate(&rows).is_err());
    rows[8] = Digest32::ZERO.to_string();
    assert!(validate(&rows).is_err());
    rows[8] = last;
    for (s, v) in [("1", true), ("0", false)] {
        assert_eq!(binary("task", ["task".into(), s.into()]), Ok(v));
    }
    assert!(binary("task", ["other".into(), "0".into()]).is_err());
    assert!(binary("task", ["task".into(), "2".into()]).is_err());

    let (socket, mut remote) = UnixStream::pair()?;
    let peer = Questions::from_stream(socket)?;
    let assignment = Assignment {
        peer,
        slot: 0,
        tasks: rows,
    };
    let observer::ObserverMode::DeferredMatch { score, .. } = assignment.after(8, "use", "read")
    else {
        return Err("mode".into());
    };
    remote.set_nonblocking(true)?;
    let mut byte = [0];
    let waiting = remote
        .read(&mut byte)
        .expect_err("no question before scoring");
    assert_eq!(waiting.kind(), std::io::ErrorKind::WouldBlock);
    remote.set_nonblocking(false)?;
    let expected = format!("S 0 8 {} use read", assignment.tasks[8]);
    writeln!(
        remote,
        "{}",
        serde_json::to_string(&[expected.as_str(), "0"])?
    )?;
    assert_eq!(score(), Ok(false));
    assert!(score().is_err());
    drop(assignment);
    drop(score);
    let mut sent = String::new();
    remote.read_to_string(&mut sent)?;
    assert_eq!(sent, format!("{expected}\n"));
    Ok(())
}
