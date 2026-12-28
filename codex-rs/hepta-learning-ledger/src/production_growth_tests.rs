//! Opt-in target-host curve for the actual signed product writer. Timing is
//! observational, never an acceptance threshold; recovery and exact replay are
//! asserted at every history size. Signature creation is outside append timing.
use super::*;
use std::time::Instant;

use pretty_assertions::assert_eq;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn percentile_ns(samples: &mut [u128], percentile: usize) -> u128 {
    samples.sort_unstable();
    samples[(samples.len() - 1) * percentile / 100]
}

fn process_rss_kib() -> Option<u64> {
    fs::read_to_string("/proc/self/status")
        .ok()?
        .lines()
        .find_map(|line| {
            line.strip_prefix("VmRSS:")?
                .split_whitespace()
                .next()?
                .parse()
                .ok()
        })
}

fn process_cpu_ticks() -> Option<u64> {
    let stat = fs::read_to_string("/proc/self/stat").ok()?;
    let (_, fields) = stat.rsplit_once(')')?;
    let fields = fields.split_whitespace().collect::<Vec<_>>();
    let user = fields.get(11)?.parse::<u64>().ok()?;
    let system = fields.get(12)?.parse::<u64>().ok()?;
    user.checked_add(system)
}

fn optional_number(value: Option<u64>) -> String {
    value.map_or_else(|| "null".to_string(), |number| number.to_string())
}

#[test]
#[ignore = "target-host signed writer growth curve; execute explicitly with --ignored"]
fn signed_product_history_curve_append_lookup_reopen_and_exact_retry() {
    let fixture = Fixture::new();
    let directory = fixture.directory();
    let ledger = must(DurableLedger::create(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 8192,
    ));
    let witness = must(LedgerWitnessStore::create(
        fixture.file("witness"),
        binding(),
    ));
    let mut writer = must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ));
    let first = decision();
    let signed = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&first)),
    );
    let original =
        must(writer.append_decision(Digest32::ZERO, first.clone(), &signed, /*now*/ 50));
    let mut predecessor = original.chain_digest;
    let mut committed = 1;
    for records in [64_usize, 256, 1024, 4096] {
        let cpu_before = process_cpu_ticks();
        let mut append_samples = Vec::with_capacity(records - committed);
        let mut last = first.clone();
        for index in committed..records {
            last = decision();
            last.record_id = id(&format!("curve-record-{index}"));
            last.episode_id = id(&format!("curve-episode-{index}"));
            let evidence = sign(
                writer.verifier(),
                "generator",
                LearningEvidenceRoleV1::Generator,
                &must(decision_signing_payload_v2(&last)),
            );
            let started = Instant::now();
            let receipt =
                must(writer.append_decision(predecessor, last.clone(), &evidence, /*now*/ 50));
            append_samples.push(started.elapsed().as_nanos());
            predecessor = receipt.chain_digest;
        }
        let window_cpu_ticks = cpu_before
            .zip(process_cpu_ticks())
            .and_then(|(before, after)| after.checked_sub(before));
        let mut lookup_samples = Vec::with_capacity(100);
        for index in 0..100 {
            let record = if index % 2 == 0 { &first } else { &last };
            let started = Instant::now();
            must(writer.verify_active_decision_binding(&record.record_id, &record.episode_id));
            lookup_samples.push(started.elapsed().as_nanos());
        }
        let frontier = must(writer.witness_frontier());
        assert_eq!(frontier.anchor.sequence, records as u64);
        let before_disk = must(fixture.file("ledger").metadata()).len();
        let before_witness = must(fixture.file("witness").metadata()).len();
        let mut retry_samples = Vec::with_capacity(32);
        for _ in 0..32 {
            let started = Instant::now();
            let retry = must(writer.append_decision(
                Digest32::ZERO,
                first.clone(),
                &signed,
                /*now*/ 50,
            ));
            retry_samples.push(started.elapsed().as_nanos());
            assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
            assert_eq!(retry.chain_digest, original.chain_digest);
        }
        assert_eq!(must(writer.witness_frontier()), frontier);
        assert_eq!(must(fixture.file("ledger").metadata()).len(), before_disk);
        assert_eq!(
            must(fixture.file("witness").metadata()).len(),
            before_witness
        );
        let rss_before_reopen_kib = process_rss_kib();
        drop(writer);
        let trust = activated_trust();
        let started = Instant::now();
        let ledger = must(DurableLedger::recover(
            fixture.file("ledger"),
            binding(),
            /*max_records*/ 8192,
            LedgerRecovery::Acknowledged(frontier.anchor),
        ));
        let witness = must(LedgerWitnessStore::recover(
            fixture.file("witness"),
            binding(),
        ));
        writer = must(LedgerWriter::from_durable(
            ledger, witness, trust, &directory, &directory,
        ));
        let reopen_ns = started.elapsed().as_nanos();
        assert_eq!(must(writer.witness_frontier()), frontier);
        must(writer.verify_active_decision_binding(&first.record_id, &first.episode_id));
        let retry =
            must(writer.append_decision(Digest32::ZERO, first.clone(), &signed, /*now*/ 50));
        assert_eq!(retry.chain_digest, original.chain_digest);
        // A recovered cache must not admit a same-ID, different-body replay.
        let mut changed = first.clone();
        changed.support_digest = digest("substituted-curve-body");
        let changed_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &must(decision_signing_payload_v2(&changed)),
        );
        assert!(
            writer
                .append_decision(Digest32::ZERO, changed, &changed_evidence, /*now*/ 50)
                .is_err()
        );
        assert_eq!(must(writer.witness_frontier()), frontier);
        println!(
            concat!(
                "HEPTA_LEDGER_GROWTH_V1 {{\"records\":{},\"append_samples\":{},",
                "\"append_p50_ns\":{},\"append_p95_ns\":{},\"append_p99_ns\":{},",
                "\"lookup_p50_ns\":{},\"lookup_p99_ns\":{},\"retry_p99_ns\":{},",
                "\"reopen_ns\":{},\"ledger_bytes\":{},\"witness_bytes\":{},",
                "\"rss_before_reopen_kib\":{},\"rss_after_reopen_kib\":{},\"window_cpu_ticks\":{}}}"
            ),
            records,
            append_samples.len(),
            percentile_ns(&mut append_samples, /*percentile*/ 50),
            percentile_ns(&mut append_samples, /*percentile*/ 95),
            percentile_ns(&mut append_samples, /*percentile*/ 99),
            percentile_ns(&mut lookup_samples, /*percentile*/ 50),
            percentile_ns(&mut lookup_samples, /*percentile*/ 99),
            percentile_ns(&mut retry_samples, /*percentile*/ 99),
            reopen_ns,
            before_disk,
            before_witness,
            optional_number(rss_before_reopen_kib),
            optional_number(process_rss_kib()),
            optional_number(window_cpu_ticks)
        );
        committed = records;
    }
}
