//! Independent projection and scope verifier for two retained, label-free routing rows.
//! Anchors are supplied at compile time by a separate HPTC oracle.
#![forbid(unsafe_code)]
use std::io::{self,Read,Write};
use codex_hepta_types::*;

const N:usize=15_100;
const FRAME:usize=112+40*N;
const LOCK:&[u8;384]=include_bytes!("../anchors.bin");
const LUT:&[u8;64]=include_bytes!("../routes.bin");
type D=Digest32;
fn d(x:&[u8])->D{D::from_array(x.try_into().unwrap())}
fn h(x:&[u8])->D{D::of_bytes(x)}
fn pin(i:usize)->D{d(&LOCK[32*i..32*i+32])}
fn number(x:&[u8])->usize{u32::from_be_bytes(x.try_into().unwrap()) as usize}
fn expect(ok:bool,why:&'static str)->Result<(),&'static str>{if ok {Ok(())} else {Err(why)}}
fn take<'a>(buf:&mut &'a [u8],n:usize)->Result<&'a [u8],&'static str>{
    if buf.len()<n {return Err("shape");}
    let (piece,rest)=buf.split_at(n);
    *buf=rest;
    Ok(piece)
}

fn route(x:u8)->Result<u8,&'static str>{
    // Raw query/set order differs from HCF1 set/query order.
    match x as i8 {
        -1=>Ok(0), 0=>Ok(2), 1=>Ok(1), 2=>Ok(3),
         3=>Ok(5), 4=>Ok(4), 5=>Ok(6), 6=>Ok(7),
         _=>Err("code"),
    }
}

fn verify(data:&[u8])->Result<Vec<u8>,&'static str>{
    let mut rest=data;
    let meta=take(&mut rest,18)?;
    let dir=usize::from(meta[4]);
    expect(&meta[..4]==b"HLB1" && (1..=2).contains(&dir) && number(&meta[6..10])==N,"header")?;
    let posture=AuthorityPosture::try_from_wire_bytes(&meta[5..6]).map_err(|_|"grant")?;
    let link=d(take(&mut rest,32)?);
    expect(link==if dir==1 {D::ZERO} else {pin(11)},"link")?;
    let raw=[take(&mut rest,N)?,take(&mut rest,N)?];
    let frame=[take(&mut rest,FRAME)?,take(&mut rest,FRAME)?];
    let index=[take(&mut rest,456)?,take(&mut rest,456)?];
    let cp=[take(&mut rest,492)?,take(&mut rest,492)?];
    expect(rest.is_empty(),"shape")?;
    let k=raw[0].iter().zip(raw[1]).position(|(a,b)|a!=b).unwrap_or(N);
    let changes=raw[0].iter().zip(raw[1]).filter(|(a,b)|a!=b).count();
    expect(k==number(&meta[10..14]) && changes==number(&meta[14..18]),"cut")?;
    let origin=D::of_parts(&[b"HLO1:experiment-start",pin(0).as_array(),pin(3).as_array(),pin(1).as_array()]);
    let mut scope=D::ZERO;
    for i in 0..2 {
        let g=dir+i;
        let slot=(g-1)%2;
        let expected_parent=if g==1 {origin} else {pin(4-slot)};
        expect(h(raw[i])==pin(1+slot),"source")?;
        let body=frame[i];
        expect(&body[..4]==b"HCF1" && number(&body[4..8])==N &&
            h(&body[..FRAME-32])==d(&body[FRAME-32..]),"frame")?;
        expect(body[8..16]==(g as u64).to_be_bytes() &&
            d(&body[16..48])==expected_parent && d(&body[48..80])==pin(3+slot),"identity")?;
        let encoder=D::of_parts(&[b"stream:encoder",&body[48..80],LUT]);
        scope=D::of_parts(&[b"stream:scope",&body[..80],encoder.as_array()]);
        let mut bins=[0u32;8];
        for j in 0..N {
            let offset=80+40*j;
            let row=&body[offset..offset+40];
            let choice=route(raw[i][j])?;
            bins[choice as usize]+=1;
            expect(row[..8]==((j+1) as u64).to_be_bytes() && row[8]==choice &&
                   row[9..12]==[0,0,0],"row")?;
            for lane in 1..=7 {
                let at=8+4*lane;
                let value=if lane==choice as usize {1i32<<24} else {0};
                expect(row[at..at+4]==value.to_be_bytes(),"onehot")?;
            }
        }
        let idx=index[i];
        expect(&idx[..4]==b"HCI1" && d(&idx[4..36])==scope && number(&idx[36..40])==N &&
            h(idx)==pin(4+g),"index")?;
        for (j,&n) in bins.iter().enumerate(){
            expect(idx[40+4*j..44+4*j]==n.to_be_bytes(),"bucket")?;
        }
        let chk=cp[i];
        expect(&chk[..4]==b"HCP1" && d(&chk[4..36])==h(&body[..80+40*k]) &&
            &chk[36..40]==b"HCI1" && d(&chk[40..72])==scope && number(&chk[72..76])==k &&
            h(chk)==pin(7+g),"checkpoint")?;
    }
    expect(frame[0][80..80+40*k]==frame[1][80..80+40*k],"prefix")?;
    let cap=CellCapabilityProfileV1 {
        role:CellRoleV1::Evaluator,observation_schema_digest:h(b"HLB1"),
        output_schema_digest:h(b"HLR1"),state_schema_digest:h(b"HCI1"),
        input_port_digest:h(b"int8[65,15100]"),output_port_digest:h(b"HCF1"),
        termination_port_digest:h(b"HCP1"),owner_module:StableId::new("hepta.rebind").unwrap(),
        persistence_class:CellPersistenceClassV1::Checkpointed,update_mode:CellUpdateModeV1::InferenceOnly,
        fallback_role:None,objective_digest:h(b"offline-rebind"),
        resource_budget_digest:h(b"2/15100/40"),evaluation_profile_digest:scope,authority:posture,
    };
    let frontier=h(data);
    let receipt=CellStepReceiptV1 {
        cell_id:StableId::new("hepta.rebind:evaluator").unwrap(),
        generation:Generation::new((dir+1) as u64).map_err(|_|"generation")?,
        scope_digest:scope,role:CellRoleV1::Evaluator,capability_digest:cap.content_digest().map_err(|_|"capability")?,
        input_frontier_digest:frontier,state_predecessor_digest:h(index[0]),
        state_successor_digest:h(index[1]),output_digest:h(cp[1]),
        uncertainty_ppm:1_000_000,ood_ppm:1_000_000,resource_receipt_digest:h(&meta[6..]),
        evidence_digest:D::of_parts(&[pin(0).as_array(),h(raw[0]).as_array(),h(raw[1]).as_array(),link.as_array()]),
        status:CellStepStatusV1::Accepted,authority:posture,
    };
    let mut out=b"HLR1".to_vec();
    out.extend(frontier.as_array());
    out.extend(receipt.content_digest().map_err(|_|"receipt")?.as_array());
    out.extend((changes as u32).to_be_bytes());
    Ok(out)
}

fn main(){
    let mut bytes=Vec::new();
    if io::stdin().take(1_300_000).read_to_end(&mut bytes).is_ok() {
        match verify(&bytes){
            Ok(out)=>io::stdout().write_all(&out).unwrap(),
            Err(reason)=>println!("REJECT {reason} DENY_ALL"),
        }
    }
}
