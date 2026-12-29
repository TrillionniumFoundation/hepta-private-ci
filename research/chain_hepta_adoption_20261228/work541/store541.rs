//! Replay standalone FP01 segment files with the normal Chain CellStore API.
use std::{env, error::Error, fs, path::Path, time::{Duration, Instant}};
use trnm_data_availability::cell::{
    digest_hex, CellCacheConfigV4, CellContextV1, CellStoreV1,
};

fn hash(s: &str) -> Result<[u8;32], Box<dyn Error>> {
    if !s.is_ascii() || s.len()!=64 { return Err("invalid descriptor".into()); }
    let mut d=[0_u8;32];
    for (i,v) in d.iter_mut().enumerate() {
        *v=u8::from_str_radix(&s[i*2..i*2+2],16)?;
    }
    Ok(d)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String>=env::args().collect();
    if args.len()!=5 {return Err("expected mode database index directory".into());}
    let path=Path::new(&args[2]);
    let directory=Path::new(&args[4]);
    let text=fs::read_to_string(&args[3])?;
    let mut input=text.lines();
    let store=match args[1].as_str() {
        "add"=>CellStoreV1::open(path,CellCacheConfigV4 {
            max_database_bytes:64<<20,max_logical_bytes:32<<20,
            max_chunk_rows:512,max_manifest_rows:64,
        })?,
        "read"=>CellStoreV1::open_read_only(path)?,
        _=>return Err("unknown mode".into())
    };
    let head: Vec<_>=input.next().ok_or("descriptor")?.split_whitespace().collect();
    if head.len()!=5 {return Err("labels".into());}
    let ctx=CellContextV1{family:"fp01-hcsn".into(),base:hash(head[0])?,
        parent:hash(head[1])?,tokenizer:hash(head[2])?,layout:hash(head[3])?,
        runtime:hash(head[4])?};
    let mut n=0_usize;
    for line in input {
        let fields: Vec<_>=line.split_whitespace().collect();
        if fields.len()!=4 {return Err("file descriptor".into());}
        let ordinal:usize=fields[0].parse()?;
        let size:u64=fields[1].parse()?;
        let expected=hash(fields[2])?;
        let dest=directory.join(format!("piece{ordinal}"));
        let m=if args[1]=="add" {
            store.pack_file(&dest,ctx.clone(),16384)?
        } else {
            let key=hash(fields[3])?;
            let manifest=store.manifest(key)?.ok_or("absent")?;
            if manifest.id()!=key {return Err("reference".into());}
            manifest
        };
        if m.context()!=&ctx || m.payload_sha256()!=expected || m.size()!=size || m.chunk_bytes()!=16384 {
            return Err("context or bytes".into());
        }
        if args[1]=="read" {
            store.materialize_until(&m,&dest,Instant::now()+Duration::from_secs(15))?;
        }
        println!("{} {} {} {} {}",ordinal,digest_hex(m.id()),m.size(),m.chunks().len(),m.encode().len());
        n+=1;
    }
    let u=store.cache_usage()?;
    println!("total {} {} {} {}",n,u.manifest_rows,u.chunk_rows,u.logical_bytes);
    Ok(())
}
