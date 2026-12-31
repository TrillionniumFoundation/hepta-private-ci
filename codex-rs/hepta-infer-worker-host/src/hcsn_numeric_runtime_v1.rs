//! Observed Linux process image for the separate numeric affine provider.
//! Software/target identity is not hardware attestation or execution authority.

use codex_hepta_types::Digest32;

use crate::SequenceReaderRuntimeV1;
use crate::SequenceRuntimeErrorV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnNumeric32RuntimeV1 {
    image: Digest32,
    runtime: Digest32,
    device: Digest32,
}

impl HcsnNumeric32RuntimeV1 {
    /// Reuse the existing bounded /proc/self/exe observation and independent
    /// host-pin comparison only. The old Reader runtime identity is NOT reused
    /// to name this different computation. Non-Linux platforms reject.
    pub fn bootstrap(selected_image: Digest32) -> Result<Self, SequenceRuntimeErrorV1> {
        let observed = SequenceReaderRuntimeV1::bootstrap(selected_image)?;
        let image = observed.executable_digest();
        let target = format!(
            "{}:{}:{}",
            std::env::consts::OS,
            std::env::consts::ARCH,
            usize::BITS
        );
        let device =
            Digest32::of_parts(&[b"hepta.numeric-affine32.scalar-cpu.v1\0", target.as_bytes()]);
        let runtime = Digest32::of_parts(&[
            b"hepta.numeric-affine32.runtime.v1\0", image.as_array(), device.as_array(),
            include_bytes!("hcsn_numeric_runtime_v1.rs"),
            include_bytes!("hcsn_numeric_provider_v1.rs"),
            b"32x32-i64q24-i128;bias-inside-sum;nearest-even;fixed-zero-prediction;no-encoder-execution;no-hcsn-execution",
        ]);
        Ok(Self {
            image,
            runtime,
            device,
        })
    }
    pub fn executable_digest(&self) -> Digest32 {
        self.image
    }
    pub fn runtime_digest(&self) -> Digest32 {
        self.runtime
    }
    pub fn device_profile_digest(&self) -> Digest32 {
        self.device
    }
}
