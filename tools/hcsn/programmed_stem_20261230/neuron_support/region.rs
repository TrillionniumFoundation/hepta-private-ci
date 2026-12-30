//! Exact regional null model. Additional numeric comparator, no owner or role.
#![forbid(unsafe_code)]
use codex_hepta_neuron::MemoryCellArtifactV1;
use std::io::{Read,Write};
fn main(){
    let mut bytes:&[u8]=include_bytes!("region.bin");
    let mut cells=Vec::new();
    while !bytes.is_empty(){
        let n=u32::from_le_bytes(bytes[..4].try_into().unwrap()) as usize;
        cells.push(MemoryCellArtifactV1::from_bytes(&bytes[4..4+n]).unwrap());
        bytes=&bytes[4+n..];
    }
    assert_eq!(cells.len(),11);
    let mut raw=vec![];
    std::io::stdin().take(640001).read_to_end(&mut raw).unwrap();
    assert!(!raw.is_empty()&&raw.len()%64==0&&raw.len()<=640000);
    let mut out=Vec::new();
    for img in raw.chunks_exact(64){
        for phase in [7usize,8]{
            let mut input=[0i16;72];
            for i in 0..64{
                assert!(img[i]<=16);
                if (3*(i%8)+5*(i/8))%8<phase{input[i]=i16::from(img[i])*256;}
            }
            input[64..64+phase].fill(4096);
            let mut scores=vec![];
            for head in &cells[..7]{
                scores.extend(head.predict_q12(&input).unwrap().logits_q24);
            }
            // This diagnostic uses a class-free scalar maximum, with no access to a class mapping.
            let m=scores.into_iter().max().unwrap()/4096;
            let energy=cells[7].predict_q12(&input[..64]).unwrap().logits_q24[0]/256;
            let sums=cells[8].predict_q12(&input[..64]).unwrap().logits_q24;
            let scaled:[i16;4]=std::array::from_fn(|j|{
                assert!(sums[j]>=0 && sums[j]<=65536 && sums[j]%256==0);
                (sums[j]/16) as i16
            });
            let square=cells[9].predict_q12(&scaled).unwrap().logits_q24;
            let (l,coeff)=if phase==7{(195,[13,15,15,13])}else{(16,[1,1,1,1])};
            let baseline:i64=(0..4).map(|i|coeff[i]*(square[i]/16)).sum();
            assert!(m<=energy && baseline<=l*energy);
            let cmd=[l*energy,baseline+1,l*m,baseline+1];
            let selectors:[i16;8]=std::array::from_fn(|i|{
                let z=cmd[i/2];
                if i%2==0 {z.div_euclid(1024).try_into().unwrap()} else {z.rem_euclid(1024).try_into().unwrap()}
            });
            let mask=cells[10].predict_q12(&selectors).unwrap().value;
            for num in sums.iter().map(|n|n/256).chain([l*energy,l*m,baseline,i64::from(mask)]){
                out.extend_from_slice(&i32::try_from(num).unwrap().to_le_bytes());
            }
        }
    }
    std::io::stdout().write_all(&out).unwrap();
}
