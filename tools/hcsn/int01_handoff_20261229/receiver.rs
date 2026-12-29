// Isolated offline host. Transport status and request identity come from the trusted parent.
#![forbid(unsafe_code)]
use std::io::{Cursor, Read};

__UPSTREAM_CONSTANTS__
__UPSTREAM_INTEGRATE__

#[derive(Clone, Debug, Eq, PartialEq)]
struct Frontier {
    sequence: u8,
    states: Vec<i128>,
    projections: Vec<i64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Stop { Exit, Size, Clock, Domain, Previous, Q61, Q24 }

fn old_x(lane: &[u8]) -> i128 { i128::from_be_bytes(lane[..16].try_into().unwrap()) }
fn drive(lane: &[u8]) -> i64 { i64::from_be_bytes(lane[16..24].try_into().unwrap()) }
fn tau(lane: &[u8]) -> u64 { u64::from_be_bytes(lane[24..32].try_into().unwrap()) }
fn dt(lane: &[u8]) -> u64 { u64::from_be_bytes(lane[32..40].try_into().unwrap()) }

impl Frontier {
    fn open(request: &[u8]) -> Self {
        let states: Vec<i128> = request.chunks_exact(40).map(old_x).collect();
        assert_eq!(states.len(), 8);
        assert!(states.iter().all(|x| (-STATE_LIMIT..=STATE_LIMIT).contains(x) && x % F == 0));
        Self { sequence: 1, projections: states.iter().map(|x| (x/F) as i64).collect(), states }
    }

    fn receive(&mut self, index: u8, request: &[u8], exit: u8, wire: &[u8]) -> Result<(),Stop> {
        if exit != 0 { return Err(Stop::Exit); }
        if request.len()!=320 { return Err(Stop::Size); }
        if self.sequence.checked_add(1)!=Some(index) { return Err(Stop::Previous); }
        let mut source = Cursor::new(wire);
        let mut response = [0_u8; 192];
        source.read_exact(&mut response).map_err(|_| Stop::Size)?;
        if source.read(&mut [0; 1]).map_err(|_| Stop::Size)? != 0 { return Err(Stop::Size); }
__PROBE_DECODING__
        for (i, lane) in request.chunks_exact(40).enumerate() {
            let (old, d, t, e) = (old_x(lane), drive(lane), tau(lane), dt(lane));
            if old != self.states[i] { return Err(Stop::Previous); }
            if !(-STATE_LIMIT..=STATE_LIMIT).contains(&old) || !(-H..=H).contains(&d) {
                return Err(Stop::Domain);
            }
            if !(1..=MAX_TAU_MICROS).contains(&t) || e==0 || t!=tau(request) || e!=dt(request) {
                return Err(Stop::Clock);
            }
            let shadow=integrate_q61(old, i128::from(d)*F, i128::from(t), i128::from(e));
            if states[i]!=shadow { return Err(Stop::Q61); }
            if projections[i]!=(shadow/F) as i64 { return Err(Stop::Q24); }
        }
        // The only mutation. The borrow of the entire frontier is exclusive.
        *self = Self { sequence:index, states, projections };
        Ok(())
    }
}

fn refuse(slot:&mut Frontier, idx:u8, req:&[u8], rc:u8, response:&[u8], cause:Stop) {
    let old=slot.clone();
    assert_eq!(slot.receive(idx,req,rc,response),Err(cause));
    assert_eq!(&old,&*slot);
}

fn main() {
    let wire=include_bytes!("frames.bin");
    let mut input=wire.as_slice();
    let mut heads: Vec<Option<Frontier>>=(0..6).map(|_|None).collect();
    let (mut accepted, mut refused, mut partial, mut complete_failed)=(0,0,0,0);
    let (mut short,mut q61,mut q24,mut other,mut fractional)=(0,0,0,0,0);
    let mut returned=String::new();
    while !input.is_empty() {
        let (size,part,index,rc)=(input[0],input[1],input[2],input[3]);
        assert!(size<3 && (1..=2).contains(&part) && (2..=3).contains(&index));
        let n=u16::from_be_bytes(input[4..6].try_into().unwrap()) as usize;
        let (request,response)=(&input[6..326],&input[326..326+n]);
        input=&input[326+n..];
        let stream=(size*2+part-1) as usize;
        if heads[stream].is_none() {
            assert_eq!(index,2);
            heads[stream]=Some(Frontier::open(request));
        }
        let head=heads[stream].as_mut().unwrap();
        if rc!=0 {
            refuse(head,index,request,rc,response,Stop::Exit);
            refused+=1;
            if n==192 { complete_failed+=1; }
            if n>0 && n<192 { partial+=1; }
            continue;
        }
        assert_eq!(n,192);
        for j in 0..192 {
            refuse(head,index,request,0,&response[..j],Stop::Size);
            short+=1;
            let mut bad=response.to_vec();
            bad[j]^=1;
            let cause=if j%24<16 { q61+=1; Stop::Q61 } else { q24+=1; Stop::Q24 };
            refuse(head,index,request,0,&bad,cause);
        }
        let mut too_long=response.to_vec();
        too_long.push(0);
        refuse(head,index,request,0,&too_long,Stop::Size);
        refuse(head,index,request,1,response,Stop::Exit);
        refuse(head,index,&request[..319],0,response,Stop::Size);
        let mut changed=request.to_vec();
        changed[7*40+15]^=1;
        refuse(head,index,&changed,0,response,Stop::Previous);
        let mut changed=request.to_vec();
        changed[312..].fill(0);
        refuse(head,index,&changed,0,response,Stop::Clock);
        let mut changed=request.to_vec();
        changed[296..304].fill(0x7f);
        refuse(head,index,&changed,0,response,Stop::Domain);
        fractional+=request.chunks_exact(40).filter(|r| old_x(r)%F!=0).count();
        head.receive(index,request,rc,response).expect("accepted capture");
        assert_eq!(head.sequence,index);
        for (x,p) in head.states.iter().zip(&head.projections) {
            use std::fmt::Write as _;
            write!(returned,"{:032x}{:016x}",x,p).unwrap();
        }
        refuse(head,index,request,0,response,Stop::Previous);
        other+=7;
        accepted+=1;
    }
    assert_eq!((accepted,refused,partial,complete_failed),(12,15,1,1));
    assert_eq!((short,q61,q24,other,fractional),(2304,1536,768,84,48));
    assert!(heads.iter().all(|h|h.as_ref().unwrap().sequence==3));
    println!("{} {} {} {} {} {} {} {} {} {}",accepted,refused,partial,complete_failed,
             short,q61,q24,other,fractional,returned);
}
