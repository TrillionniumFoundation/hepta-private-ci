//! Local FP01 versions over Chain's production-format version interfaces.
use std::{env, error::Error, fs, io::Write, path::Path, time::{Duration, Instant}};
use trnm_data_availability::cell::*;
type R<T>=Result<T,Box<dyn Error>>;
fn hash(s: &str) -> Result<[u8;32], Box<dyn Error>> {
    if !s.is_ascii() || s.len()!=64 { return Err("invalid descriptor".into()); }
    let mut d=[0_u8;32];
    for (i,v) in d.iter_mut().enumerate() {
        *v=u8::from_str_radix(&s[i*2..i*2+2],16)?;
    }
    Ok(d)
}


fn file(m:&CellManifestV1, entry:Option<usize>)->CellClosureFileV1 {
    let (path,role,dependencies)=match entry {
        None=>("loader.conf".into(),CellFileRoleV1::Configuration,vec![]),
        Some(0)=>("00-base.f32".into(),CellFileRoleV1::Base,vec![]),
        Some(i)=>(format!("{i:02}.fp01"),CellFileRoleV1::Adapter,vec![(i-1) as u16])
    };
    CellClosureFileV1{path,role,dependencies,manifest:m.id(),payload_bytes:m.size(),payload_sha256:m.payload_sha256()}
}

fn loader(closure_id:[u8;32],context:CellContextV1,selected_generation:u64,
          loader_profile:[u8;32],role:CellFileRoleV1)->CellLoaderContextV1 {
    CellLoaderContextV1{closure_id,context,selected_generation,loader_profile,
        required_roles:vec![role],max_payload_bytes:1_000_000,max_chunks:64}
}

fn session()->R<CellContentReadSessionV2> {
    Ok(CellContentReadSessionV2::new(CellReleaseLimitsV1{max_payload_bytes:1_000_000,
        max_chunks:64,deadline:Instant::now()+Duration::from_secs(15)},1)?)
}

fn publish(p:&Path,b:&[u8])->R<()> {
    if p.exists() {
        if fs::read(p)?!=b {return Err("repeat".into());}
    } else {
        let mut f=fs::OpenOptions::new().create_new(true).write(true).open(p)?;
        f.write_all(b)?;
        f.sync_all()?;
    }
    Ok(())
}

fn main()->R<()> {
    let a:Vec<String>=env::args().collect();
    if a.len()!=6 {return Err("mode db input directory level".into());}
    let db=Path::new(&a[2]);
    let root=db.parent().ok_or("directory")?;
    let dest=Path::new(&a[4]);
    let l:usize=a[5].parse()?;
    if !matches!(l,0|3|6){return Err("level".into())}
    let add=a[1]=="add";
    let store=match a[1].as_str() {
        "add"=>CellStoreV1::open(db,CellCacheConfigV4{max_database_bytes:64<<20,
              max_logical_bytes:32<<20,max_chunk_rows:512,max_manifest_rows:64})?,
        "read"=>CellStoreV1::open_read_only(db)?,
        _=>return Err("mode".into()),
    };
    let index=fs::read_to_string(&a[3])?;
    let mut lines=index.lines();
    let f:Vec<_>=lines.next().ok_or("labels")?.split_whitespace().collect();
    if f.len()!=7{return Err("loader attributes".into());}
    let ec=CellContextV1{family:"fp01-hcsn".into(),base:hash(f[0])?,parent:hash(f[1])?,
        tokenizer:hash(f[2])?,layout:hash(f[3])?,runtime:hash(f[4])?};
    let (ep,mp)=(hash(f[5])?,hash(f[6])?);
    let g=(1+l/3) as u64;
    let tcv=root.join(format!("v{l}.tcv2"));
    let owner=root.join(format!("v{l}.owner"));
    let mut parents=Vec::new();
    if l!=0 {
        let base=CellVersionContentV2::decode(&fs::read(root.join("v0.tcv2"))?)?;
        base.version().model().verify_parent_roots(&[])?;
        parents.push(base.version().model().clone());
    }
    let mut budget=session()?;
    let content=if add {
        let env=store.pack_file(&root.join("env.conf"),ec.clone(),16384)?;
        let e=CellReleaseClosureV1::new(ec.clone(),1,ep,vec![0],vec![file(&env,None)])?;
        let mc=CellContextV1{runtime:e.id(),..ec.clone()};
        let mut all=vec![env];
        let mut files=vec![];
        for (i,line) in lines.enumerate() {
            let d:Vec<_>=line.split_whitespace().collect();
            if d.len()!=4 || d[0].parse::<usize>()?!=i {return Err("sequence".into());}
            let m=if d[3]=="-" {store.pack_file(&dest.join(format!("piece{i}")),mc.clone(),16384)?}
                  else {store.manifest(hash(d[3])?)?.ok_or("prior layer")?};
            if m.payload_sha256()!=hash(d[2])? || m.size()!=d[1].parse::<u64>()? || m.context()!=&mc {
                return Err("layer labels".into());
            }
            files.push(file(&m,Some(i)));
            all.push(m);
        }
        if files.len()!=l+1 {return Err("segment count".into());}
        let closure=CellReleaseClosureV1::new(mc.clone(),g,mp,vec![l as u16],files)?;
        let model=CellModelReleaseRootV1::new(closure,parents.iter().map(|p|p.id()).collect())?;
        model.verify_parent_roots(&parents)?;
        all.sort_by_key(CellManifestV1::id);
        let v=CellVersionManifestV1::new(model,e,all)?;
        let ml=loader(v.model().closure().id(),mc,g,mp,CellFileRoleV1::Base);
        let el=loader(v.environment().id(),ec.clone(),1,ep,CellFileRoleV1::Configuration);
        let pins=CellVersionLoaderContextV1{commitment:v.commitment(),model:&ml,environment:&el};
        let c=CellVersionContentV2::capture_cached(&v,&store,&pins,&mut budget)?;
        let mut data=Vec::new();
        data.extend(v.commitment());
        data.extend(c.commitment());
        data.extend(ml.closure_id);
        data.extend(el.closure_id);
        data.extend(v.model().id());
        publish(&tcv,&c.encode())?;
        publish(&owner,&data)?;
        c
    } else {
        if lines.next().is_some(){return Err("read index".into());}
        let c=CellVersionContentV2::decode(&fs::read(&tcv)?)?;
        let p=fs::read(&owner)?;
        if p.len()!=224{return Err("identity record".into());}
        let mc=CellContextV1{runtime:p[160..192].try_into()?,..ec.clone()};
        let ml=loader(p[128..160].try_into()?,mc,g,mp,CellFileRoleV1::Base);
        let el=loader(p[160..192].try_into()?,ec,1,ep,CellFileRoleV1::Configuration);
        let pins=CellVersionLoaderContextV1{commitment:p[..64].try_into()?,model:&ml,environment:&el};
        let id=p[64..128].try_into()?;
        let model=c.version().model();
        model.verify_parent_roots(&parents)?;
        model.verify_for_loader(p[192..].try_into()?,&ml)?;
        let verified=c.verify_cached_buffered_controlled(&store,&pins,id,&mut budget,1_000_000,&mut || Ok(()))?;
        let pin=c.pin_for_owner(&pins,id)?;
        let vref=c.version();
        let plan=model.closure();
        if plan.files().len()!=l+1 || plan.roots()!=[l as u16]{return Err("release shape".into());}
        for (i,item) in plan.files().iter().enumerate(){
            let m=vref.manifests().iter().find(|m|m.id()==item.manifest).ok_or("body")?;
            pin.verify_manifest(&m)?;
            if &file(&m,Some(i))!=item {return Err("role, path or dependency".into());}
            let mut out=fs::File::create_new(dest.join(format!("piece{i}")))?;
            let bytes=verified.buffered_payload(m.id()).ok_or("buffer")?;
            if bytes.len() as u64!=m.size() {return Err("buffer size".into());}
            for (j,b) in bytes.chunks(16384).enumerate(){pin.verify_chunk(m.id(),j,b)?;}
            out.write_all(bytes)?;
        }
        c
    };
    let v=content.version();
    for (i,x) in v.model().closure().files().iter().enumerate(){
        let m=v.manifests().iter().find(|m|m.id()==x.manifest).ok_or("entry")?;
        println!("{} {} {} {} {}",i,digest_hex(m.id()),m.size(),m.chunks().len(),m.encode().len());
    }
    let u=store.cache_usage()?;
    let b=budget.usage();
    println!("total {} {} {} {} {} {} {} {} {}",l+1,u.manifest_rows,u.chunk_rows,u.logical_bytes,
        b.attempted_scans,b.reserved_payload_bytes,b.reserved_chunks,v.encode().len(),content.encode().len());
    Ok(())
}
