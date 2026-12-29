mod labels {
use codex_hepta_types::{Digest32,FixedQ32};
use crate::TestResult;

const SOURCE:&str="@SOURCE@";
const PLAN:&str="@PLAN@";
const BITS:[[u8;4];2]=@BITS@;
const PROOFS:[&str;2]=@PROOFS@;

pub fn profile(index:usize)->TestResult<Digest32>{
    let origin=[31u64,35][index];
    let mut bytes=b"fixture.ett.ot.up.v1\0".to_vec();
    for key in [SOURCE,PLAN] {
        bytes.extend_from_slice(key.parse::<Digest32>()?.as_array());
    }
    bytes.extend_from_slice(&origin.to_be_bytes());
    bytes.extend_from_slice(&BITS[index]);
    let unit=Digest32::of_bytes(&bytes);
    assert_eq!(unit.to_string(),PROOFS[index]);
    Ok(unit)
}

pub fn score(index:usize,response:&str)->TestResult<(Digest32,FixedQ32)>{
    let data:serde_json::Value=serde_json::from_str(response)?;
    assert_eq!(data["generation"].as_u64(),Some(index as u64+1));
    let p=i128::from(data["scores_q24"][8].as_i64().ok_or("PRED field")?);
    let q=1_i128<<24;
    assert!((0..=q).contains(&p));
    let mut loss=0_i128;
    for label in BITS[index] {
        assert!(label<=1);
        let error=p-q*i128::from(label);
        loss+=error*error;
    }
    let raw=(1_i128<<32)-(((loss<<32)+2*q*q)/(4*q*q));
    assert!(raw>0 && raw<=(1_i128<<32));
    Ok((profile(index)?,FixedQ32::from_raw(i64::try_from(raw)?)))
}

pub fn check_child(previous:FixedQ32,scheduled:&serde_json::Value,
                   observed:&serde_json::Value)->TestResult<()>{
    let data:serde_json::Value=serde_json::from_str(&std::env::var("INT02_FROZEN")?)?;
    let first=data["rows"][0]["record"].as_str().ok_or("absent response")?;
    assert_eq!(score(0,first)?.1,previous);
    let options=data["bank"].as_array().ok_or("bank")?;
    assert_eq!(options.len(),5);
    let s=BITS[0].iter().map(|x|usize::from(*x)).sum::<usize>();
    for (key,field) in [("weights","weights_sha256"),("heads","seven_heads_sha256")] {
        let all=options.iter().map(|z|&z[field]).collect::<Vec<_>>();
        let digest=Digest32::of_bytes(&serde_json::to_vec(&all)?);
        assert_eq!(scheduled[key].as_str(),Some(digest.to_string().as_str()));
        assert_eq!(observed[key],options[s][field]);
        for (j,v) in options.iter().enumerate(){
            assert_eq!(v["successes"].as_u64(),Some(j as u64));
            assert_eq!(observed[key]==v[field],s==j);
        }
    }
    Ok(())
}
}
