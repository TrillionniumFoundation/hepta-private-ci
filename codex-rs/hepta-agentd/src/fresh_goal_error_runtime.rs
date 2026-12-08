//! Actual executable bytes for this Rust CPU readout attempt. The external
//! frozen Python/Qwen basis keeps its own separately bounded runtime identity.
use super::*;
use std::io::Read;
use std::fs::{File,Metadata};
use std::time::Instant;

struct OpenedImage {
    file:File,metadata:Metadata,digest:Digest32,
}
impl OpenedImage {
    fn capture(mut file:File) -> Result<Self> {
        use sha2::{Digest,Sha256};
        let before=file.metadata()?;
        if !before.is_file() || before.len()==0 || before.len()>2*1024*1024*1024 {return Err("bounded actual native training executable required".into());}
        let mut hash=Sha256::new();let mut buffer=[0_u8;64*1024];let mut read=0_u64;
        loop {let n=file.read(&mut buffer)?;if n==0 {break;}read+=n as u64;if read>before.len() {return Err("native executable grew during capture".into());}hash.update(&buffer[..n]);}
        if read!=before.len() {return Err("native executable size changed during capture".into());}
        let image=Self {file,metadata:before,digest:Digest32::from_array(hash.finalize().into())};
        image.require_unchanged()?;Ok(image)
    }
    fn require_unchanged(&self) -> Result<()> {
        let after=self.file.metadata()?;
        if !after.is_file() || self.metadata.len()!=after.len() || self.metadata.modified()?!=after.modified()? {
            return Err("original opened native executable changed after capture".into());
        }
        #[cfg(unix)] {
            use std::os::unix::fs::MetadataExt;
            if (self.metadata.dev(),self.metadata.ino(),self.metadata.ctime(),self.metadata.ctime_nsec())
                !=(after.dev(),after.ino(),after.ctime(),after.ctime_nsec()) {
                return Err("original opened native executable identity changed".into());
            }
        }
        Ok(())
    }
}

/// Actual same-process preparation, performed before a new Dataset signature.
/// The complete original image FD remains owned through the training attempt.
/// This object confers no source, Dataset, numerical or model authority.
pub(crate) struct PreparedFreshGoalErrorRuntimeV1 {
    image:OpenedImage,pid:u32,bytes:Vec<u8>,started:Instant,elapsed_nanos:u128,
}
impl PreparedFreshGoalErrorRuntimeV1 {
    pub(crate) fn capture() -> Result<Self> {
    let started=Instant::now();let path=std::env::current_exe()?;
    // On Linux this FD follows the kernel's executing inode, even when its
    // declared path was renamed/replaced. Other platforms only observe a file.
    #[cfg(target_os="linux")]
    let file=File::open("/proc/self/exe")?;
    #[cfg(not(target_os="linux"))]
    let file=File::open(&path)?;
    let image=OpenedImage::capture(file)?;let before=&image.metadata;let pid=std::process::id();
    let device=serde_json::json!({"schema":"hepta.actual-native-readout-logical-device.v1","operating_system":std::env::consts::OS,"architecture":std::env::consts::ARCH,
        "arithmetic":"Rust scalar f64; CPU; no accelerated readout training backend","physical_cpu_serial_pinned":false});
    #[cfg(unix)]
    let opened_identity={use std::os::unix::fs::MetadataExt;serde_json::json!({"device":before.dev(),"inode":before.ino(),"bytes":before.len()})};
    #[cfg(not(unix))]
    let opened_identity=serde_json::json!({"bytes":before.len()});
    let elapsed_nanos=started.elapsed().as_nanos();
    let bytes=serde_json::to_vec(&serde_json::json!({"schema":"hepta.actual-native-readout-runtime.v1","declared_executable_path":path,"executable_bytes":before.len(),
        "identity_source":if cfg!(target_os="linux") {"kernel /proc/self/exe opened FD"} else {"observed path file; running image binding is not established"},
        "running_image_file_bound":cfg!(target_os="linux"),"opened_file_identity":opened_identity,
        "executable_sha256":image.digest.to_string(),"process_id":pid,"logical_device":device,
        "device_profile_sha256":Digest32::of_bytes(&serde_json::to_vec(&device)?).to_string(),"capture_elapsed_nanos":elapsed_nanos,
        "external_pretrained_encoder_runtime":"separately bound by complete frozen feature basis and source receipts","all_dynamic_libraries_pinned":false}))?;
    let value=Self {image,pid,bytes,started,elapsed_nanos};value.require_same_process()?;Ok(value)
    }
    pub(crate) fn require_same_process(&self) -> Result<()> {
        if std::process::id()!=self.pid {return Err("runtime preparation belongs to another process".into());}
        self.image.require_unchanged()?;
        #[cfg(target_os="linux")] {
            use std::os::unix::fs::MetadataExt;
            let actual=File::open("/proc/self/exe")?.metadata()?;
            if (actual.dev(),actual.ino())!=(self.image.metadata.dev(),self.image.metadata.ino()) {
                return Err("runtime preparation no longer identifies this executing image".into());
            }
        }
        Ok(())
    }
    pub(super) fn bytes(&self) -> &[u8] {&self.bytes}
    /// Original descriptive capture only; it grants no use of this process.
    pub(crate) fn original_receipt_bytes(&self) -> &[u8] {&self.bytes}
    pub(super) fn started(&self) -> Instant {self.started}
    pub(super) fn elapsed_nanos(&self) -> u128 {self.elapsed_nanos}
}

#[cfg(test)]
#[path="fresh_goal_error_runtime_tests.rs"]
mod tests;
