use super::*;

#[derive(Debug, Eq, PartialEq)]
enum Sample {
    Instant,
    Wall,
}

struct PausedClock {
    origin: Instant,
    wall_at_origin: Duration,
    gap: Duration,
    samples: Vec<Sample>,
}
impl RunStartClock for PausedClock {
    fn instant(&mut self) -> Instant {
        let elapsed = if self.samples.is_empty() {
            Duration::ZERO
        } else {
            self.gap
        };
        self.samples.push(Sample::Instant);
        self.origin + elapsed
    }
    fn wall_since_epoch(&mut self) -> Result<Duration, AgentdIntelligenceProductError> {
        let elapsed = if self.samples.is_empty() {
            Duration::ZERO
        } else {
            self.gap
        };
        self.samples.push(Sample::Wall);
        Ok(self.wall_at_origin + elapsed)
    }
}

#[test]
fn pause_between_samples_cannot_extend_the_original_run_or_auth_cutoff() {
    // Either durable admission or authentication may supply the tighter bound.
    for (run_ms, auth_ms) in [(2_000, 3_000), (3_000, 2_000)] {
        let origin = Instant::now();
        let mut clock = PausedClock {
            origin,
            wall_at_origin: Duration::from_secs(1),
            gap: Duration::from_millis(400),
            samples: Vec::new(),
        };
        let (cutoff, deadline_ms) =
            with_clock(run_ms * 1_000, auth_ms, &mut clock).expect("remaining original window");
        assert_eq!(clock.samples, [Sample::Instant, Sample::Wall]);
        assert_eq!(deadline_ms, 2_000);
        assert_eq!(cutoff.duration_since(origin), Duration::from_millis(600));
        assert!(cutoff <= origin + Duration::from_millis(1_000));
    }
}

#[test]
fn expiry_during_sampling_does_not_create_a_fresh_window() {
    for gap_ms in [1_000, 1_400] {
        let mut clock = PausedClock {
            origin: Instant::now(),
            wall_at_origin: Duration::from_secs(1),
            gap: Duration::from_millis(gap_ms),
            samples: Vec::new(),
        };
        assert!(matches!(
            with_clock(
                /*deadline_unix_micros*/ 2_000_000, /*expires_at_ms*/ 3_000, &mut clock
            ),
            Err(AgentdIntelligenceProductError::TimedOut)
        ));
        assert_eq!(clock.samples, [Sample::Instant, Sample::Wall]);
    }
}

#[test]
fn fractional_wall_samples_only_shorten_the_retained_millisecond_cutoff() {
    for (wall_nanos, remaining_micros) in [(1_000_900_000, 100), (1_000_900_001, 99)] {
        let origin = Instant::now();
        let mut clock = PausedClock {
            origin,
            wall_at_origin: Duration::from_nanos(wall_nanos),
            gap: Duration::ZERO,
            samples: Vec::new(),
        };
        let (cutoff, deadline_ms) = with_clock(
            /*deadline_unix_micros*/ 1_001_999, /*expires_at_ms*/ 2_000, &mut clock,
        )
        .expect("sub-millisecond remainder");
        assert_eq!(deadline_ms, 1_001);
        assert_eq!(
            cutoff.duration_since(origin),
            Duration::from_micros(remaining_micros)
        );
        let exact_remainder = Duration::from_millis(deadline_ms) - clock.wall_at_origin;
        assert!(cutoff <= origin + exact_remainder);
    }
}
