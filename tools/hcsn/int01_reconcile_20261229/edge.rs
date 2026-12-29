// Standalone replay of the exact Cell gate and exact Rust arithmetic, with overflow checks.
#![forbid(unsafe_code)]
__SOURCE__

#[derive(Debug)]
enum CellExecutionError { StateTransitionRejected }

mod vm_gate {
__GATE__
}

use vm_gate::Frame;

fn inspect(packet:&[u8],counts:&mut [u64;12],output:&mut Vec<u8>) {
    let valid=Frame {status:0,source:packet[..320].to_vec(),reply:packet[320..].to_vec()};
    let mut old=vec![];
    let mut drive=vec![];
    let tau=u64::from_be_bytes(packet[24..32].try_into().unwrap());
    let dt=u64::from_be_bytes(packet[32..40].try_into().unwrap());
    assert!((1..=MAX_TAU_MICROS).contains(&tau) && dt>0);
    for lane in valid.source.chunks_exact(40){
        let x=i128::from_be_bytes(lane[..16].try_into().unwrap());
        let d=i64::from_be_bytes(lane[16..24].try_into().unwrap());
        assert!((-STATE_LIMIT..=STATE_LIMIT).contains(&x) && (-H..=H).contains(&d));
        assert_eq!(&lane[24..32],tau.to_be_bytes());
        assert_eq!(&lane[32..40],dt.to_be_bytes());
        old.push(x);
        drive.push(d);
    }
    let test=|frame:Frame,why:&str| {
        vm_gate::offer(frame);
        let answer=vm_gate::evaluate(&old,&drive,tau,dt);
        assert!(matches!(answer,Err(CellExecutionError::StateTransitionRejected)));
        assert_eq!(vm_gate::observed(),why);
        assert!(vm_gate::evaluate(&old,&drive,tau,dt).unwrap().is_none());
    };
    let accept=|| {
        vm_gate::offer(valid.clone());
        let (states,projected)=vm_gate::evaluate(&old,&drive,tau,dt).unwrap().unwrap();
        assert_eq!(vm_gate::observed(),"ok");
        let mut seen=vec![];
        for i in 0..8 {
            seen.extend_from_slice(&states[i].to_be_bytes());
            seen.extend_from_slice(&projected[i].to_be_bytes());
        }
        assert_eq!(seen,valid.reply);
        seen
    };
    let exact=accept();
    counts[0]+=1;
    for rc in 1..=u8::MAX {
        let mut b=valid.clone();
        b.status=rc;
        test(b,"exit");
        counts[1]+=1;
    }
    for i in 0..320 {
        let mut b=valid.clone();
        b.source.truncate(i);
        test(b,"length");
        counts[2]+=1;
    }
    for i in 0..192 {
        let mut b=valid.clone();
        b.reply.truncate(i);
        test(b,"length");
        counts[3]+=1;
    }
    let mut a=valid.clone();
    a.reply.push(0);
    test(a,"length");
    let mut b=valid.clone();
    b.source.push(0);
    test(b,"length");
    counts[4]+=2;
    for i in 0..320 {
        for j in 0..8 {
            let mut b=valid.clone();
            b.source[i]^=1<<j;
            test(b,"request");
            counts[5]+=1;
        }
    }
    for i in 0..192 {
        for j in 0..8 {
            let mut b=valid.clone();
            b.reply[i]^=1<<j;
            if i%24<16 {
                test(b,"state");
                counts[6]+=1;
            } else {
                test(b,"projection");
                counts[7]+=1;
            }
        }
    }
    for i in 0..8 {
        let x=i128::from_be_bytes(exact[24*i..24*i+16].try_into().unwrap());
        if (x^1)/F==x/F && (-STATE_LIMIT..=STATE_LIMIT).contains(&(x^1)) {counts[8]+=1}
        let target=i128::from(drive[i])*F;
        if target.checked_mul(i128::from(dt)).is_none() {counts[9]+=1}
        let base=target+i128::from(tau)*(old[i]-target)/(i128::from(tau)+i128::from(dt));
        if x!=base {counts[10]+=1}
    }
    let recovered=accept();
    assert_eq!(recovered,exact);
    output.extend(recovered);
    counts[11]+=1;
}

fn main() {
    let raw=std::fs::read("frames.bin").unwrap();
    assert_eq!(raw.len(),88*512);
    let mut counts=[0_u64;12];
    let mut accepted=vec![];
    for p in raw.chunks_exact(512) {
        inspect(p,&mut counts,&mut accepted);
    }
    for x in counts {print!("{x} ")}
    for x in accepted {print!("{x:02x}")}
    println!();
}
