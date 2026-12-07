use super::*;
use crate::SparseMemoryPolicyV1;
use crate::SparseMemorySourceV1;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;
const Q: i32 = 1 << 24;

fn packets(onset: u8) -> Result<Vec<(u8, u16, Vec<u8>)>, SparseMemoryErrorV1> {
    let mut source = SparseMemorySourceV1::new(0, SparseMemoryPolicyV1::FirstEventRetry)?;
    let mut packets = Vec::new();
    for tick in 0..40 {
        let input = if tick == onset { [Q, Q] } else { [0, 0] };
        if let Some(frame) = source.advance(input)? {
            packets.push((
                frame.tick(),
                frame.flags(),
                frame
                    .encode(
                        Digest32::of_bytes(b"scope"),
                        Digest32::of_bytes(b"profile"),
                        &[9; 32],
                    )?
                    .to_vec(),
            ));
        }
    }
    Ok(packets)
}

fn receiver(deadline: u16) -> Result<SparseMemoryDeadlineReceiverV1, SparseMemoryErrorV1> {
    SparseMemoryDeadlineReceiverV1::new(
        [0, 1],
        Digest32::of_bytes(b"scope"),
        Digest32::of_bytes(b"profile"),
        [[9; 32], [8; 32]],
        deadline,
    )
}

#[test]
fn original_time_boundary_stays_closed_and_actual_late_time_is_retained() -> TestResult {
    let packets = packets(36)?;
    let raw = &packets
        .iter()
        .find(|(_, flags, _)| flags & 2 != 0)
        .ok_or("event")?
        .2;
    let mut old = SparseMemoryReceiverV1::new(
        [0, 1],
        Digest32::of_bytes(b"scope"),
        Digest32::of_bytes(b"profile"),
        [[9; 32], [8; 32]],
    )?;
    let before = old.clone();
    assert_eq!(old.accept(raw, /*now*/ 40), Err(SparseMemoryErrorV1::Time));
    assert_eq!(old, before);
    let mut bounded = receiver(41)?;
    bounded.accept(raw, /*arrival*/ 40)?;
    let observation = bounded.observation();
    assert_eq!(observation.last_arrival, 40);
    assert_eq!(
        observation.received.features_q24,
        [i64::from(Q), i64::from(Q), 0, 0]
    );
    assert!(!observation.both_sources_observed);
    assert_ne!(
        receiver(39)?.observation().contract_digest,
        observation.contract_digest
    );
    Ok(())
}

#[test]
fn every_onset_through_36_survives_first_event_loss_and_three_tick_delay() -> TestResult {
    for onset in 0..=36 {
        let mut bounded = receiver(41)?;
        for (tick, flags, raw) in packets(onset)? {
            if flags & 2 != 0 {
                continue;
            }
            let arrival = u16::from(tick) + 3;
            if arrival <= 41 {
                bounded.accept(&raw, arrival)?;
            }
        }
        assert_eq!(
            bounded.observation().received.features_q24,
            [i64::from(Q), i64::from(Q), 0, 0],
            "onset {onset}"
        );
    }
    let mut too_early = receiver(40)?;
    for (tick, flags, raw) in packets(36)? {
        if flags & 2 == 0 && u16::from(tick) + 3 <= 40 {
            too_early.accept(&raw, u16::from(tick) + 3)?;
        }
    }
    assert_eq!(too_early.observation().received.features_q24, [0, 0, 0, 0]);
    Ok(())
}

#[test]
fn invalid_packet_replay_clock_and_expiry_do_not_mutate() -> TestResult {
    let packets = packets(1)?;
    let mut bounded = receiver(41)?;
    let raw = &packets[0].2;
    let mut forged = raw.clone();
    forged[76] ^= 1;
    let before = bounded.clone();
    assert_eq!(
        bounded.accept(&forged, /*arrival*/ 3),
        Err(SparseMemoryErrorV1::Authentication)
    );
    assert_eq!(bounded, before);
    assert_eq!(
        bounded.accept(raw, /*arrival*/ 42),
        Err(SparseMemoryErrorV1::Time)
    );
    assert_eq!(bounded, before);
    bounded.accept(raw, /*arrival*/ 3)?;
    let committed = bounded.clone();
    assert_eq!(
        bounded.accept(raw, /*arrival*/ 3),
        Err(SparseMemoryErrorV1::Replay)
    );
    assert_eq!(bounded, committed);
    assert_eq!(
        bounded.accept(&packets[1].2, /*arrival*/ 2),
        Err(SparseMemoryErrorV1::Time)
    );
    assert_eq!(bounded, committed);
    Ok(())
}

#[test]
fn forged_future_sender_tick_is_rejected_even_with_later_receive_contract() -> TestResult {
    let raw = &packets(1)?[0].2;
    let mut forged = raw.clone();
    forged[8..10].copy_from_slice(&40_u16.to_le_bytes());
    let tag = super::super::authenticate(&[9; 32], &forged[..84]);
    forged[84..].copy_from_slice(tag.as_array());
    let mut bounded = receiver(43)?;
    let before = bounded.clone();
    assert_eq!(
        bounded.accept(&forged, /*arrival*/ 43),
        Err(SparseMemoryErrorV1::Time)
    );
    assert_eq!(bounded, before);
    Ok(())
}
