//! Bounded HCF1 offline shared-encoder consumer. All I/O is stdin and stdout.
#![forbid(unsafe_code)]
mod cells;

use std::io::{self,Read,Write};
use codex_hepta_types::{AuthorityPosture,Digest32 as D,Digest32Builder,Generation,StableId};

const Q:i64=1<<24;
const MAX:u32=100_000;
const INDEX:usize=456;
const CHECKPOINT:usize=492;
const NO_AUTH:AuthorityPosture=AuthorityPosture::DENY_ALL;

#[derive(Clone,Copy,Debug)]
enum Error { Frame, Identity, Order, Authority, Features, Contract, Recovery, Integrity }

fn hash(x:&[u8])->D { D::of_bytes(x) }
fn id(s:&str)->StableId { StableId::new(s).unwrap() }
fn validate(ok:bool,e:Error)->Result<(),Error> { if ok {Ok(())} else {Err(e)} }
fn take<const K:usize>(reader:&mut impl Read)->Result<[u8;K],Error> {
    let mut b=[0;K];
    reader.read_exact(&mut b).map_err(|_|Error::Frame)?;
    Ok(b)
}
fn eof(reader:&mut impl Read)->Result<(),Error> {
    let mut b=[0];
    validate(matches!(reader.read(&mut b),Ok(0)),Error::Frame)
}

struct Header { n:u32, generation:Generation, parent:D, child:D, scope:D, encoder:D }
impl Header {
    fn parse(b:&[u8;80])->Result<Self,Error> {
        validate(&b[..4]==b"HCF1",Error::Frame)?;
        let n=u32::from_be_bytes(b[4..8].try_into().unwrap());
        validate((1..=MAX).contains(&n),Error::Frame)?;
        let generation=Generation::new(u64::from_be_bytes(b[8..16].try_into().unwrap()))
            .map_err(|_|Error::Identity)?;
        let parent=D::from_array(b[16..48].try_into().unwrap());
        let child=D::from_array(b[48..80].try_into().unwrap());
        validate(!parent.is_zero() && !child.is_zero() && parent!=child,Error::Identity)?;
        let encoder=D::of_parts(&[b"stream:encoder",child.as_array(),cells::LUT]);
        let scope=D::of_parts(&[b"stream:scope",b,encoder.as_array()]);
        Ok(Self{n,generation,parent,child,scope,encoder})
    }
}

#[derive(Clone)]
struct Index {
    scope:D, done:u32, counts:[u32;8], last:[u64;8], roots:[D;8], proposed:[u32;8], head:D,
}

impl Index {
    fn new(scope:D)->Self {
        let roots=std::array::from_fn(|i|D::of_parts(&[b"stream:bucket",scope.as_array(),&[i as u8]]));
        Self{scope,done:0,counts:[0;8],last:[0;8],roots,proposed:[0;8],head:scope}
    }

    fn encode(&self)->Vec<u8> {
        let mut b=Vec::with_capacity(INDEX);
        b.extend(b"HCI1");
        b.extend(self.scope.as_array());
        b.extend(self.done.to_be_bytes());
        for n in self.counts { b.extend(n.to_be_bytes()); }
        for n in self.last { b.extend(n.to_be_bytes()); }
        for d in self.roots { b.extend(d.as_array()); }
        for n in self.proposed { b.extend(n.to_be_bytes()); }
        b.extend(self.head.as_array());
        b
    }

    fn state_digest(&self)->D {
        hash(&self.encode()[..INDEX-32])
    }

    fn restore(mut b:&[u8],h:&Header)->Result<Self,Error> {
        validate(b.len()==INDEX && &take::<4>(&mut b)?==b"HCI1",Error::Recovery)?;
        validate(D::from_array(take(&mut b)?)==h.scope,Error::Recovery)?;
        let mut s=Self::new(h.scope);
        s.done=u32::from_be_bytes(take(&mut b)?);
        validate(s.done<=h.n,Error::Recovery)?;
        for v in &mut s.counts { *v=u32::from_be_bytes(take(&mut b)?); }
        for v in &mut s.last { *v=u64::from_be_bytes(take(&mut b)?); }
        for v in &mut s.roots { *v=D::from_array(take(&mut b)?); }
        for v in &mut s.proposed { *v=u32::from_be_bytes(take(&mut b)?); }
        s.head=D::from_array(take(&mut b)?);
        validate(!s.head.is_zero() && b.is_empty(),Error::Recovery)?;
        for hist in [s.counts,s.proposed] {
            validate(hist.iter().map(|x|u64::from(*x)).sum::<u64>()==u64::from(s.done),Error::Recovery)?;
        }
        let empty=Self::new(h.scope);
        for i in 0..8 {
            validate(s.last[i]<=u64::from(s.done) && s.last[i]>=u64::from(s.counts[i])
                && (s.counts[i]==0)==(s.last[i]==0) && !s.roots[i].is_zero(),Error::Recovery)?;
            if i>0 { validate(s.counts[i]<=s.proposed[i],Error::Recovery)?; }
            if s.last[i]==0 { validate(s.roots[i]==empty.roots[i],Error::Recovery)?; }
            else { validate(!s.last[..i].contains(&s.last[i]),Error::Recovery)?; }
        }
        validate(*s.last.iter().max().unwrap()==u64::from(s.done),Error::Recovery)?;
        Ok(s)
    }

    fn update(&mut self,organ:&mut cells::Organ,row:&[u8;40])->Result<(),Error> {
        let seq=u64::from_be_bytes(row[..8].try_into().unwrap());
        validate(seq==u64::from(self.done)+1,Error::Order)?;
        validate(AuthorityPosture::try_from_wire_bytes(&row[9..10])==Ok(NO_AUTH) &&
            row[10..12]==[0,0],Error::Authority)?;
        let request=row[8];
        validate(request<8,Error::Features)?;
        let scores=std::array::from_fn(|i|i32::from_be_bytes(row[12+4*i..16+4*i].try_into().unwrap()) as i64);
        validate(scores.iter().all(|v|(-8*Q..=8*Q).contains(v)),Error::Features)?;
        let decision=organ.route(seq,request,scores,self.head,row)?;
        let vote=decision.vote;
        let mut next=self.clone();
        next.done+=1;
        next.counts[vote]+=1;
        next.last[vote]=seq;
        next.roots[vote]=D::of_parts(&[b"stream:row",self.roots[vote].as_array(),row]);
        next.proposed[request as usize]+=1;
        next.head=organ.step(&decision,self.state_digest(),next.state_digest())?;
        *self=next;
        Ok(())
    }
}

fn run(reader:&mut impl Read,args:&[String])->Result<Vec<u8>,Error> {
    let mut cut=None;
    let mut checkpoint=None;
    match args {
        []=>{},
        [flag,n] if flag=="pause"=>cut=Some(n.parse::<u32>().map_err(|_|Error::Frame)?),
        [flag] if flag=="resume"=>{
            let retained=D::from_array(take(reader)?);
            let token=take::<CHECKPOINT>(reader)?;
            validate(hash(&token)==retained && &token[..4]==b"HCP1",Error::Recovery)?;
            checkpoint=Some(token);
        },
        _=>return Err(Error::Frame),
    }
    let raw=take::<80>(reader)?;
    let h=Header::parse(&raw)?;
    let mut full=Digest32Builder::default();
    full.update(&raw);
    let mut index=Index::new(h.scope);
    if let Some(token)=checkpoint {
        index=Index::restore(&token[36..],&h)?;
        let mut prefix=Digest32Builder::default();
        prefix.update(&raw);
        // Prefix bytes are rebound to the checkpoint without another encoder forward.
        for _ in 0..index.done {
            let row=take::<40>(reader)?;
            prefix.update(&row);
            full.update(&row);
        }
        validate(prefix.finish().as_array()[..]==token[4..36],Error::Recovery)?;
    }
    let start=index.done;
    let end=cut.unwrap_or(h.n);
    validate(start<=end && end<=h.n,Error::Frame)?;
    let mut organ=cells::Organ::new(&h)?;
    for _ in start..end {
        let row=take::<40>(reader)?;
        full.update(&row);
        index.update(&mut organ,&row)?;
    }
    let forwards=organ.calls();
    validate(forwards==end-start && index.done==end,Error::Contract)?;
    let mut result=Vec::new();
    if cut.is_some() {
        // Provisional only. A full receipt also requires matching trailer and EOF.
        result.extend(b"HCP1");
        result.extend(full.finish().as_array());
    } else {
        validate(take::<32>(reader)?==full.finish().into_array(),Error::Integrity)?;
    }
    eof(reader)?;
    result.extend(index.encode());
    if cut.is_none() { result.extend(forwards.to_be_bytes()); }
    Ok(result)
}

fn main() {
    let args=std::env::args().skip(1).collect::<Vec<_>>();
    let mut reader=io::BufReader::new(io::stdin().lock());
    match run(&mut reader,&args) {
        Ok(bytes)=>io::stdout().write_all(&bytes).unwrap(),
        Err(e)=>println!("REJECT {e:?} DENY_ALL"),
    }
}
