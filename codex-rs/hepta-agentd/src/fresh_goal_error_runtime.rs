//! Actual executable bytes for this Rust CPU readout attempt. The external
//! frozen Python/Qwen basis keeps its own separately bounded runtime identity.
use super::*;
use std::io::Read;
pub(super) fn capture() -> Result<Vec<u8>> {
    use sha2::{Digest,Sha256};
    let started=std::time::Instant::now();let path=std::env::current_exe()?;
    // On Linux this FD follows the kernel's executing inode, even when its
    // declared path was renamed/replaced. Other platforms only observe a file.
    #[cfg(target_os="linux")]
    let mut file=std::fs::File::open("/proc/self/exe")?;
    #[cfg(not(target_os="linux"))]
    let mut file=std::fs::File::open(&path)?;
    let before=file.metadata()?;
    if !before.is_file() || before.len()==0 || before.len()>2*1024*1024*1024 {return Err("bounded actual native training executable required".into());}
    let mut hash=Sha256::new();let mut buffer=[0_u8;64*1024];let mut read=0_u64;
    loop {let n=file.read(&mut buffer)?;if n==0 {break;}read+=n as u64;if read>before.len() {return Err("native executable grew during capture".into());}hash.update(&buffer[..n]);}
    let after=file.metadata()?;
    if read!=before.len() || before.len()!=after.len() || before.modified()?!=after.modified()? {return Err("native executable changed during readout provenance capture".into());}
    let device=serde_json::json!({"schema":"hepta.actual-native-readout-logical-device.v1","operating_system":std::env::consts::OS,"architecture":std::env::consts::ARCH,
        "arithmetic":"Rust scalar f64; CPU; no accelerated readout training backend","physical_cpu_serial_pinned":false});
    #[cfg(unix)]
    let opened_identity={use std::os::unix::fs::MetadataExt;serde_json::json!({"device":before.dev(),"inode":before.ino(),"bytes":before.len()})};
    #[cfg(not(unix))]
    let opened_identity=serde_json::json!({"bytes":before.len()});
    Ok(serde_json::to_vec(&serde_json::json!({"schema":"hepta.actual-native-readout-runtime.v1","declared_executable_path":path,"executable_bytes":read,
        "identity_source":if cfg!(target_os="linux") {"kernel /proc/self/exe opened FD"} else {"observed path file; running image binding is not established"},
        "running_image_file_bound":cfg!(target_os="linux"),"opened_file_identity":opened_identity,
        "executable_sha256":Digest32::from_array(hash.finalize().into()).to_string(),"process_id":std::process::id(),"logical_device":device,
        "device_profile_sha256":Digest32::of_bytes(&serde_json::to_vec(&device)?).to_string(),"capture_elapsed_nanos":started.elapsed().as_nanos(),
        "external_pretrained_encoder_runtime":"separately bound by complete frozen feature basis and source receipts","all_dynamic_libraries_pinned":false}))?)
}
