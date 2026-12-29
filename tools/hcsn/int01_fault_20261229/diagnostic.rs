// One worker, no uncached HIA peer, no model requests, no parent answers.
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::{Value, json};
use std::cell::RefCell;
use std::io::{Read, Write};
use std::process::{Child, Command, Stdio};

struct Trial {
    child: Child,
    mode: String,
    reading: bool,
    warm: Vec<u8>,
    replay: Vec<u8>,
    shadow_rejections: usize,
    shadow_bypasses: usize,
    compared: Vec<(Digest32,Digest32)>,
}

impl Drop for Trial {
    fn drop(&mut self) {
        if self.child.try_wait().ok().flatten().is_none() {
            let _ = self.child.kill();
        }
        let _ = self.child.wait();
    }
}

std::thread_local! {
    static TEST: RefCell<Option<Trial>> = const { RefCell::new(None) };
}

pub(crate) fn open(mode: &str) {
    assert!(matches!(mode, "guard" | "journal" | "clean"));
    let mut child = Command::new("python3").args(["-I","-B","../service.py","30","diagnostic"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    let mut digest = [0_u8; 32];
    child.stdout.as_mut().unwrap().read_exact(&mut digest).unwrap();
    assert_eq!(digest.iter().map(|b|format!("{b:02x}")).collect::<String>(),
               "0e44cf874c9d1a246cfe5390457887d8f1fede1cc41b061aa53f6c38200769e8");
    let input = child.stdin.as_mut().unwrap();
    input.write_all(b"1").unwrap();
    input.flush().unwrap();
    let mut ack = [0_u8;1];
    child.stdout.as_mut().unwrap().read_exact(&mut ack).unwrap();
    assert_eq!(&ack,b"1");
    let trial = Trial { child, mode:mode.to_owned(), reading:false, warm:vec![], replay:vec![],
                       shadow_rejections:0, shadow_bypasses:0, compared:vec![] };
    TEST.with(|s| assert!(s.replace(Some(trial)).is_none()));
}

pub(crate) fn begin_read() {
    TEST.with(|s| {
        let mut borrow=s.borrow_mut();
        let t=borrow.as_mut().unwrap();
        assert!(!t.reading);
        assert_eq!(t.warm.len(),30*512);
        if t.mode!="clean" {
            let input=t.child.stdin.as_mut().unwrap();
            input.write_all(b"F").unwrap();
            input.flush().unwrap();
            let mut ack=[0_u8;1];
            t.child.stdout.as_mut().unwrap().read_exact(&mut ack).unwrap();
            assert_eq!(&ack,b"F");
        }
        t.reading=true;
    })
}

pub(super) fn evaluate(old:&[i128],drive:&[i64],tau:u64,dt:u64)->Option<(Vec<i128>,Vec<i64>)> {
    TEST.with(|s| {
        let mut borrow=s.borrow_mut();
        let t=borrow.as_mut()?;
        assert_eq!((old.len(),drive.len()),(8,8));
        let mut wire=Vec::with_capacity(321);
        wire.push(if t.reading {b'R'} else {b'D'});
        for (x,d) in old.iter().zip(drive) {
            wire.extend_from_slice(&x.to_be_bytes());
            wire.extend_from_slice(&d.to_be_bytes());
            wire.extend_from_slice(&tau.to_be_bytes());
            wire.extend_from_slice(&dt.to_be_bytes());
        }
        let input=t.child.stdin.as_mut().unwrap();
        input.write_all(&wire).unwrap();
        input.flush().unwrap();
        let mut reply=[0_u8;193];
        t.child.stdout.as_mut().unwrap().read_exact(&mut reply).unwrap();
        assert_eq!(reply[0],u8::from(t.reading));
        let dest=if t.reading {&mut t.replay} else {&mut t.warm};
        dest.extend_from_slice(&wire[1..]);
        dest.extend_from_slice(&reply[1..]);
        let mut x=Vec::with_capacity(8);
        let mut q=Vec::with_capacity(8);
        for row in reply[1..].chunks_exact(24) {
            x.push(i128::from_be_bytes(row[..16].try_into().unwrap()));
            q.push(i64::from_be_bytes(row[16..].try_into().unwrap()));
        }
        Some((x,q))
    })
}

pub(super) fn omit_shadow()->bool {
    TEST.with(|s| s.borrow().as_ref().is_some_and(|t| t.reading && t.mode=="journal"))
}

pub(super) fn bypass() {
    TEST.with(|s| s.borrow_mut().as_mut().unwrap().shadow_bypasses+=1)
}

pub(super) fn rejected() {
    TEST.with(|s| s.borrow_mut().as_mut().unwrap().shadow_rejections+=1)
}

pub(crate) fn observe(expected:Digest32,actual:Digest32) {
    TEST.with(|s| {
        if let Some(t)=s.borrow_mut().as_mut() {
            if t.reading { t.compared.push((expected,actual)); }
        }
    })
}

// No numeric comparison to any saved response occurs until the owner has returned.
pub(crate) fn finish()->Value {
    let mut t=TEST.with(|s| s.take().unwrap());
    drop(t.child.stdin.take());
    let mut buf=vec![];
    t.child.stdout.take().unwrap().take(2048).read_to_end(&mut buf).unwrap();
    assert!(t.child.wait().unwrap().success());
    assert!(buf.len()>40 && buf.len()<2048);
    let stats:Value=serde_json::from_slice(&buf[40..]).unwrap();
    let good=t.mode=="clean";
    let hits=if good {30} else {1};
    assert_eq!(stats["scalar_calls"],240);
    assert_eq!(stats["hits"],hits);
    assert_eq!(stats["batches"],30+hits);
    assert_eq!(u64::from_be_bytes(buf[..8].try_into().unwrap()),(30+hits) as u64 * 8);
    let mut all=t.warm.clone();
    all.extend_from_slice(&t.replay);
    let receipt=Digest32::of_bytes(&all);
    assert_eq!(receipt.as_array().as_slice(),&buf[8..40]);
    let mut expected=t.warm.clone();
    if !good {
        expected.truncate(512);
        expected[335]^=1;
    }
    assert_eq!(t.replay,expected);
    let different=t.compared.iter().filter(|(a,b)| a!=b).count();
    let actual=(t.shadow_rejections,t.shadow_bypasses,t.compared.len(),different);
    let wanted=match t.mode.as_str() {
        "guard"=>(1,0,8,0),
        "journal"=>(0,1,9,1),
        "clean"=>(0,0,112,0),
        _=>unreachable!(),
    };
    assert_eq!(actual,wanted);
    let mut digest_pair=Vec::new();
    if different>0 {
        let (before,after)=t.compared.last().unwrap();
        assert_ne!(before,after);
        digest_pair.push(before.to_string());
        digest_pair.push(after.to_string());
    }
    json!({"mode":t.mode,"hits":hits,"calls":stats["scalar_calls"],"receipt":receipt.to_string(),
           "detectors":actual,"digest_pair":digest_pair})
}
