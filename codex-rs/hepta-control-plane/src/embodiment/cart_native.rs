//! Typed owner integration for the HIA cart kernel.
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::super::io::EmbodimentIoError;
use super::super::io::TypedActuatorDispatchV1;
use super::CartCommandV1;
use super::CartControlMode;
use super::CartControllerV1;
use super::CartError;
use super::CartSensorProfileV1;
use super::CartSimulatorV1;
use super::CartStateV1;
use super::SyntheticCartObservationV1;
use super::SyntheticCartPlant;

#[path = "cart_native_transport.rs"]
mod transport;
use transport::Operation;
use transport::Packet;
use transport::Reply;

pub(super) fn validate_state(state: CartStateV1) -> Result<(), CartError> {
    let mut packet = Packet::new(Operation::ValidateState);
    packet.state(state);
    packet.invoke()?.cart_result()
}

pub(super) fn new_plant(state: CartStateV1, profile: CartSensorProfileV1) -> Result<(), CartError> {
    let mut packet = Packet::new(Operation::NewPlant);
    packet.state(state);
    packet.profile(profile);
    packet.invoke()?.cart_result()
}

pub(super) fn profile_digest(profile: CartSensorProfileV1) -> Result<Digest32, CartError> {
    let mut packet = Packet::new(Operation::ProfileDigest);
    packet.profile(profile);
    Ok(packet.invoke()?.digest())
}

pub(super) fn observation_digest(
    sample: SyntheticCartObservationV1,
) -> Result<Digest32, CartError> {
    let mut packet = Packet::new(Operation::ObservationDigest);
    packet.sample(sample);
    Ok(packet.invoke()?.digest())
}

pub(super) fn command_digest(command: CartCommandV1) -> Result<Digest32, CartError> {
    let mut packet = Packet::new(Operation::CommandDigest);
    packet.command_payload(command);
    Ok(packet.invoke()?.digest())
}

fn bind_command(
    profile: CartSensorProfileV1,
    sample: SyntheticCartObservationV1,
    reply: &Reply,
) -> Result<CartCommandV1, CartError> {
    let mut command = CartCommandV1 {
        generation: sample.generation,
        observed_tick: sample.tick,
        profile_digest: profile_digest(profile)?,
        observation_digest: observation_digest(sample)?,
        mode: reply.mode(),
        acceleration_q24: i64::from_le_bytes(reply.values[0].to_le_bytes()),
        saturated: reply.values[2] == 1,
        binding_digest: Digest32::ZERO,
    };
    command.binding_digest = command_digest(command)?;
    Ok(command)
}

pub(super) fn command(
    controller: &mut CartControllerV1,
    sample: &SyntheticCartObservationV1,
    now_tick: u64,
    mode: CartControlMode,
) -> Result<CartCommandV1, CartError> {
    let mut packet = Packet::new(Operation::Command);
    packet.profile(controller.profile);
    packet.sample(*sample);
    packet.word(
        /*offset*/ 208,
        u64::from(controller.last_tick.is_some()),
    );
    packet.word(
        /*offset*/ 216,
        controller.last_tick.unwrap_or_default(),
    );
    packet.word(
        /*offset*/ 224,
        u64::from(controller.last_now.is_some()),
    );
    packet.word(/*offset*/ 232, controller.last_now.unwrap_or_default());
    packet.word(/*offset*/ 240, u64::from(controller.stopped));
    packet.word(/*offset*/ 248, now_tick);
    packet.word(/*offset*/ 256, u64::from(mode.digest_tag()));
    let reply = packet.invoke()?;
    reply.cart_result()?;
    let command = bind_command(controller.profile, *sample, &reply)?;
    controller.stopped = reply.values[3] == 1;
    controller.last_tick = Some(sample.tick);
    controller.last_now = Some(now_tick);
    Ok(command)
}

fn plan_advance(
    plant: &CartSimulatorV1,
    command: CartCommandV1,
) -> Result<PlannedAdvance, CartError> {
    let observation = plant.observe();
    let mut packet = Packet::new(Operation::Advance);
    packet.state(plant.state);
    packet.profile(plant.profile);
    packet.word(/*offset*/ 264, plant.tick);
    packet.word(/*offset*/ 272, u64::from(plant.stop_latched));
    packet.command_payload(command);
    packet.digest(/*offset*/ 384, command.binding_digest);
    packet.digest(/*offset*/ 416, profile_digest(plant.profile)?);
    packet.digest(/*offset*/ 448, observation_digest(observation)?);
    packet.digest(/*offset*/ 480, command_digest(command)?);
    let reply = packet.invoke()?;
    reply.cart_result()?;
    Ok(PlannedAdvance {
        observation: SyntheticCartObservationV1 {
            state: CartStateV1 {
                position_q24: i64::from_le_bytes(reply.values[0].to_le_bytes()),
                velocity_q24: i64::from_le_bytes(reply.values[1].to_le_bytes()),
            },
            tick: reply.values[2],
            generation: plant.profile.generation,
            clock: plant.profile.clock,
            synthetic_calibration: plant.profile.synthetic_calibration,
        },
        stop_latched: reply.values[3] == 1,
    })
}

struct PlannedAdvance {
    observation: SyntheticCartObservationV1,
    stop_latched: bool,
}

impl PlannedAdvance {
    fn commit(self, plant: &mut CartSimulatorV1) -> SyntheticCartObservationV1 {
        plant.state = self.observation.state;
        plant.tick = self.observation.tick;
        plant.stop_latched = self.stop_latched;
        self.observation
    }
}

pub(super) fn advance(
    plant: &mut CartSimulatorV1,
    command: CartCommandV1,
) -> Result<SyntheticCartObservationV1, CartError> {
    Ok(plan_advance(plant, command)?.commit(plant))
}

fn advance_with_encoder(
    plant: &mut CartSimulatorV1,
    command: CartCommandV1,
    encode: impl FnOnce(SyntheticCartObservationV1) -> Result<Digest32, CartError>,
) -> Result<(SyntheticCartObservationV1, Digest32), CartError> {
    let planned = plan_advance(plant, command)?;
    let terminal_digest = encode(planned.observation)?;
    Ok((planned.commit(plant), terminal_digest))
}

pub(crate) fn advance_with_digest(
    plant: &mut CartSimulatorV1,
    command: CartCommandV1,
) -> Result<(SyntheticCartObservationV1, Digest32), CartError> {
    advance_with_encoder(plant, command, observation_digest)
}

pub(super) fn emergency_brake(
    plant: &mut CartSimulatorV1,
) -> Result<SyntheticCartObservationV1, CartError> {
    let mut packet = Packet::new(Operation::Emergency);
    packet.state(plant.state);
    let reply = packet.invoke()?;
    let command = bind_command(plant.profile, plant.observe(), &reply)?;
    advance(plant, command)
}

pub(crate) fn admit_io(
    sensor_id: &StableId,
    actuator_id: &StableId,
    profile: CartSensorProfileV1,
    sample: SyntheticCartObservationV1,
) -> Result<(), EmbodimentIoError> {
    let mut packet = Packet::new(Operation::NewIo);
    packet.profile_identity(profile);
    packet.sample_identity(sample);
    packet.id(
        /*length_offset*/ 512, /*data_offset*/ 544, sensor_id,
    )?;
    packet.id(
        /*length_offset*/ 520,
        /*data_offset*/ 672,
        actuator_id,
    )?;
    match packet.invoke()?.status {
        0 => Ok(()),
        9 => Err(EmbodimentIoError::SensorIdentityMismatch),
        _ => Err(CartError::NativeBoundary.into()),
    }
}

pub(crate) fn read_sensor(
    profile: CartSensorProfileV1,
    sample: SyntheticCartObservationV1,
    now_tick: u64,
) -> Result<Digest32, EmbodimentIoError> {
    let mut packet = Packet::new(Operation::ReadSensor);
    packet.word(/*offset*/ 104, profile.valid_until_tick);
    packet.word(/*offset*/ 128, sample.tick);
    packet.word(/*offset*/ 248, now_tick);
    packet.invoke()?.cart_result()?;
    observation_digest(sample).map_err(Into::into)
}

pub(crate) fn admit_dispatch(
    actuator_id: &StableId,
    dispatch: &TypedActuatorDispatchV1,
) -> Result<(), EmbodimentIoError> {
    let mut packet = Packet::new(Operation::DispatchIo);
    packet.id(
        /*length_offset*/ 520,
        /*data_offset*/ 672,
        actuator_id,
    )?;
    packet.id(
        /*length_offset*/ 528,
        /*data_offset*/ 800,
        &dispatch.actuator_id,
    )?;
    packet.word(
        /*offset*/ 536,
        u64::from(dispatch.authority.flags().wire_mask()),
    );
    match packet.invoke()?.status {
        0 => Ok(()),
        10 => Err(EmbodimentIoError::AuthorityNotDenied),
        11 => Err(EmbodimentIoError::ActuatorIdentityMismatch),
        _ => Err(CartError::NativeBoundary.into()),
    }
}

#[cfg(test)]
#[path = "cart_native_tests.rs"]
mod tests;
