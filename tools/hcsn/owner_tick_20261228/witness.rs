//! Single-writer, local research witness. External test parent pins the entire snapshot.
use super::*;
use std::{cell::RefCell,rc::Rc,path::PathBuf};
#[derive(Clone)]
pub struct Frame {
    pub values: Vec<f32>,
    pub forecast: [i64;8],
    pub prefix: Digest32,
}
pub struct Store {
    pub directory:PathBuf,
    pub identity:Digest32,
    pub current:Option<JournalAnchor>,
    pub frozen:Frame,
    pub prepared:Option<Frame>,
    pub calls:u64,
    pub interrupt:bool,
}
pub type Shared=Rc<RefCell<Store>>;
#[derive(Clone)]
pub struct Witness(pub Shared);

impl Store {
    fn bytes(&self,next:JournalAnchor,frame:&Frame)->Vec<u8>{
        let mut v=b"HCSNFR01".to_vec();
        v.extend(self.identity.as_array());
        v.extend(next.sequence.to_le_bytes());
        v.extend(next.checkpoint_digest.as_array());
        v.extend(frame.prefix.as_array());
        for z in frame.forecast {v.extend(z.to_le_bytes());}
        for z in &frame.values {v.extend(z.to_le_bytes());}
        v.extend(*Digest32::of_bytes(&v).as_array());
        v
    }

    pub fn reopen(&mut self,seq:u64,pin:&str,prefix:Digest32)->Result<(),Box<dyn Error>>{
        let v=fs::read(self.directory.join(format!("{seq}.frame")))?;
        let end=176+self.frozen.values.len()*4;
        if v.len()!=end+32 || format!("{}",Digest32::of_bytes(&v))!=pin
            || &v[..8]!=b"HCSNFR01" || &v[8..40]!=self.identity.as_array()
            || v[40..48]!=seq.to_le_bytes() || &v[80..112]!=prefix.as_array()
            || &v[end..]!=Digest32::of_bytes(&v[..end]).as_array(){
            return Err("mismatched snapshot".into());
        }
        let mut forecast=[0;8];
        for (y,b) in forecast.iter_mut().zip(v[112..176].chunks_exact(8)){
            *y=i64::from_le_bytes(b.try_into()?);
            if !(-8*Q..=8*Q).contains(y){ return Err("bad forecast".into()); }
        }
        let values:Vec<_>=v[176..end].chunks_exact(4).map(|z|f32::from_le_bytes(z.try_into().unwrap())).collect();
        if !values.iter().all(|x|(0.0..=1.0).contains(x)){return Err("bad neuron state".into());}
        self.current=Some(JournalAnchor{sequence:seq,checkpoint_digest:Digest32::from_array(v[48..80].try_into()?)});
        self.frozen=Frame{values,forecast,prefix};
        Ok(())
    }
}
impl AnchorWitnessStore for Witness {
    fn current(&self)->Result<Option<JournalAnchor>,WitnessStoreError>{Ok(self.0.borrow().current)}
    fn compare_and_swap(&mut self,expected:Option<JournalAnchor>,next:JournalAnchor)->Result<(),WitnessStoreError>{
        let mut s=self.0.borrow_mut();
        if s.current!=expected || next.sequence!=expected.map_or(1,|a|a.sequence+1){
            return Err(WitnessStoreError::Conflict);
        }
        if s.interrupt {
            s.interrupt=false;
            return Err(WitnessStoreError::Unavailable);
        }
        let f=s.prepared.as_ref().ok_or(WitnessStoreError::Unavailable)?;
        let bytes=s.bytes(next,f);
        let path=s.directory.join(format!("{}.frame",next.sequence));
        let staging=path.with_extension(format!("tmp.{}",std::process::id()));
        let mut writer=File::create_new(&staging)?;
        writer.write_all(&bytes)?;
        writer.sync_all()?;
        drop(writer);
        let published=fs::hard_link(&staging,&path);
        fs::remove_file(&staging)?;
        if let Err(error)=published {
            if error.kind()!=std::io::ErrorKind::AlreadyExists || fs::read(path)?!=bytes {
                return Err(WitnessStoreError::Conflict);
            }
        }
        File::open(&s.directory)?.sync_all()?;
        s.frozen=s.prepared.take().unwrap();
        s.current=Some(next);
        Ok(())
    }
}
