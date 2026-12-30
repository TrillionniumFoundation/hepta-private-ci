
// Only the library's public static-lease API is used for these substitution
// checks. No model or wall clock is exercised by this unit test.
#[cfg(test)]
mod static_binding_tests {
    use super::*;
    #[test]
    fn exact_persisted_grant_refuses_single_changed_fields() {
        let dir = std::env::temp_dir().join(format!("static-grant-unit-{}", std::process::id()));
        std::fs::create_dir(&dir).unwrap();
        let p = Plan {
            arm: "cell".to_owned(),
            generation: 4,
            subject: 1,
            object: 2,
            task: 3,
            permutation: [2, 3, 4, 5, 6, 7, 1],
            max_attempts: 2,
        };
        let j = p.bind(3, 1000);
        let d = p.definition().unwrap();
        let q = input(&j, &d);
        let a = dir.join("journal");
        let b = dir.join("witness");
        let open = |fresh: bool| {
            let f = |path: &std::path::Path| {
                OpenOptions::new()
                    .create_new(fresh)
                    .read(true)
                    .write(true)
                    .open(path)
                    .unwrap()
            };
            let scope = JournalScope {
                scope_digest: plan_scope(&p).digest(),
                objective_digest: d.bundle_digest,
            };
            let w = FileAnchorWitnessStore::open(f(&b), scope, d.runtime.generation, CAP).unwrap();
            let spec = CellJournalPartitionV1 {
                scope: plan_scope(&p),
                definition: d.clone(),
                source_frontier: d.bundle_digest,
                writer_epoch: 1,
            };
            StaticLeaseFixtureV3::prepare(f(&a), w, spec, p.permutation.map(|x| x as u8), fresh)
                .unwrap()
        };
        let g = open(true);
        let static_bytes = std::fs::read(&a).unwrap();
        assert_eq!(static_bytes.len(), 40);
        assert_eq!(&static_bytes[..8], b"HPTALV03");
        let mut active = g.activate(q.clone()).unwrap();
        active.authorize(1, 1040).unwrap();
        drop(active);
        let saved = std::fs::read(&a).unwrap();
        let witness = std::fs::read(&b).unwrap();
        for axis in 0..6 {
            let mut wrong = q.clone();
            match axis {
                0 => wrong.observation[0] = 4,
                1 => {
                    wrong.monotonic_micros += 1;
                    wrong.deadline_micros += 1;
                }
                2 => wrong.objective_digest = Digest32::of_bytes(b"other target"),
                3 => wrong.ndu_snapshot_digest = Digest32::of_bytes(b"other event"),
                4 => wrong.operation_id = id("other-request"),
                _ => wrong.candidates[0].allowed = false,
            }
            // Both timestamps are admissible at the exact same grant time.
            assert_eq!(wrong.deadline_micros - wrong.monotonic_micros, DEADLINE);
            assert!(wrong.monotonic_micros <= 1040 && 1040 < wrong.deadline_micros);
            assert!(open(false).activate(wrong).is_err(), "accepted axis {axis}");
            assert_eq!(std::fs::read(&a).unwrap(), saved);
            assert_eq!(std::fs::read(&b).unwrap(), witness);
        }
        let mut ok = open(false).activate(q).unwrap();
        ok.verify_locked().unwrap();
        assert_eq!(ok.outstanding(), 1);
        drop(ok);
        std::fs::remove_file(a).unwrap();
        std::fs::remove_file(b).unwrap();
        std::fs::remove_dir(dir).unwrap();
    }
}
