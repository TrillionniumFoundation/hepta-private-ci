// Follow two reachable histories through the exact recovery receiver and return the approved bytes.
#![forbid(unsafe_code)]
__SOURCE__

#[derive(Debug)]
enum CellExecutionError { StateTransitionRejected }

mod vm_gate {
__GATE__
}
use vm_gate::Frame;

fn main() {
    let packets=std::fs::read("frames.bin").unwrap();
    assert_eq!(packets.len(),7*512);
    let mut chunks=packets.chunks_exact(512);
    let mut counts=[0_u64;6];
    let mut approved=vec![];
    for (tau,initial,length) in [(MAX_TAU_MICROS,2_i128,4),(30001,5_i128,3)] {
        let mut state=(0..8_i128).map(|i|(i+initial)*F).collect::<Vec<_>>();
        let mut clock=1_u64;
        for step in 1..=length {
            let packet=chunks.next().unwrap();
            let frame=Frame{source:packet[..320].to_vec(),reply:packet[320..].to_vec(),status:0};
            let dt=u64::from_be_bytes(packet[32..40].try_into().unwrap());
            assert!(dt>0);
            clock=clock.checked_add(dt).unwrap();
            let mut drive=vec![];
            for (i,lane) in frame.source.chunks_exact(40).enumerate(){
                assert_eq!(&lane[..16],state[i].to_be_bytes());
                assert_eq!(&lane[24..32],tau.to_be_bytes());
                assert_eq!(&lane[32..40],dt.to_be_bytes());
                let d=i64::from_be_bytes(lane[16..24].try_into().unwrap());
                assert!((-H..=H).contains(&d) && state[i].abs()<=STATE_LIMIT);
                drive.push(d);
            }
            let apply=|frame| {
                vm_gate::offer(frame);
                let result=vm_gate::evaluate(&state,&drive,tau,dt);
                (result,vm_gate::observed())
            };
            if step>=length-1 {
                for i in 0..8 {
                    let j=i^1;
                    let mut swapped=frame.clone();
                    swapped.reply[24*i..24*i+24].copy_from_slice(&frame.reply[24*j..24*j+24]);
                    let (rejected,why)=apply(swapped.clone());
                    assert!(matches!(rejected,Err(CellExecutionError::StateTransitionRejected)));
                    assert_eq!(why,"state");
                    counts[0]+=1;
                    if step==length-1 {
                        let word=|k:usize|i128::from_be_bytes(frame.reply[24*k..24*k+16].try_into().unwrap());
                        assert_eq!(word(i)^word(j),1);
                        assert_eq!(word(i)/F,word(j)/F);
                        assert_eq!(&frame.reply[24*i+16..24*i+24],&frame.reply[24*j+16..24*j+24]);
                        counts[1]+=1;
                    } else {
                        assert_eq!(state[i]^state[j],1);
                        assert_eq!(state[i]/F,state[j]/F);
                        assert_eq!(drive[i],drive[j]);
                        swapped.source[40*i..40*i+16].copy_from_slice(&state[j].to_be_bytes());
                        let (rejected,why)=apply(swapped);
                        assert!(matches!(rejected,Err(CellExecutionError::StateTransitionRejected)));
                        assert_eq!(why,"request");
                        counts[2]+=1;
                    }
                }
            }
            let (result,tag)=apply(frame);
            let (next,projected)=result.unwrap().unwrap();
            assert_eq!(tag,"ok");
            if step==length {
                assert_eq!(projected,(0..8_i64).collect::<Vec<_>>());
                counts[3]+=4;
            }
            for i in 0..8 {
                approved.extend_from_slice(&next[i].to_be_bytes());
                approved.extend_from_slice(&projected[i].to_be_bytes());
            }
            state=next;
            counts[4]+=1;
        }
        counts[5]+=1;
    }
    for n in counts {print!("{n} ")}
    for b in approved {print!("{b:02x}")}
    println!();
}
