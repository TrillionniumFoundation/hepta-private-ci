use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn fixture(mode: CartControlMode) -> (CartSimulatorV1, CartCommandV1) {
    let profile = CartSensorProfileV1 {
        generation: Generation::new(/*value*/ 1).expect("generation"),
        clock: Digest32::of_bytes(b"cart.atomic.clock"),
        synthetic_calibration: Digest32::of_bytes(b"cart.atomic.calibration"),
        valid_until_tick: 100,
    };
    let plant = CartSimulatorV1::new(
        CartStateV1 {
            position_q24: super::super::CART_Q24_SCALE / 4,
            velocity_q24: super::super::CART_Q24_SCALE / 8,
        },
        profile,
    )
    .expect("plant");
    let mut controller = CartControllerV1::new(profile);
    let command = controller
        .command(&plant.observe(), /*now_tick*/ 0, mode)
        .expect("actual controller command");
    (plant, command)
}

#[test]
fn terminal_digest_failure_leaves_all_plant_state_unchanged() {
    for mode in [CartControlMode::TrackOrigin, CartControlMode::EmergencyBrake] {
        let (mut plant, command) = fixture(mode);
        let before = (plant.observe(), plant.profile, plant.stop_latched);
        let mut encoded = None;
        let result = advance_with_encoder(&mut plant, command, |terminal| {
            encoded = Some(terminal);
            Err(CartError::NativeBoundary)
        });
        assert_eq!(result, Err(CartError::NativeBoundary));
        assert_eq!(
            encoded.map(|sample| sample.tick),
            Some(before.0.tick + 1),
        );
        assert_eq!(
            (plant.observe(), plant.profile, plant.stop_latched),
            before,
        );
        let (terminal, digest) =
            advance_with_digest(&mut plant, command).expect("retry before any commit");
        assert_eq!(terminal, plant.observe());
        assert_eq!(terminal.tick, before.0.tick + 1);
        assert_eq!(digest, observation_digest(terminal).expect("terminal digest"));
        assert_eq!(plant.stop_latched, mode == CartControlMode::EmergencyBrake);
    }
}
