//! Real native call-site bridge to the existing control writer. Local historical
//! bytes remain DENY_ALL and never restore a live observation or authorize fit.

use super::control_backend::NativeRunControl;
use codex_hepta_infer_core::durable_control::Error;
use codex_hepta_infer_core::durable_control::material::MAX_TURN_MATERIAL_INPUT_BYTES_V1;
use codex_hepta_infer_core::durable_control::material::MAX_TURN_MATERIAL_MESSAGE_BYTES_V1;
use codex_hepta_infer_core::durable_control::material::MAX_TURN_MATERIAL_TERMINAL_BYTES_V1;
use codex_hepta_infer_core::durable_control::material::NativeTurnObservedMaterialV1;

use super::AppServerModelDriver;
use super::NativeTeacherProfileV1;
use super::Result;

impl AppServerModelDriver {
    pub(super) fn capture_material_before_send(
        &self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        payload: &[u8],
    ) -> Result<()> {
        let Some(owner) = self
            .observation_owner
            .as_ref()
            .filter(|owner| owner.material_enabled())
        else {
            return Ok(());
        };
        let NativeRunControl::Direct(control) = control else {
            return Err("signed execution cannot retain plaintext turn material".into());
        };
        if payload.len() > MAX_TURN_MATERIAL_INPUT_BYTES_V1 {
            return Ok(());
        }
        match control.begin_native_turn_material(
            request_id,
            std::str::from_utf8(payload)?.to_string(),
            owner.teacher_profile().map(NativeTeacherProfileV1::digest),
        ) {
            Ok(_) | Err(Error::CapacityExceeded) => Ok(()),
            // Unknown persistence keeps the original control owner fenced. It
            // is neither an explicit provider rejection nor a replay permit.
            Err(error) => Err(error.into()),
        }
    }

    pub(super) fn capture_material_after_settle(
        &self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
    ) -> Result<()> {
        let Some(owner) = self
            .observation_owner
            .as_ref()
            .filter(|owner| owner.material_enabled())
        else {
            return Ok(());
        };
        let NativeRunControl::Direct(control) = control else {
            return Err("signed execution cannot retain plaintext turn material".into());
        };
        let Some(record) = control.native_turn_material(request_id)? else {
            return Ok(());
        };
        if record.completion.is_some() {
            return Ok(());
        }
        let native = control
            .native_record(request_id)
            .ok_or(Error::RequestNotFound)?;
        if !native
            .observation
            .as_ref()
            .is_some_and(|output| output.terminal_observed)
            && native.pre_dispatch_stop.is_none()
            && native.dispatch_rejection.is_none()
        {
            return Ok(());
        }
        if native.terminal_owner.is_some() && native.observation.is_some() {
            super::terminal_publication::ensure_capture_qualified(native)?;
        }
        // This lookup can return a private value only for a real successful
        // live call. Cold/reconciled outputs close with no observed material.
        let observed = owner.get(request_id)?.filter(|value| {
            value.terminal_payload().len() <= MAX_TURN_MATERIAL_TERMINAL_BYTES_V1
                && value.teacher_answer().is_none_or(|answer| {
                    answer.message_payload().len() <= MAX_TURN_MATERIAL_MESSAGE_BYTES_V1
                })
        });
        let observed = observed
            .as_ref()
            .map(|value| -> Result<_> {
                Ok(NativeTurnObservedMaterialV1 {
                    observation_digest: value.digest(),
                    terminal_json: std::str::from_utf8(value.terminal_payload())?.to_string(),
                    teacher_message_json: value
                        .teacher_answer()
                        .map(|answer| {
                            std::str::from_utf8(answer.message_payload()).map(str::to_string)
                        })
                        .transpose()?,
                })
            })
            .transpose()?;
        control.complete_native_turn_material(request_id, observed).map_err(|error| {
            format!("native terminal or proven pre-effect stop is already durable; optional material persistence failed ({error}); do not repeat the provider")
        })?;
        Ok(())
    }
}
