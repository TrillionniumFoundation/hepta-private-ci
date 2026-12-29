// An inference receipt from the actual worker, retained by the test's independent read port.
#[derive(Default)]
struct Retained {
    result:Option<(NeuronFeatureRequestV1,NeuronFeatureReceiptV1)>,
    reads:usize,
}

impl crate::CellInferenceReadbackPortV1 for Retained {
    fn read_feature(&mut self,request:&NeuronFeatureRequestV1)
        -> Result<Option<NeuronFeatureReceiptV1>,NeuronModelError> {
        let Some((saved,reply))=&self.result else {return Ok(None)};
        if request!=saved {return Err(NeuronModelError::Rejected)}
        self.reads+=1;
        Ok(Some(reply.clone()))
    }
}

use crate::temporal_trace_v2::vm_gate;
use vm_gate::Frame;

struct Sequence {
    part:usize,
    step:u64,
    accepted:Frame,
    failed:Vec<(&'static str,Frame)>,
}

fn replies(size:&str) -> Vec<Sequence> {
    let data=checked(std::fs::read("../vm.bin"));
    let mut wire=data.as_slice();
    let scale=match size {"0.1B"=>0,"0.5B"=>1,"1B"=>2,_=>panic!("unknown scale")};
    let mut output=vec![];
    let mut failed=vec![];
    while !wire.is_empty() {
        let (s,p,n,status)=(wire[0],wire[1],wire[2],wire[3]);
        let len=usize::from(u16::from_be_bytes(wire[4..6].try_into().unwrap()));
        let frame=Frame{status,source:wire[6..326].to_vec(),reply:wire[326..326+len].to_vec()};
        wire=&wire[326+len..];
        assert_eq!(scale,s);
        if status!=0 {
            assert_eq!((s,p,n),(0,1,3));
            failed.push(("exit",frame));
            continue;
        }
        assert_eq!(len,192);
        let count=if (s,p,n)==(0,1,3) {15} else {0};
        assert_eq!(failed.len(),count);
        // Each deliberately changed copy reaches the same typed decision port.
        for (offset,tag) in [(295,"request"),(303,"request"),(311,"request"),(319,"request")] {
            let mut bad=frame.clone();
            bad.source[offset]^=1;
            failed.push((tag,bad));
        }
        let mut short=frame.clone();
        short.reply.truncate(191);
        failed.push(("length",short));
        let mut extra=frame.clone();
        extra.reply.push(0);
        failed.push(("length",extra));
        for (offset,tag) in [(183,"state"),(191,"projection")] {
            let mut bad=frame.clone();
            bad.reply[offset]^=1;
            failed.push((tag,bad));
        }
        output.push(Sequence{part:usize::from(p),step:u64::from(n),accepted:frame,
                             failed:std::mem::take(&mut failed)});
    }
    assert_eq!(output.iter().map(|x|(x.part,x.step)).collect::<Vec<_>>(),
               vec![(1,2),(1,3),(2,2),(2,3)]);
    assert!(failed.is_empty());
    output
}

fn bytes(f:&Fixture)->(Vec<u8>,Vec<u8>) {
    (checked(std::fs::read(f.0.join("typed"))),checked(std::fs::read(f.0.join("witness"))))
}
