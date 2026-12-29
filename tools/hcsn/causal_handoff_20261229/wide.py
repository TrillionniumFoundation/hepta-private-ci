"""Build a separate test variant without editing causal_handoff.rs or compact.hex."""
import hashlib
from pathlib import Path


HERE = Path(__file__).resolve().parent
source = (HERE/"causal_handoff.rs").read_bytes()
if hashlib.sha256(source).hexdigest() != "2dcda9870a3ffd7de35039ba8aea2512e5f8cf5de214692a84259d8a28957737":
    raise ValueError("expected sealed handoff")
code = source.decode()
a = code.index("fn compact()")
b = code.index("#[derive(Clone, Debug, Eq, PartialEq)]")
code = code[:a] + r'''use codex_hepta_types::Digest32Builder;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ModelId { core: Digest32, head: Digest32, weights: Digest32 }
struct Loaded<'a> { model:&'a Dense, ids:[ModelId;2] }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum LoadError { Layout, Size, Descriptor, Read, NonFinite, Tensor, Whole, Trailing, Candidate }

const BUFFER: usize = 65536;

fn head_hash(values:&[f32])->String {
    let mut h=Digest32Builder::default();
    let mut scratch=[0_u8;4096];
    for block in values.chunks(1024) {
        for (dst, value) in scratch.chunks_exact_mut(4).zip(block) {
            dst.copy_from_slice(&value.to_le_bytes());
        }
        h.update(&scratch[..4*block.len()]);
    }
    h.finish().to_string()
}

struct Loader<R> {
    source:R, whole:Digest32Builder, core:Digest32Builder, scratch:Vec<u8>,
}

impl<R:std::io::Read> Loader<R> {
    fn new(source:R)->Self {
        Self {source,whole:Digest32Builder::default(),core:Digest32Builder::default(),
              scratch:vec![0_u8;BUFFER]}
    }

    fn tensor(&mut self,desc:&(String,usize,String),name:&str,n:usize)->Result<Vec<f32>,LoadError>{
        if desc.0!=name || desc.1!=n || n==0 || n>2560*2560 {return Err(LoadError::Descriptor);}
        let mut local=Digest32Builder::default();
        let mut dst=Vec::with_capacity(n);
        while dst.len()<n {
            let length=BUFFER.min(4*(n-dst.len()));
            let chunk=&mut self.scratch[..length];
            self.source.read_exact(chunk).map_err(|_|LoadError::Read)?;
            local.update(chunk);
            self.whole.update(chunk);
            if name!="head" {self.core.update(chunk);}
            for p in chunk.chunks_exact(4) {
                let v=f32::from_le_bytes([p[0],p[1],p[2],p[3]]);
                if !v.is_finite() {return Err(LoadError::NonFinite);}
                dst.push(v);
            }
        }
        if local.finish().to_string()!=desc.2 {return Err(LoadError::Tensor);}
        Ok(dst)
    }

    fn finish(mut self,base:&str)->Result<Digest32,LoadError> {
        if self.source.read(&mut [0]).map_err(|_|LoadError::Read)?!=0 {
            return Err(LoadError::Trailing);
        }
        if self.whole.finish().to_string()!=base {return Err(LoadError::Whole);}
        Ok(self.core.finish())
    }
}

fn stream_model(s:&Spec,path:&Path)->Result<(Dense,[ModelId;2]),LoadError> {
    let (d,layers)=(s.d,s.layers);
    if !matches!((s.size.as_str(),layers,d),("0.5B",30,2048)|("1B",38,2560))
        || s.tensors.len()!=8*layers+2 || s.rest!=[4596297,11996549] {
        return Err(LoadError::Layout);
    }
    let src=std::fs::File::open(path.join(format!("{}.f32",s.size))).map_err(|_|LoadError::Read)?;
    let meta=src.metadata().map_err(|_|LoadError::Read)?;
    let bytes=4*(32*d+4*layers*d*(d+1)+28*(d+1)) as u64;
    if !meta.is_file() || meta.len()!=bytes || s.size_bytes!=bytes {return Err(LoadError::Size);}
    let mut loader=Loader::new(src);
    let mut desc=s.tensors.iter();
    let mut read=|name:&str,n:usize| {
        loader.tensor(desc.next().ok_or(LoadError::Descriptor)?,name,n)
    };
    let input=read("input",32*d)?;
    let mut blocks=Vec::with_capacity(4*layers);
    for l in 0..layers {
        for j in 0..4 {
            let w=read(&format!("block.{l}.{j}.W"),d*d)?;
            let b=read(&format!("block.{l}.{j}.bias"),d)?;
            blocks.push((w,b));
        }
    }
    let original=read("head",28*(d+1))?;
    if desc.next().is_some() {return Err(LoadError::Descriptor);}
    let digest=loader.finish(&s.base)?;
    let mut identity=b"dense.state.v1".to_vec();
    for n in [d as u64,layers as u64,s.rest[0] as u64,s.rest[1] as u64] {
        identity.extend_from_slice(&n.to_be_bytes());
    }
    identity.extend_from_slice(digest.to_string().as_bytes());
    let core=Digest32::of_bytes(&identity);
    let mut child=original.clone();
    for v in &mut child[8*(d+1)..9*(d+1)] {*v*=0.75;}
    child[9*(d+1)-1]+=0.225;
    if head_hash(&original)!=s.original || head_hash(&child)!=s.candidate {
        return Err(LoadError::Candidate);
    }
    let ids=[&s.original,&s.candidate].map(|head|ModelId {
        core,head:checked(head.parse()),
        weights:Digest32::of_bytes(format!("hcsn.full.v1:{}:{head}",s.base).as_bytes()),
    });
    Ok((Dense{d,layers,input,blocks,heads:[original,child],initial:s.rest},ids))
}

// Exercise error paths across a chunk boundary without changing any registered file.
fn loader_controls() {
    let n=BUFFER/4+1;
    let mut data=vec![0_u8;4*n];
    let key=Digest32::of_bytes(&data).to_string();
    let desc=("input".to_owned(),n,key.clone());
    let mut good=Loader::new(data.as_slice());
    let loaded=checked(good.tensor(&desc,"input",n));
    assert_eq!(loaded.len(),n);
    assert_eq!(checked(good.finish(&key)).to_string(),key);
    let mut wrong=Loader::new(data.as_slice());
    assert!(matches!(wrong.tensor(&desc,"head",n),Err(LoadError::Descriptor)));
    assert!(matches!(wrong.tensor(&desc,"input",n+1),Err(LoadError::Descriptor)));
    checked(wrong.tensor(&desc,"input",n));
    assert_eq!(wrong.finish("wrong"),Err(LoadError::Whole));
    assert_eq!(Loader::new(data.as_slice()).finish(&key),Err(LoadError::Trailing));
    let mut short=Loader::new(&data[..data.len()-1]);
    assert!(matches!(short.tensor(&desc,"input",n),Err(LoadError::Read)));
    data[BUFFER]=1;
    assert!(matches!(Loader::new(data.as_slice()).tensor(&desc,"input",n),Err(LoadError::Tensor)));
    data[BUFFER..].copy_from_slice(&f32::INFINITY.to_le_bytes());
    assert!(matches!(Loader::new(data.as_slice()).tensor(&desc,"input",n),Err(LoadError::NonFinite)));
}

''' + code[b:]
code = code.replace("hash_f32(&m.heads[index])", "head_hash(&m.heads[index])")
a = code.index("        if keep && m.d==192 {")
b = code.index("        if keep {",a)
code = code[:a]+code[b:]
code = code.replace("fn run(m:Dense,base:&str,events:", "fn run(m:Dense,ids:[ModelId;2],events:")
code = code.replace("    let loaded=inspect(&m,base);", "    let loaded=Loaded{model:&m,ids};")
code = code[:code.index("#[test]")] + r'''fn run_size(name:&str) {
    assert_eq!(Digest32::of_bytes(VECTORS).to_string(),VECTORS_SHA);
    loader_controls();
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let s=cases.models.iter().find(|m|m.size==name).expect("registered size");
    let root=std::env::var_os("HCSN_TEST_ROOT").expect("HCSN_TEST_ROOT");
    let (m,ids)=checked(stream_model(s,Path::new(&root)));
    println!("LOADED {} bytes={} tensors={} scratch={} invalid=7",name,s.size_bytes,s.tensors.len(),BUFFER);
    run(m,ids,&s.events);
}

#[test]
fn dense_handoff_05b() {run_size("0.5B");}

#[test]
fn dense_handoff_1b() {run_size("1B");}
'''
if "inspect(" in code or "compact()" in code or "hash_f32" in code or "base:&str,events" in code:
    raise ValueError("unexpected dependency")
if __name__ == "__main__":
    target = HERE/"causal_wide.rs"
    if target.exists():
        if target.read_bytes()!=code.encode():
            raise ValueError("different existing file")
    else:
        with target.open("xb") as f:
            f.write(code.encode())
    print(hashlib.sha256(code.encode()).hexdigest())
