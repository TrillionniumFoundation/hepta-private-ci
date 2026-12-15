use super::*;
use pretty_assertions::assert_eq;

fn previous() -> ClockRecord {
    ClockRecord {
        boot_id: "first".into(),
        boottime_ns: 10,
        unix_ns: 100,
        wall_ns: 100,
        ceiling_ns: 100 + HORIZON_NS,
    }
}

fn sample(boot: &str, before_ns: u64, after_ns: u64, realtime_ns: u64) -> ClockSample {
    ClockSample {
        boot_id: boot.into(),
        before_ns,
        after_ns,
        realtime_ns,
    }
}

#[test]
fn elapsed_projection_counts_suspend_and_is_persisted_conservatively() {
    assert_eq!(
        project(
            &previous(),
            sample(
                "first", /*before_ns*/ 30, /*after_ns*/ 35, /*realtime_ns*/ 110
            )
        ),
        Ok(ClockRecord {
            boot_id: "first".into(),
            boottime_ns: 30,
            unix_ns: 120,
            wall_ns: 110,
            ceiling_ns: 120 + HORIZON_NS,
        })
    );
    assert_eq!(
        project(
            &previous(),
            sample(
                "first", /*before_ns*/ 30, /*after_ns*/ 35, /*realtime_ns*/ 150
            )
        ),
        Ok(ClockRecord {
            boot_id: "first".into(),
            boottime_ns: 30,
            unix_ns: 150,
            wall_ns: 150,
            ceiling_ns: 150 + HORIZON_NS,
        })
    );
}

#[test]
fn rollback_and_uncertain_samples_are_refused() {
    for sample in [
        sample(
            "first", /*before_ns*/ 9, /*after_ns*/ 20, /*realtime_ns*/ 110,
        ),
        sample(
            "first", /*before_ns*/ 20, /*after_ns*/ 19, /*realtime_ns*/ 110,
        ),
        sample(
            "first", /*before_ns*/ 20, /*after_ns*/ 21, /*realtime_ns*/ 99,
        ),
        sample(
            "second", /*before_ns*/ 1, /*after_ns*/ 2, /*realtime_ns*/ 99,
        ),
    ] {
        assert_eq!(
            project(&previous(), sample),
            Err(AuthorityTrustError::Invalid)
        );
    }
    let previous = ClockRecord {
        unix_ns: u64::MAX,
        ..previous()
    };
    assert_eq!(
        project(
            &previous,
            sample(
                "first",
                /*before_ns*/ 11,
                /*after_ns*/ 12,
                /*realtime_ns*/ u64::MAX
            )
        ),
        Err(AuthorityTrustError::Invalid)
    );
}

#[test]
fn a_reboot_requires_wall_clock_at_or_above_retained_highwater() {
    assert_eq!(
        project(
            &previous(),
            sample(
                "second",
                /*before_ns*/ 1,
                /*after_ns*/ 2,
                /*realtime_ns*/ HORIZON_NS + 99
            )
        ),
        Err(AuthorityTrustError::Invalid)
    );
    assert_eq!(
        project(
            &previous(),
            sample(
                "second",
                /*before_ns*/ 1,
                /*after_ns*/ 2,
                /*realtime_ns*/ HORIZON_NS + 100
            )
        ),
        Ok(ClockRecord {
            boot_id: "second".into(),
            boottime_ns: 1,
            unix_ns: HORIZON_NS + 100,
            wall_ns: HORIZON_NS + 100,
            ceiling_ns: 2 * HORIZON_NS + 100,
        })
    );
}

#[test]
fn post_io_observation_uses_actual_sample_and_never_publishes_a_ceiling_as_now() {
    let durable = ClockRecord {
        boot_id: "first".into(),
        boottime_ns: 10_000_000,
        unix_ns: 10_000_000_000,
        wall_ns: 10_000_000_000,
        ceiling_ns: 11_000_000_000,
    };
    let observed = observe_after_io(
        &durable,
        sample(
            "first",
            /*before_ns*/ 20_000_000,
            /*after_ns*/ 21_000_000,
            /*realtime_ns*/ 10_010_000_000,
        ),
    )
    .unwrap();
    assert_eq!(
        observed,
        HostAuthorityClockObservation {
            projection: HostAuthorityClockProjection {
                schema_version: 1,
                boot_id: "first".into(),
                anchor_boottime_ns: 10_000_000,
                anchor_unix_ms: 10_000,
                ceiling_unix_ms: 11_000
            },
            observed_unix_ms: 10_011,
        }
    );
    assert_eq!(
        observe_after_io(
            &durable,
            sample(
                "first",
                /*before_ns*/ 1_020_000_000,
                /*after_ns*/ 1_021_000_000,
                /*realtime_ns*/ 11_010_000_000
            )
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(
        observe_after_io(
            &durable,
            sample(
                "second",
                /*before_ns*/ 1,
                /*after_ns*/ 2,
                /*realtime_ns*/ 12_000_000_000
            )
        ),
        Err(AuthorityTrustError::Unavailable)
    );
}

#[test]
fn actual_os_sample_is_bounded_and_ordered() {
    let sample = sample_os_clock().unwrap();
    assert!(sample.after_ns >= sample.before_ns);
    assert!(sample.realtime_ns > 0);
}

#[test]
fn post_io_forward_step_is_not_published_with_an_old_mapping() {
    let durable = ClockRecord {
        boot_id: "same-boot".into(),
        boottime_ns: 100_000_000,
        unix_ns: 10_000_000_000,
        wall_ns: 10_000_000_000,
        ceiling_ns: 11_000_000_000,
    };
    assert_eq!(
        observe_after_io(
            &durable,
            sample(
                "same-boot",
                /*before_ns*/ 110_000_000,
                /*after_ns*/ 110_100_000,
                /*realtime_ns*/ 10_900_000_000
            )
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    // A higher mapping can only be published after it is first committed
    // by CAS. Returning from that durable mapping then binds all reopened
    // clocks, including if wall time falls within the original old anchor.
    let advanced = project(
        &durable,
        sample(
            "same-boot",
            /*before_ns*/ 110_000_000,
            /*after_ns*/ 110_100_000,
            /*realtime_ns*/ 10_900_000_000,
        ),
    )
    .unwrap();
    let observed = observe_after_io(
        &advanced,
        sample(
            "same-boot",
            /*before_ns*/ 115_000_000,
            /*after_ns*/ 115_100_000,
            /*realtime_ns*/ 10_905_000_000,
        ),
    )
    .unwrap();
    assert_eq!(observed.observed_unix_ms, 10_905);
    let from_projection = observed.projection.anchor_unix_ms
        + (115_100_000 - observed.projection.anchor_boottime_ns) / 1_000_000;
    assert_eq!(from_projection, observed.observed_unix_ms);
    assert_eq!(
        project(
            &advanced,
            sample(
                "same-boot",
                /*before_ns*/ 120_000_000,
                /*after_ns*/ 120_100_000,
                /*realtime_ns*/ 10_050_000_000
            )
        ),
        Err(AuthorityTrustError::Invalid)
    );
}

#[test]
fn replacement_projection_keeps_submillisecond_phase_and_never_moves_backwards() {
    let durable = ClockRecord {
        boot_id: "same-boot".into(),
        boottime_ns: 10_000_000,
        unix_ns: 10_000_000_025,
        wall_ns: 10_000_000_000,
        ceiling_ns: 11_000_000_025,
    };
    let old = observe_after_io(
        &durable,
        sample(
            "same-boot",
            /*before_ns*/ 11_000_000,
            /*after_ns*/ 11_000_000,
            /*realtime_ns*/ 10_001_000_000,
        ),
    )
    .unwrap()
    .projection;
    let replacement = project(
        &durable,
        sample(
            "same-boot",
            /*before_ns*/ 11_333_333,
            /*after_ns*/ 11_333_334,
            /*realtime_ns*/ 10_001_333_333,
        ),
    )
    .unwrap();
    let new = observe_after_io(
        &replacement,
        sample(
            "same-boot",
            /*before_ns*/ 12_000_000,
            /*after_ns*/ 12_000_000,
            /*realtime_ns*/ 10_002_000_000,
        ),
    )
    .unwrap()
    .projection;
    for boot in [12_000_000, 12_333_333, 12_999_999, 15_333_333] {
        let old_now = old.anchor_unix_ms + (boot - old.anchor_boottime_ns) / 1_000_000;
        let new_now = new.anchor_unix_ms + (boot - new.anchor_boottime_ns) / 1_000_000;
        assert_eq!(new_now, old_now);
    }
}
