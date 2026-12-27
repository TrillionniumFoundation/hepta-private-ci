//! Original bodies and exact F64 words. Digests do not authenticate producers.
use crate::research_contract::{ArtifactRef,ResearchRequest};
use crate::request_decode::{Cursor,WireError};
use codex_hepta_types::{Digest32,Digest32Builder};
use std::{collections::BTreeMap,fs::{self,File,OpenOptions},io::{Read,Write},path::{Path,PathBuf}};
use std::os::unix::fs::{MetadataExt,OpenOptionsExt};
pub const MAX_INPUT_BYTES:u64=512*1024*1024;
pub const LEAF_TAG:&[u8]=b"hepta.ndu.retained-leaves.v1\0";
fn invalid(s:&str)->std::io::Error{std::io::Error::other(s)}
fn token(m:&fs::Metadata)->(u64,u64,u64,i64,i64,i64,i64){(m.dev(),m.ino(),m.len(),m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec())}
pub fn nonsymlink_absolute(path:&Path)->std::io::Result<()>{
    if !path.is_absolute()||path.components().any(|c|matches!(c,std::path::Component::ParentDir|std::path::Component::CurDir)){return Err(invalid("absolute canonical component path required"));}
    for p in path.ancestors(){if fs::symlink_metadata(p)?.file_type().is_symlink(){return Err(invalid("symlink path"));}}Ok(())
}
pub fn read_file(path:&Path,cap:u64)->std::io::Result<Vec<u8>>{
    nonsymlink_absolute(path)?;
    let mut f=OpenOptions::new().read(true).custom_flags(libc::O_NOFOLLOW).open(path)?;let before=f.metadata()?;
    if !before.is_file()||before.nlink()!=1||before.len()>cap{return Err(invalid("bounded single-link regular input"));}
    let mut raw=Vec::with_capacity(usize::try_from(before.len()).map_err(|_|invalid("size"))?);
    Read::by_ref(&mut f).take(cap.saturating_add(1)).read_to_end(&mut raw)?;let after=f.metadata()?;
    if token(&before)!=token(&after)||raw.len() as u64!=before.len(){return Err(invalid("input changed during read"));}Ok(raw)
}
pub fn hash_file(path:&Path,cap:u64)->std::io::Result<ArtifactRef>{
    nonsymlink_absolute(path)?;
    let mut f=OpenOptions::new().read(true).custom_flags(libc::O_NOFOLLOW).open(path)?;let before=f.metadata()?;
    if !before.is_file()||before.nlink()!=1||before.len()>cap{return Err(invalid("bounded single-link regular output"));}
    let mut h=Digest32Builder::default();let mut n=0u64;let mut block=[0u8;65_536];
    loop{let k=f.read(&mut block)?;if k==0{break;}n+=k as u64;if n>cap{return Err(invalid("hash cap"));}h.update(&block[..k]);}
    if token(&before)!=token(&f.metadata()?)||n!=before.len(){return Err(invalid("file changed while hashing"));}
    Ok(ArtifactRef{bytes:n,digest:h.finish()})
}
pub fn write_new(path:&Path,raw:&[u8])->std::io::Result<()>{
    let parent=path.parent().ok_or_else(||invalid("output parent"))?;nonsymlink_absolute(parent)?;
    let mut f=OpenOptions::new().write(true).create_new(true).mode(0o600).custom_flags(libc::O_NOFOLLOW).open(path)?;
    f.write_all(raw)?;f.sync_all()?;drop(f);File::open(parent)?.sync_all()?;
    if read_file(path,raw.len() as u64)?!=raw{return Err(invalid("new original readback"));}Ok(())
}
pub fn relative(root:&Path,name:&str)->std::io::Result<PathBuf>{
    if name.is_empty()||name.len()>240||!name.bytes().all(|b|b.is_ascii_alphanumeric()||b"._-/".contains(&b))
        ||name.split('/').any(|x|x.is_empty()||x=="."||x=="..")||name.starts_with('/'){
        return Err(invalid("canonical bounded relative artifact name"));}Ok(root.join(name))
}
#[derive(Clone)]
pub struct Cas{root:PathBuf}
impl Cas{
    pub fn new(root:PathBuf)->std::io::Result<Self>{nonsymlink_absolute(&root)?;if !root.is_dir(){return Err(invalid("CAS directory"));}Ok(Self{root})}
    pub fn read(&self,a:ArtifactRef)->std::io::Result<Vec<u8>>{
        a.validate(64<<20).map_err(|_|invalid("artifact descriptor"))?;let raw=self.payload(a.digest,a.bytes)?;
        if raw.len() as u64!=a.bytes{return Err(invalid("artifact length differs"));}Ok(raw)
    }
    pub fn payload(&self,digest:Digest32,cap:u64)->std::io::Result<Vec<u8>>{
        let raw=read_file(&self.root.join(format!("{digest}.blob")),cap)?;
        if Digest32::of_bytes(&raw)!=digest{return Err(invalid("original body SHA differs"));}Ok(raw)
    }
}
#[derive(Clone,Debug)]
pub struct BodySummary{pub tensor_words:u64,pub unique_artifacts:usize,pub bytes:u64,pub leaf_words:u64,pub frozen_leaf_source:Digest32}
pub fn paths()->Vec<Vec<(u8,u8)>>{
    let branch=[(1,0),(1,1),(2,0),(2,1)];let mut v=vec![vec![]];for b in branch{v.push(vec![b]);}
    for b in branch{for d in branch{v.push(vec![b,d]);}}v
}
pub fn leaves(raw:&[u8],batch:u8)->Result<(u64,Digest32),WireError>{
    if raw.len()>4096{return Err(WireError("retained leaf record cap"));}
    let mut c=Cursor::new(raw);c.literal(LEAF_TAG)?;
    if c.u8()?!=batch||c.u8()?!=21||c.u8()?!=1{return Err(WireError("fixed 21-node fresh-anchor extension"));}
    let origin=c.digest()?;if origin.is_zero(){return Err(WireError("retained original origin"));}let mut words=0u64;
    for p in paths(){if usize::from(c.u8()?)!=p.len(){return Err(WireError("leaf path depth"));}
        for(a,s)in p{if c.u8()?!=a||c.u8()?!=s{return Err(WireError("leaf path order"));}}
        for role in 0..2{for _ in 0..batch{let x=f64::from_le_bytes(c.take(8)?.try_into().map_err(|_|WireError("leaf word"))?);
            if !x.is_finite()||(role==0&&!(0.0..=1.0).contains(&x))||(role==1&&x<=0.){return Err(WireError("gross domain or positive moment"));}words+=1;}}
    }c.end()?;Ok((words,origin))
}
pub fn resolve_request(cas:&Cas,r:&ResearchRequest)->std::io::Result<(BTreeMap<Digest32,Vec<u8>>,BodySummary)>{
    let mut body=BTreeMap::new();let mut bytes=0u64;let mut words=0u64;
    let mut add=|a:ArtifactRef|->std::io::Result<()>{
        if let Some(raw)=body.get(&a.digest){if Vec::<u8>::len(raw) as u64!=a.bytes{return Err(invalid("alias length mismatch"));}return Ok(());}
        bytes=bytes.checked_add(a.bytes).ok_or_else(||invalid("input sum overflow"))?;if bytes>MAX_INPUT_BYTES{return Err(invalid("input aggregate cap"));}
        body.insert(a.digest,cas.read(a)?);Ok(())};
    for p in &r.parameters{add(p.tensor.artifact)?;}
    for t in [&r.embedding,&r.missing,&r.kernel_weight,&r.kernel_bias,&r.qualification_initial_fee]{add(t.artifact)?;}
    for row in &r.visible_packets{for a in row{add(*a)?;}}add(r.retained_leaf_diagnostic)?;
    for t in r.parameters.iter().map(|p|&p.tensor).chain([&r.embedding,&r.missing,&r.kernel_weight,&r.kernel_bias,&r.qualification_initial_fee]){
        let raw=&body[&t.artifact.digest];if raw.len()%8!=0{return Err(invalid("complete F64 body words"));}
        for chunk in raw.chunks_exact(8){let x=f64::from_le_bytes(chunk.try_into().map_err(|_|invalid("F64 word"))?);
            if !x.is_finite(){return Err(invalid("nonfinite actual F64 word"));}words+=1;}}
    let(leaf_words,frozen_leaf_source)=leaves(&body[&r.retained_leaf_diagnostic.digest],r.batch).map_err(|e|invalid(e.0))?;
    let summary=BodySummary{tensor_words:words,unique_artifacts:body.len(),bytes,leaf_words,frozen_leaf_source};Ok((body,summary))
}
