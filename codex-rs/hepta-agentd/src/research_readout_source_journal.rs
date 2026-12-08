//! Create-only source-session originals in the existing enrolled custody.
//! Archival writes preserve returned facts after expiry; they grant no use.
use super::*;

pub(crate) struct ReadoutSourceSessionJournalV2 {
    file:File,roots:Arc<roots::Roots>,
}
impl ReadoutSourceSessionJournalV2 {
    pub(crate) fn read_original(&self,name:&str,bound:usize) -> Result<Vec<u8>> {
        use std::io::Read;
        use std::os::unix::fs::{MetadataExt,PermissionsExt};
        if !(1..=1024*1024).contains(&bound) || name.contains('/') || name.contains('\\') || !name.ends_with(".json") {
            return Err("bounded exact source-session original name required".into());
        }
        self.roots.current()?;
        let file:File=rustix::fs::openat(&self.file,name,rustix::fs::OFlags::RDONLY|rustix::fs::OFlags::NOFOLLOW|rustix::fs::OFlags::CLOEXEC|rustix::fs::OFlags::NONBLOCK,rustix::fs::Mode::empty())?.into();
        let m=file.metadata()?;
        if !m.is_file() || m.nlink()!=1 || m.permissions().mode() & 0o077!=0 || m.uid()!=self.file.metadata()?.uid() || m.len()>bound as u64 {
            return Err("private complete original source-session record required".into());
        }
        let mut bytes=Vec::new();file.take(bound as u64+1).read_to_end(&mut bytes)?;
        self.roots.current()?;
        if bytes.len()>bound {return Err("source-session original grew beyond bound".into());}Ok(bytes)
    }
    fn write(&self,name:&str,bytes:&[u8]) -> Result<()> {
        self.roots.current()?;files::write_new(&self.file,name,bytes)?;self.roots.current()
    }
    pub(crate) fn prepared(&self,bytes:&[u8]) -> Result<()> {self.write("PREPARED.json",bytes)}
    pub(crate) fn signature(&self,bytes:&[u8]) -> Result<()> {self.write("SIGNED-RETURN.json",bytes)}
    pub(crate) fn grant(&self,index:usize,bytes:&[u8]) -> Result<()> {
        if index>=16 {return Err("bounded original source-session grant index required".into());}
        self.write(&format!("GRANT-{index:02}.json"),bytes)
    }
    pub(crate) fn completion(&self,bytes:&[u8]) -> Result<()> {self.write("ORIGINAL-RETURN.json",bytes)}
    pub(crate) fn predecessor_original(&self,name:&str,bytes:&[u8]) -> Result<()> {
        if bytes.len()>1024*1024 || name.contains('/') || name.contains('\\') || !name.ends_with(".json") {
            return Err("bounded complete predecessor session original required".into());
        }
        self.write(&format!("PREDECESSOR-{name}"),bytes)
    }
}

impl ReadoutSourceParentV2<'_, '_> {
    /// Open only this existing exact session. This path never initializes,
    /// repairs, signs, appends a policy or retries a prior operation.
    pub(crate) fn open_session(&self,session:&StableId) -> Result<ReadoutSourceSessionJournalV2> {
        self.current_description()?;
        let name=format!("readout-source-session-{}",Digest32::of_bytes(session.as_str().as_bytes()));
        self.owner.with_owner(|owner| {
            let file=files::open_directory(&owner.namespace._custody,&name)?;
            owner.namespace.roots.current()?;
            Ok(ReadoutSourceSessionJournalV2 {file,roots:owner.namespace.roots.clone()})
        })
    }
    pub(crate) fn reserve_session(&self,session:&StableId) -> Result<ReadoutSourceSessionJournalV2> {
        let observed=self.current_description()?;
        let name=format!("readout-source-session-{}",Digest32::of_bytes(session.as_str().as_bytes()));
        let journal=self.owner.with_owner(|owner| {
            let file=files::create_directory(&owner.namespace._custody,&name)?;
            Ok(ReadoutSourceSessionJournalV2 {file,roots:owner.namespace.roots.clone()})
        })?;
        journal.write("REQUESTED.json",&serde_json::to_vec(&serde_json::json!({"schema":"hepta.readout-source-session-reservation.v2",
            "session_id":session.as_str(),"initial_parent_observation":observed,"status":"PENDING; existing session is never silently reissued"}))?)?;
        Ok(journal)
    }
}
