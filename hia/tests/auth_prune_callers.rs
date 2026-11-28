use chrono::DateTime;
use chrono::Duration;
use chrono::Utc;
use std::cell::Cell;
use std::io::Read;
use std::io::Write;

#[cfg(not(feature = "hia-native"))]
compile_error!("offset replay must execute the actual native feature");

#[path = "../datetime_offset.rs"]
mod hia_datetime_offset;

thread_local! {
    static CLOCK: Cell<Option<(DateTime<Utc>, u64)>> = const { Cell::new(None) };
}

fn read_clock() -> DateTime<Utc> {
    CLOCK.with(|clock| {
        let (now, count) = clock.get().unwrap();
        assert_eq!(count, 0, "a production calculation read its clock twice");
        clock.set(Some((now, count + 1)));
        now
    })
}

// These are the complete actual calculation/comparison fragments. Only the
// clock and prune-loop continuation are observation seams. Full source custody
// also binds the original authentication, filesystem behavior, and test bodies.
include!(env!("CODEX_AUTH_PRUNE_METHODS"));

fn observe(now: DateTime<Utc>, call: impl FnOnce() -> bool) -> [u64; 4] {
    CLOCK.with(|clock| clock.set(Some((now, 0))));
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(call));
    let reads = CLOCK.with(|clock| clock.get().unwrap().1);
    match result {
        Ok(value) => [1, u64::from(value), reads, 0],
        Err(error) => {
            let (message, payload_kind) = if let Some(value) = error.downcast_ref::<&str>() {
                (*value, 1)
            } else if let Some(value) = error.downcast_ref::<String>() {
                (value.as_str(), 2)
            } else {
                panic!("unexpected offset panic payload type");
            };
            let status = match message {
                "`DateTime + TimeDelta` overflowed" => 2,
                "`DateTime - TimeDelta` overflowed" => 3,
                other => panic!("unexpected production offset panic: {other}"),
            };
            [status, 0, reads, payload_kind]
        }
    }
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 16, 0);
    let mut trace = std::io::BufWriter::new(std::io::stdout().lock());
    let original_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(|_| {}));
    let mut typed = [0_u64; 3];
    let mut statuses = [[0_u64; 4]; 3];
    let mut decisions = [[0_u64; 2]; 3];
    let mut clock_reads = [0_u64; 3];
    let mut outside_typed_domain = 0_u64;
    let mut unavailable_boundary_or_neighbor = [0_u64; 3];
    let epoch = DateTime::<Utc>::from_timestamp(0, 0).unwrap();
    for (index, raw) in input.chunks_exact(16).enumerate() {
        let seconds = i64::from_le_bytes(raw[..8].try_into().unwrap());
        let nanos = u64::from_le_bytes(raw[8..].try_into().unwrap());
        let timestamp = u32::try_from(nanos)
            .ok()
            .and_then(|nanos| DateTime::<Utc>::from_timestamp(seconds, nanos));
        if timestamp.is_none() {
            outside_typed_domain += 1;
        }
        for operation in 0..3 {
            // Input preparation uses the exact original calculation to obtain
            // its comparison boundary; both implementations receive identical
            // operands. Failed/edge preparation is explicit in the transcript.
            let boundary = timestamp.and_then(|now| {
                std::panic::catch_unwind(|| original::boundary(now, operation)).ok()
            });
            for mode in 0..3 {
                let mut row = [0_u64; 13];
                row[0] = operation as u64;
                row[1] = mode;
                if let Some(now) = timestamp {
                    let peer = boundary.and_then(|value| match mode {
                        0 => Some(value),
                        1 => value.checked_sub_signed(Duration::nanoseconds(1)),
                        2 => value.checked_add_signed(Duration::nanoseconds(1)),
                        _ => unreachable!(),
                    });
                    if peer.is_none() {
                        unavailable_boundary_or_neighbor[operation] += 1;
                    }
                    row[4] = u64::from(peer.is_some());
                    let peer = peer.unwrap_or(epoch);
                    row[2] = peer.timestamp() as u64;
                    row[3] = u64::from(peer.timestamp_subsec_nanos());
                    let old = observe(now, || match operation {
                        0 => original::token(peer),
                        1 => original::fallback(peer),
                        2 => original::prune(now, peer),
                        _ => unreachable!(),
                    });
                    let new = observe(now, || match operation {
                        0 => current::token(peer),
                        1 => current::fallback(peer),
                        2 => current::prune(now, peer),
                        _ => unreachable!(),
                    });
                    if old != new {
                        std::panic::set_hook(original_hook);
                        panic!(
                            "offset input {index} op {operation} mode {mode}: original {old:?}, native {new:?}"
                        );
                    }
                    assert_eq!(old[2], u64::from(operation != 2));
                    typed[operation] += 1;
                    statuses[operation][old[0] as usize] += 1;
                    clock_reads[operation] += old[2];
                    if old[0] == 1 {
                        decisions[operation][old[1] as usize] += 1;
                    }
                    row[5..9].copy_from_slice(&old);
                    row[9..].copy_from_slice(&new);
                }
                for word in row {
                    trace.write_all(&word.to_le_bytes()).unwrap();
                }
            }
        }
    }
    trace.flush().unwrap();
    std::panic::set_hook(original_hook);
    let input_cases = input.len() / 16;
    assert!(
        typed
            .iter()
            .all(|count| *count == (input_cases as u64 - outside_typed_domain) * 3)
    );
    assert!(
        decisions
            .iter()
            .all(|counts| counts.iter().all(|count| *count > 0))
    );
    assert!(statuses[0][2] > 0 && statuses[1][3] > 0 && statuses[2][3] > 0);
    eprintln!(
        "AUTH_PRUNE_REPORT={{\"input_cases\":{input_cases},\"comparisons\":{},\"typed_cases\":{typed:?},\"statuses\":{statuses:?},\"decisions\":{decisions:?},\"clock_reads_per_implementation\":{clock_reads:?},\"outside_typed_domain\":{outside_typed_domain},\"unavailable_boundary_or_neighbor\":{unavailable_boundary_or_neighbor:?}}}",
        input_cases * 9
    );
}
