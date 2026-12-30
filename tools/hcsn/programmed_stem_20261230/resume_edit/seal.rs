//! Offline checker for one generation migration, with a typed Hepta evaluator receipt.
//! A caller must separately retain the predecessor anchor and verify the new HCI1 replay.
#![forbid(unsafe_code)]
use codex_hepta_types::*;
use std::io::{self,Read,Write};

type D=Digest32;
const ROUTES:&[u8;64]=include_bytes!("../routes.bin");
const MAX:usize=100_000;
const BANK:usize=16*7*5*4;

fn hash(x:&[u8])->D{D::of_bytes(x)}
fn valid(ok:bool,reason:&'static str)->Result<(),&'static str>{
    if ok {Ok(())} else {Err(reason)}
}
fn take<'a>(src:&mut &'a [u8],n:usize)->Result<&'a [u8],&'static str>{
    if src.len()<n { return Err("shape"); }
    let (a,b)=src.split_at(n);
    *src=b;
    Ok(a)
}
fn d(x:&[u8])->D{D::from_array(x.try_into().unwrap())}
fn u32be(x:&[u8])->usize{u32::from_be_bytes(x.try_into().unwrap()) as usize}
fn u64be(x:&[u8])->u64{u64::from_be_bytes(x.try_into().unwrap())}
fn key(bank:&[u8])->D{D::of_parts(&[b"HTW1",bank])}
fn scope(h:&[u8])->D{
    let encoder=D::of_parts(&[b"stream:encoder",&h[48..80],ROUTES]);
    D::of_parts(&[b"stream:scope",&h[..80],encoder.as_array()])
}

// Re-evaluate only points in the support of the edited block matrix.
fn prediction(bank:&[u8],token:u8,seq:usize)->Result<Vec<u8>,&'static str>{
    let mut values=[0i64;7];
    let mut offset=usize::from(token>>4)*140;
    for score in &mut values {
        for j in 0..5 {
            let w=i32::from_be_bytes(bank[offset..offset+4].try_into().unwrap());
            let x=if j==0 || (token>>(j-1)) & 1 == 1 {1} else {-1};
            *score+=i64::from(w)*x;
            offset+=4;
        }
        valid(score.abs()<=8*(1<<24),"range")?;
    }
    let m=*values.iter().max().unwrap();
    let mut route=0;
    if m>0 && values.iter().filter(|&&s|s==m).count()==1 {
        route=values.iter().position(|v|*v==m).unwrap() as u8+1;
    }
    let mut bytes=(seq as u64).to_be_bytes().to_vec();
    bytes.extend([route,0,0,0]);
    for v in values {bytes.extend((v as i32).to_be_bytes());}
    Ok(bytes)
}

fn verify(data:&[u8])->Result<Vec<u8>,&'static str>{
    let mut r=data;
    let retained=d(take(&mut r,32)?);
    let body=r;
    let h=take(&mut r,14)?;
    valid(&h[..4]==b"HCM1" && (1..=2).contains(&h[4]),"mode")?;
    let authority=AuthorityPosture::try_from_wire_bytes(&h[5..6]).map_err(|_|"authority")?;
    let n=u32be(&h[6..10]);
    let k=u32be(&h[10..14]);
    valid((1..=MAX).contains(&n) && k<=n,"split")?;
    let link=d(take(&mut r,32)?);
    valid(link.is_zero()==(h[4]==1),"link")?;
    let banks=[take(&mut r,BANK)?,take(&mut r,BANK)?];
    let tokens=take(&mut r,n)?;
    let f=[take(&mut r,112+40*n)?,take(&mut r,112+40*n)?];
    let index=[take(&mut r,456)?,take(&mut r,456)?];
    let checkpoints=[take(&mut r,492)?,take(&mut r,492)?];
    let expected_target=d(take(&mut r,32)?);
    valid(r.is_empty(),"shape")?;
    let anchor=D::of_parts(&[b"HCM1:retained",hash(f[0]).as_array(),hash(index[0]).as_array(),
        hash(checkpoints[0]).as_array(),hash(tokens).as_array()]);
    valid(retained==anchor,"retained")?;
    for j in 0..2 {
        let frame=f[j];
        valid(&frame[..4]==b"HCF1" && u32be(&frame[4..8])==n &&
            hash(&frame[..80+40*n])==d(&frame[80+40*n..]),"frame")?;
        let parent=d(&frame[16..48]);
        valid(key(banks[j])==d(&frame[48..80]) && parent!=key(banks[j]) && !parent.is_zero(),"identity")?;
    }
    let g=u64be(&f[0][8..16]);
    let next=u64be(&f[1][8..16]);
    valid(g>0 && g.checked_add(1)==Some(next) && f[1][16..48]==f[0][48..80],"generation")?;
    valid((f[0][16..48]==f[1][48..80])==(h[4]==2),"direction")?;
    let mut changed=0u32;
    for (i,&t) in tokens.iter().enumerate(){
        let start=80+40*i;
        let a=&f[0][start..start+40];
        let b=&f[1][start..start+40];
        valid(u64be(&a[..8])==(i+1) as u64 && u64be(&b[..8])==(i+1) as u64,"order")?;
        valid(a[9..12]==[0,0,0] && b[9..12]==[0,0,0],"authority")?;
        let pos=usize::from(t>>4)*140;
        if banks[0][pos..pos+140]==banks[1][pos..pos+140] {
            valid(a==b,"unaffected")?;
        } else {
            valid(i>=k,"support")?;
            valid(prediction(banks[1],t,i+1)?.as_slice()==b,"changed")?;
            changed+=1;
        }
        valid(i!=k || a!=b,"first")?;
    }
    for j in 0..2 {
        let receipt=index[j];
        let cp=checkpoints[j];
        let identity=scope(f[j]);
        valid(&receipt[..4]==b"HCI1" && d(&receipt[4..36])==identity && u32be(&receipt[36..40])==n,"index")?;
        valid(&cp[..4]==b"HCP1" && d(&cp[4..36])==hash(&f[j][..80+40*k])
            && &cp[36..40]==b"HCI1" && d(&cp[40..72])==identity && u32be(&cp[72..76])==k,"checkpoint")?;
    }
    let candidate=D::of_parts(&[b"HCM1:expected",hash(f[1]).as_array(),
        hash(index[1]).as_array(),hash(checkpoints[1]).as_array()]);
    valid(candidate==expected_target,"target")?;
    let target=scope(f[1]);
    let profile=CellCapabilityProfileV1{
        role:CellRoleV1::Evaluator, observation_schema_digest:hash(b"HCM1"),
        output_schema_digest:hash(b"HMR1"), state_schema_digest:hash(b"HCI1"),
        input_port_digest:hash(b"HTW1"),output_port_digest:hash(b"HCF1"),
        termination_port_digest:hash(b"HCP1"),owner_module:StableId::new("hepta.resume").unwrap(),
        persistence_class:CellPersistenceClassV1::Checkpointed,
        update_mode:CellUpdateModeV1::InferenceOnly,fallback_role:None,
        objective_digest:hash(b"rebind"),resource_budget_digest:hash(b"100000"),
        evaluation_profile_digest:target,authority,
    };
    let frontier=hash(body);
    let evidence=D::of_parts(&[b"HCM1:evidence",retained.as_array(),link.as_array(),hash(tokens).as_array()]);
    let receipt=CellStepReceiptV1{
        cell_id:StableId::new("hepta.resume:evaluator").unwrap(),
        generation:Generation::new(next).map_err(|_|"generation")?,scope_digest:target,
        role:CellRoleV1::Evaluator, capability_digest:profile.content_digest().map_err(|_|"profile")?,
        input_frontier_digest:frontier,state_predecessor_digest:hash(index[0]),
        state_successor_digest:hash(index[1]),output_digest:hash(checkpoints[1]),
        uncertainty_ppm:1_000_000,ood_ppm:1_000_000,
        resource_receipt_digest:D::of_parts(&[&h[6..14],&changed.to_be_bytes()]),
        evidence_digest:evidence,status:CellStepStatusV1::Accepted,authority,
    };
    let mut result=b"HMR1".to_vec();
    result.extend(frontier.as_array());
    result.extend(receipt.content_digest().map_err(|_|"receipt")?.as_array());
    result.extend(changed.to_be_bytes());
    Ok(result)
}
fn main(){
    let mut data=Vec::new();
    if io::stdin().take(8_110_000).read_to_end(&mut data).is_ok() {
        match verify(&data){
            Ok(bytes)=>io::stdout().write_all(&bytes).unwrap(),
            Err(reason)=>println!("REJECT {reason} DENY_ALL"),
        }
    }
}
