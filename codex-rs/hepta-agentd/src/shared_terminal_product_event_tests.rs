//! Paired offline replay through 192 signed Agentd decisions and outcomes.
//! The worker sees a gap, then a committed arm, then the corresponding data.
//! No target is sent to the worker before the answer for that arm.
use std::collections::BTreeSet;
use std::fmt::Write;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::Fixture;
use super::Reply;
use super::Request;
use super::digest;
use super::id;
use super::product;
use super::worker::KernelWorker;

pub(super) struct Events {
    pub receipts: Vec<CandidateSetCompletenessReceiptV1>,
    pub means: [[FixedQ32; 2]; 2],
}

pub(super) async fn collect(fixture: &Fixture, worker: &mut KernelWorker, cases: &str) -> Events {
    let mut predecessor = Digest32::ZERO;
    let mut sums = [[0_i64; 2]; 2];
    let mut counts = [[0_u32; 2]; 2];
    let mut trace = String::new();
    let mut receipts = Vec::new();
    let mut cases_seen = BTreeSet::new();
    let mut events_seen = BTreeSet::new();
    for line in cases.lines().filter(|line| line.starts_with("fit ")) {
        let row = line.split_ascii_whitespace().collect::<Vec<_>>();
        let key = row[1];
        assert!(cases_seen.insert(key));
        let gap = row[4].parse::<i64>().expect("gap");
        for action in ["read", "fast"] {
            let [state] = worker.call("train_sense", &[gap]);
            let sensor = match state {
                0 => "easy",
                1 => "hard",
                _ => panic!("unexpected sensor"),
            };
            assert_eq!(sensor, row[2]);
            let name = format!("{sensor}.{key}.{action}");
            let sequence = u64::try_from(receipts.len()).expect("bounded") + 1;
            let (decision, receipt) = product::commit(fixture, &name, sequence, predecessor);
            assert_eq!(decision.selected_candidate_id, id(action));
            assert_eq!(decision.completeness.state_digest, digest(sensor));
            assert_eq!(receipt.sequence.get(), sequence * 2 - 1);
            assert!(events_seen.insert(receipt.event_digest));
            let arm = i64::from(decision.selected_candidate_id.as_str() == "read");
            assert_eq!(worker.call("train_commit", &[arm]), [arm]);
            let inputs = if arm == 1 {
                row[5..]
                    .iter()
                    .map(|x| x.parse::<i64>().expect("facts"))
                    .collect::<Vec<_>>()
            } else {
                vec![row[5].parse::<i64>().expect("top document")]
            };
            let [answer] = worker.call("train_run", &inputs);
            if arm == 0 {
                assert_eq!(answer, inputs[0]);
            }
            let target = row[3].parse::<i64>().expect("target after answer");
            let [reward] = worker.call("train_observe", &[answer, target]);
            assert_eq!(
                reward,
                (50 * i64::from(answer == target) - arm) * (FixedQ32::ONE.raw() / 50)
            );
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{name}.outcome-record")),
                outcome_id: id(&format!("{name}.outcome")),
                episode_id: decision.episode_id,
                observer: fixture.signing.principals[1].clone(),
                observed_at: Some(now),
                value: Some(FixedQ32::from_raw(reward)),
                unit_profile_digest: digest("native-reward-units"),
                support_digest: digest(&format!(
                    "paired.v4 {name} {gap} {answer} {target} {}",
                    receipt.event_digest
                )),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now,
                    expected_delay_profile_digest: digest("native-delay-profile"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(now),
                },
            };
            let evidence = fixture.signing.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            );
            let append = || Request::Outcome {
                predecessor: receipt.chain_digest,
                outcome: Box::new(outcome.clone()),
                evidence: Box::new(evidence.clone()),
            };
            let Reply::Append(applied) = fixture.handle.call(append()).await.expect("outcome")
            else {
                panic!("expected outcome append")
            };
            assert_eq!(applied.sequence.get(), sequence * 2);
            assert_eq!(applied.disposition, AppendDisposition::Appended);
            assert!(events_seen.insert(applied.event_digest));
            let Reply::Append(replay) = fixture.handle.call(append()).await.expect("retry") else {
                panic!("expected outcome replay")
            };
            assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
            assert_eq!(replay.sequence, applied.sequence);
            assert_eq!(replay.event_digest, applied.event_digest);
            assert_eq!(replay.chain_digest, applied.chain_digest);
            predecessor = applied.chain_digest;
            receipts.push(decision.completeness);
            let i = usize::from(state == 1);
            let j = usize::from(arm == 1);
            counts[i][j] += 1;
            sums[i][j] += reward;
            writeln!(
                trace,
                "{key} {sensor} {action} {} {} {answer} {target} {reward} {} {}",
                receipt.sequence.get(),
                applied.sequence.get(),
                receipt.event_digest,
                applied.event_digest
            )
            .expect("event trace");
        }
    }
    assert_eq!(
        (cases_seen.len(), receipts.len(), events_seen.len()),
        (96, 192, 384)
    );
    assert_eq!(counts, [[48, 48], [48, 48]]);
    let means = sums.map(|actions| {
        actions.map(|sum| {
            let units = sum.div_euclid(48);
            let rem = sum.rem_euclid(48);
            let carry = rem > 24 || (rem == 24 && units.rem_euclid(2) != 0);
            FixedQ32::from_raw(units + i64::from(carry))
        })
    });
    if let Some(path) = std::env::var_os("HEPTA_R9_EVENT_TRACE") {
        std::fs::write(path, trace).expect("write paired events");
    }
    Events { receipts, means }
}
