use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn profile() -> CartSensorProfileV1 {
    CartSensorProfileV1 {
        generation: Generation::new(/*value*/ 17).expect("generation"),
        clock: Digest32::of_bytes(b"cart.transport.clock"),
        synthetic_calibration: Digest32::of_bytes(b"cart.transport.calibration"),
        valid_until_tick: 100,
    }
}

fn sample(profile: CartSensorProfileV1) -> SyntheticCartObservationV1 {
    SyntheticCartObservationV1 {
        state: CartStateV1 {
            position_q24: CART_Q24_SCALE / 4,
            velocity_q24: 0,
        },
        tick: 3,
        generation: profile.generation,
        clock: profile.clock,
        synthetic_calibration: profile.synthetic_calibration,
    }
}

fn bound_command(
    profile: CartSensorProfileV1,
    sample: SyntheticCartObservationV1,
) -> CartCommandV1 {
    CartCommandV1::bound(
        sample.generation,
        sample.tick,
        profile.profile_digest(),
        sample.observation_digest(),
        CartControlMode::TrackOrigin,
        -CART_Q24_SCALE,
        /*saturated*/ false,
    )
}

fn native_reply(packet: &Packet) -> (u32, [u8; REPLY_BYTES], [u8; REPLY_BYTES]) {
    let mut output = [0_u8; REPLY_BYTES];
    let mut workspace = [0_u8; REPLY_BYTES];
    let used = codex_utils_hia_native::control_cart(&packet.bytes, &mut output, &mut workspace)
        .expect("actual HIA reply");
    assert_eq!(used, REPLY_BYTES as u32);
    (used, output, workspace)
}

#[test]
fn every_preimage_byte_is_bound_to_the_original_request() {
    let profile = profile();
    let sample = sample(profile);
    let command = bound_command(profile, sample);
    let mut profile_packet = Packet::new(Operation::ProfileDigest);
    profile_packet.profile(profile);
    let mut sample_packet = Packet::new(Operation::ObservationDigest);
    sample_packet.sample(sample);
    let mut command_packet = Packet::new(Operation::CommandDigest);
    command_packet.command_payload(command);
    for (packet, preimage_len) in [
        (profile_packet, 119),
        (sample_packet, 132),
        (command_packet, 122),
    ] {
        let (used, output, workspace) = native_reply(&packet);
        assert_eq!(
            packet.decode_reply(used, output, &workspace).map(|_| ()),
            Ok(())
        );
        for index in 64..64 + preimage_len {
            let mut changed = output;
            changed[index] ^= 1;
            assert_eq!(
                packet.decode_reply(used, changed, &workspace).map(|_| ()),
                Err(CartError::NativeBoundary),
                "preimage byte {index}"
            );
        }
    }
}

#[test]
fn header_echo_tail_and_workspace_corruption_fail_closed() {
    let mut packet = Packet::new(Operation::ProfileDigest);
    packet.profile(profile());
    let (used, output, workspace) = native_reply(&packet);
    for index in [0, 8, 16, 24, 56, 255, 256, 1184, 1279] {
        let mut changed = output;
        changed[index] ^= 1;
        assert_eq!(
            packet.decode_reply(used, changed, &workspace).map(|_| ()),
            Err(CartError::NativeBoundary)
        );
    }
    let mut changed_workspace = workspace;
    changed_workspace[REPLY_BYTES - 1] = 1;
    assert_eq!(
        packet
            .decode_reply(used, output, &changed_workspace)
            .map(|_| ()),
        Err(CartError::NativeBoundary)
    );
    assert_eq!(
        packet
            .decode_reply(used - 1, output, &workspace)
            .map(|_| ()),
        Err(CartError::NativeBoundary)
    );
}

#[test]
fn advance_reply_preserves_state_tick_and_latch_invariants() {
    let profile = profile();
    let sample = sample(profile);
    let command = bound_command(profile, sample);
    let mut packet = Packet::new(Operation::Advance);
    packet.state(sample.state);
    packet.profile(profile);
    packet.word(/*offset*/ 264, sample.tick);
    packet.word(/*offset*/ 272, /*value*/ 0);
    packet.command_payload(command);
    packet.digest(/*offset*/ 384, command.binding_digest);
    packet.digest(/*offset*/ 416, profile.profile_digest());
    packet.digest(/*offset*/ 448, sample.observation_digest());
    packet.digest(/*offset*/ 480, command.calculated_binding_digest());
    let (used, output, workspace) = native_reply(&packet);
    assert_eq!(
        packet.decode_reply(used, output, &workspace).map(|_| ()),
        Ok(())
    );
    for (offset, value) in [
        (24, (CART_Q24_SCALE + 1) as u64),
        (32, (CART_Q24_SCALE + 1) as u64),
        (24, CART_Q24_SCALE as u64),
        (40, sample.tick),
        (40, u64::MAX),
        (48, 1),
    ] {
        let mut changed = output;
        changed[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        assert_eq!(
            packet.decode_reply(used, changed, &workspace).map(|_| ()),
            Err(CartError::NativeBoundary)
        );
    }
}
