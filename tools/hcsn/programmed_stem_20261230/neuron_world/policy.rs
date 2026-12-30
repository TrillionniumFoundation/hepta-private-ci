// Only authenticated HMCELL3 parameters contain target coordinates.
// The registry stores sorted key sets without labels, targets or question associations.
type KeySet=[u32;4];
#[derive(Clone,Copy,PartialEq,Eq)]
#[repr(u8)]
enum Policy { Merged, Partial, Complete, Filter, Chain }
#[derive(Clone)]
struct Bank{
    age:u64, shards:Arc<Vec<Head>>, head:Head,
    packed:u64, weights:Digest32, source:Digest32,
    kind:Policy, groups:Arc<Vec<KeySet>>,
}
fn decode_groups(raw:&[u8])->Option<Vec<KeySet>>{
    if raw.len()>16*4096 || raw.len()%16!=0{return None;}
    let mut out=Vec::with_capacity(raw.len()/16);
    for row in raw.chunks_exact(16){
        let a:KeySet=std::array::from_fn(|k|u32::from_le_bytes(row[4*k..4*k+4].try_into().unwrap()));
        if a[0]==0{return None;}
        for j in 0..4{
            let k=a[j];
            if k==0{continue;}
            if k>=(1<<23)||!(1..=3775).contains(&(k&4095))||!RELATIONS.contains(&((k>>12) as u16)){return None;}
            if j>0&&(a[j-1]==0||a[j-1]>=k){return None;}
        }
        if out.last().is_some_and(|z|*z>=a){return None;}
        out.push(a);
    }
    Some(out)
}
#[derive(Clone,Copy)]
struct Branch { path:[u16;5], keys:KeySet, possible:u8, required:u8 }
struct Selection { trace:Trace, complete_paths:u32, chosen:Option<[u16;5]>, conflict:bool }
impl Bank{
    fn init()->Self{
        let shards=Arc::new((0..60).map(|i|load_head(i,ART[i]).unwrap()).collect());
        let head=load_head(60,ART[60]).unwrap();
        let packed=ART.iter().map(|b|b.len() as u64).sum();
        let source=tag(SOURCE);
        let mut a=Self{age:0,shards,head,packed,weights:Digest32::ZERO,source,
                       kind:Policy::Merged,groups:Arc::new(vec![])};
        a.reset(Policy::Merged,Arc::new(vec![]));a
    }
    fn reset(&mut self,kind:Policy,g:Arc<Vec<KeySet>>){
        self.age+=1;
        self.packed=ART.iter().map(|b|b.len() as u64).sum::<u64>()+16*g.len() as u64;
        self.kind=kind;
        self.groups=g;
        let mut bytes=Vec::from(&b"world.key-sets.v1"[..]);
        bytes.push(kind as u8);
        for m in self.shards.iter().chain(std::iter::once(&self.head)){bytes.extend_from_slice(m.digest().as_array());}
        for g in self.groups.iter(){for k in g{bytes.extend_from_slice(&k.to_le_bytes());}}
        self.weights=digest(&bytes);
    }
    fn pair(&self,a:u16,r:u16,out:&mut Trace)->(u16,u16){
        let key=a as u32|((r as u32)<<12);
        let x=signs::<23>(key);
        let mut values=[0u16;2];
        for (lane,dest) in values.iter_mut().enumerate(){
            let m=&self.shards[lane*30+(a as usize-1)/128];
            let v=m.predict_q12(&x).unwrap();
            out.visits+=1;
            out.macs+=37*m.hidden_width() as u32;
            assert!(v.logits_q24.iter().all(|z|z.abs()==4096));
            *dest=match v.value{
                0=>0,8192 if lane==0=>0,4097..=7871=>(v.value-4096) as u16,
                _=>panic!("invalid nonfunctional update")
            };
        }
        (values[0],values[1])
    }
    fn evidence(&self,node:Branch,n:usize)->bool{
        if self.kind==Policy::Merged{return true;}
        if node.possible==0{return false;}
        if self.kind==Policy::Partial{
            return self.groups.iter().any(|set|{
                let mut mask=0u8;
                for j in 0..n{if set.contains(&node.keys[j]){mask|=1<<j;}}
                mask!=0&&(mask&!node.possible)==0&&(node.required&!mask)==0
            });
        }
        let mut subset=node.possible;
        while subset!=0{
            if subset&node.required==node.required &&
               (self.kind!=Policy::Chain || subset.count_ones()==n as u32){
                let mut set=[0u32;4];let mut m=0;
                for j in 0..n{if (subset>>j)&1!=0{set[m]=node.keys[j];m+=1;}}
                set[..m].sort_unstable();
                if self.groups.binary_search(&set).is_ok(){return true;}
            }
            subset=(subset-1)&node.possible;
        }
        false
    }
    fn walk(&self,rs:&[u16],depth:usize,node:Branch,read:&mut Selection){
        if depth==rs.len(){
            read.complete_paths+=1;
            if !self.evidence(node,depth){return;}
            if let Some(prev)=read.chosen{
                if prev[depth]!=node.path[depth]{read.conflict=true;}
                if node.path<prev{read.chosen=Some(node.path);}
            }else{read.chosen=Some(node.path);}
            return;
        }
        let a=node.path[depth];let r=rs[depth];
        let (p,u)=self.pair(a,r,&mut read.trace);
        let strict=matches!(self.kind,Policy::Merged|Policy::Filter);
        for y in [u,if p!=u && (!strict||u==0){p}else{0}]{
            if y==0||node.path.contains(&y){continue;}
            let mut next=node;
            next.path[depth+1]=y;
            next.keys[depth]=a as u32|((r as u32)<<12);
            if y==u{next.possible|=1<<depth;}
            if y!=p{next.required|=1<<depth;}
            self.walk(rs,depth+1,next,read);
        }
    }
    fn follow(&self,q:&Query)->Trace{
        let [a,n,..]=*q;
        let mut read=Selection{trace:Trace{status:1,answer:0,route:[0;5],visits:0,macs:0},
            complete_paths:0,chosen:None,conflict:false};
        if !(1..=3775).contains(&a)||!(1..=4).contains(&n){return read.trace;}
        let rs=&q[2..n as usize+2];
        if rs.iter().any(|r|!RELATIONS.contains(r))||q[n as usize+2..].iter().any(|k|*k!=0){return read.trace;}
        if self.groups.is_empty()&&self.kind!=Policy::Merged{read.trace.status=5;return read.trace;}
        self.walk(rs,0,Branch{path:[a,0,0,0,0],keys:[0;4],possible:0,required:0},&mut read);
        read.trace.status=if read.conflict{4}else if let Some(z)=read.chosen{
            read.trace.route=z;read.trace.answer=z[n as usize];0
        }else if read.complete_paths==0{2}else{3};
        assert!(read.trace.visits<=30&&read.complete_paths<=16);
        read.trace
    }

// runner

struct Guard { previous:Arc<Vec<KeySet>>, resume:Policy, epoch:u64, active:Digest32, live:bool }
impl Guard{
    fn suspend(b:&mut Bank)->Self{
        let previous=b.groups.clone();let resume=b.kind;
        b.reset(Policy::Complete,Arc::new(vec![]));
        Self{previous,resume,epoch:b.age,active:b.weights,live:true}
    }
    fn restore(&mut self,b:&mut Bank)->bool{
        if !self.live || b.age!=self.epoch || b.weights!=self.active{return false;}
        b.reset(self.resume,self.previous.clone());
        self.live=false;
        true
    }
}
fn main(){
    for (i,raw) in REGISTRY.iter().enumerate(){assert_eq!(digest(raw).to_string(),REGHASH[i]);}
    let registries:Vec<_>=REGISTRY.iter().map(|raw|Arc::new(decode_groups(raw).unwrap())).collect();
    assert!(registries.iter().all(|v|!v.is_empty()));
    let mut malformed=vec![0u8;16];assert!(decode_groups(&malformed).is_none());
    malformed[..4].copy_from_slice(&(1u32+(17<<12)).to_le_bytes());
    let mut twice=malformed.clone();twice.extend_from_slice(&malformed);
    assert!(decode_groups(&twice).is_none());
    malformed[4..8].copy_from_slice(&(1u32+(17<<12)).to_le_bytes());
    assert!(decode_groups(&malformed).is_none());
    assert!(decode_groups(&malformed[..15]).is_none());
    let mut bytes=vec![];
    std::io::stdin().take(1500001).read_to_end(&mut bytes).unwrap();
    assert!(bytes.len()>=12 && bytes.len()<=1500000 && &bytes[..4]==b"NWP1");
    let n=u32::from_le_bytes(bytes[4..8].try_into().unwrap()) as usize;
    let batches=u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize;
    assert!(n<=100000 && batches<=12 && 12+(n+batches*24)*12==bytes.len());
    let q:Vec<Query>=bytes[12..].chunks_exact(12).map(|b|
       std::array::from_fn(|j|u16::from_le_bytes([b[2*j],b[2*j+1]]))).collect();
    let mut bank=Bank::init();
    let mut invalidation=None;
    let mut stages=vec![];
    let mut saved=None;
    for stage in 1..=9{
        match stage{
            1=>{},
            2=>bank.reset(Policy::Partial,registries[0].clone()),
            3=>{bank.reset(Policy::Complete,registries[0].clone());saved=Some(bank.weights);},
            4=>{invalidation=Some(Guard::suspend(&mut bank));},
            5=>{
                let token=invalidation.as_mut().unwrap();
                let mut wrong=bank.clone();
                wrong.age+=1;
                assert!(!token.restore(&mut wrong));
                let mut other=bank.clone();
                other.weights=Digest32::ZERO;
                assert!(!token.restore(&mut other));
                assert!(token.restore(&mut bank));
                assert!(!token.restore(&mut bank));
                assert_eq!(Some(bank.weights),saved);
            },
            6=>bank.reset(Policy::Complete,registries[1].clone()),
            7=>bank.reset(Policy::Complete,registries[2].clone()),
            8=>bank.reset(Policy::Filter,registries[0].clone()),
            9=>bank.reset(Policy::Chain,registries[0].clone()),
            _=>unreachable!()
        }
        assert_eq!(bank.age,stage);
        let mut raw=Vec::with_capacity(n*18);
        for item in &q[..n]{bank.follow(item).emit(&mut raw);}
        let mut audit=vec![];
        for (i,qs) in q[n..].chunks_exact(24).enumerate(){
            audit.push(actual(&bank,qs,i as u32));
            for name in ["journal","binding","witness"]{
                std::fs::remove_file(format!("{stage}.{name}")).unwrap();
            }
        }
        stages.push(json!({"generation":stage,"weights":bank.weights.to_string(),"packed":bank.packed,
             "groups":bank.groups.len(),"numeric":digest(&raw).to_string(),"formal":audit}));
        std::io::Write::write_all(&mut std::io::stdout(),&raw).unwrap();
        eprintln!("sealed world epoch {stage}");
    }
    println!("{}",json!({"stages":stages,"input":digest(&bytes).to_string(),"authority":"DENY_ALL",
       "external_actions":0,"registry_denials":4,"undo_denials":3}));
}
