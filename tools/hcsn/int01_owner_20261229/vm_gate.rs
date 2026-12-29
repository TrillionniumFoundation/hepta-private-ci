// Test-only one-shot reply from a separate VM. No change to persisted schemas.
use super::{CellExecutionError, F, integrate_q61};
use std::cell::RefCell;

#[derive(Clone)]
pub(crate) struct Frame {
    pub(crate) status: u8,
    pub(crate) source: Vec<u8>,
    pub(crate) reply: Vec<u8>,
}

std::thread_local! {
    static INPUT: RefCell<Option<Frame>> = const { RefCell::new(None) };
    static OBSERVED: RefCell<Option<&'static str>> = const { RefCell::new(None) };
}

pub(crate) fn offer(frame: Frame) {
    OBSERVED.with(|slot| assert!(slot.borrow().is_none()));
    INPUT.with(|slot| assert!(slot.replace(Some(frame)).is_none()));
}

pub(crate) fn observed() -> &'static str {
    INPUT.with(|slot| assert!(slot.borrow().is_none()));
    OBSERVED.with(|slot| slot.take().expect("exactly one VM attempt"))
}

type Values=(Vec<i128>,Vec<i64>);

fn decode(frame: &Frame, old: &[i128], drive: &[i64], tau: u64, dt: u64)
    -> Result<Values, &'static str> {
    if frame.status != 0 { return Err("exit"); }
    if frame.source.len()!=320 || frame.reply.len()!=192 || old.len()!=8 || drive.len()!=8 {
        return Err("length");
    }
    let mut x=Vec::with_capacity(8);
    let mut p=Vec::with_capacity(8);
    for (k,(src,dst)) in frame.source.chunks_exact(40).zip(frame.reply.chunks_exact(24)).enumerate(){
        if src[..16]!=old[k].to_be_bytes() || src[16..24]!=drive[k].to_be_bytes()
            || src[24..32]!=tau.to_be_bytes() || src[32..]!=dt.to_be_bytes() {
            return Err("request");
        }
        let value=i128::from_be_bytes(dst[..16].try_into().unwrap());
        let projection=i64::from_be_bytes(dst[16..].try_into().unwrap());
        let reference=integrate_q61(old[k], i128::from(drive[k])*F, i128::from(tau), i128::from(dt));
        if value!=reference { return Err("state"); }
        if i128::from(projection)!=value/F { return Err("projection"); }
        x.push(value);
        p.push(projection);
    }
    Ok((x,p))
}

pub(super) fn evaluate(old:&[i128], drive:&[i64], tau:u64, dt:u64)
    -> Result<Option<Values>,CellExecutionError> {
    let Some(frame)=INPUT.with(RefCell::take) else {return Ok(None)};
    let result=decode(&frame,old,drive,tau,dt);
    let status=match &result { Ok(_)=>"ok", Err(tag)=>*tag };
    OBSERVED.with(|slot|assert!(slot.replace(Some(status)).is_none()));
    result.map(Some).map_err(|_|CellExecutionError::StateTransitionRejected)
}
