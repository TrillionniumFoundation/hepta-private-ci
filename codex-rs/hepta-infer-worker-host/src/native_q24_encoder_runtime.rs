//! Actual Linux process image pin plus a distinct numerical encoder profile.
//! Reuses the existing bounded /proc/self/exe inspection, not its Reader law.
use codex_hepta_agentd::native_q24_encoder_law_v1;
use codex_hepta_types::Digest32;
use crate::{SequenceReaderRuntimeV1, SequenceRuntimeErrorV1};

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeQ24EncoderRuntimeV1 {
    executable_digest: Digest32,
    runtime_digest: Digest32,
    device_profile_digest: Digest32,
}
impl NativeQ24EncoderRuntimeV1 {
    pub fn bootstrap(selected_executable_digest: Digest32) -> Result<Self, SequenceRuntimeErrorV1> {
        // Original bootstrap verifies the actual immutable process image and
        // explicitly rejects unsupported hosts. No source-only fallback.
        let inspected = SequenceReaderRuntimeV1::bootstrap(selected_executable_digest)?;
        let target = format!("{}:{}:{}", std::env::consts::OS, std::env::consts::ARCH, usize::BITS);
        let device_profile_digest = Digest32::of_parts(&[
            b"hepta.native-q24.scalar-cpu.v1\0", target.as_bytes(),
        ]);
        let source = Digest32::of_parts(&[
            b"hepta.native-q24.encoder-sources.v1\0",
            Digest32::of_bytes(include_bytes!("native_q24_encoder.rs")).as_array(),
            Digest32::of_bytes(include_bytes!("native_q24_encoder_plan.rs")).as_array(),
            Digest32::of_bytes(include_bytes!("native_q24_encoder_kernel.rs")).as_array(),
            Digest32::of_bytes(include_bytes!("native_q24_encoder_backend.rs")).as_array(),
            Digest32::of_bytes(include_bytes!("native_q24_encoder_source.rs")).as_array(),
            Digest32::of_bytes(include_bytes!("native_q24_encoder_runtime.rs")).as_array(),
        ]);
        let runtime_digest = Digest32::of_parts(&[
            b"hepta.native-q24.encoder-runtime.v1\0", inspected.executable_digest().as_array(),
            source.as_array(), device_profile_digest.as_array(), native_q24_encoder_law_v1().as_array(),
            b"base_then_adapter;complete_native_bytes;declared_right_zero_pad;no_gpu;no_tokenizer",
        ]);
        Ok(Self { executable_digest: inspected.executable_digest(), runtime_digest, device_profile_digest })
    }
    pub fn executable_digest(&self) -> Digest32 { self.executable_digest }
    pub fn runtime_digest(&self) -> Digest32 { self.runtime_digest }
    pub fn device_profile_digest(&self) -> Digest32 { self.device_profile_digest }
}
