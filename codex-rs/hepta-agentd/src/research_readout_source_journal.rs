//! Create-only source-session originals in the existing enrolled custody.
//! Archival writes preserve returned facts after expiry; they grant no use.
use super::*;

pub(crate) struct ReadoutSourceSessionJournalV2 {
    file:File,roots:Arc<roots::Roots>,
}
impl ReadoutSourceSessionJournalV2 {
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
}

impl ReadoutSourceParentV2<'_, '_> {
    pub(crate) fn reserve_session(&self,session:&StableId) -> Result<ReadoutSourceSessionJournalV2> {
        let observed=self.current_description()?;
        let name=format!("readout-source-session-{}",Digest32::of_bytes(session.as_str().as_bytes()));
        let file=files::create_directory(&self.owner.namespace._custody,&name)?;
        let journal=ReadoutSourceSessionJournalV2 {file,roots:self.owner.namespace.roots.clone()};
        journal.write("REQUESTED.json",&serde_json::to_vec(&serde_json::json!({"schema":"hepta.readout-source-session-reservation.v2",
            "session_id":session.as_str(),"initial_parent_observation":observed,"status":"PENDING; existing session is never silently reissued"}))?)?;
        Ok(journal)
    }
}
