//! Pure worker entrypoint: parse one bounded request before any local native call.

use std::io::Read;
use std::io::Write;

use codex_hepta_neuron::GaussianPairwiseLocalPurposeV1;
use codex_hepta_neuron::GaussianPairwiseRequestV1;
use rustix::process::Resource;
use rustix::process::Rlimit;

/// Called only by the explicit Gaussian CLI profile before Agentd/owner setup.
/// Resource failure or a native trap never publishes a partial stdout frame.
pub fn run_gaussian_pairwise_worker_stdio_v1(
    purpose: GaussianPairwiseLocalPurposeV1,
) -> anyhow::Result<()> {
    for (resource, soft, hard) in [
        (Resource::As, 512 * 1024 * 1024, 512 * 1024 * 1024),
        (Resource::Cpu, 5, 6),
        (Resource::Core, 0, 0),
        (Resource::Nofile, 64, 64),
        (Resource::Fsize, 1024 * 1024, 1024 * 1024),
    ] {
        rustix::process::setrlimit(
            resource,
            Rlimit {
                current: Some(soft),
                maximum: Some(hard),
            },
        )?;
    }
    let mut bytes = Vec::new();
    std::io::stdin()
        .lock()
        .take((GaussianPairwiseRequestV1::MAX_TRANSPORT_BYTES + 1) as u64)
        .read_to_end(&mut bytes)?;
    let request = GaussianPairwiseRequestV1::decode_transport(&bytes)?;
    let frame = request.execute_local_native(purpose).result?;
    let mut output = std::io::stdout().lock();
    output.write_all(frame.as_bytes())?;
    output.flush()?;
    Ok(())
}
