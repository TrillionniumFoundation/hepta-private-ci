// Independent finite model. No ledger I/O, signing, authentication or time source.
export function creditModel(){
  const check=x=>{if(!x)throw Error("model disagreement")}
  function canonical(pairs,r,t){
    if(!pairs.length||pairs.length>256)return null
    const rows=pairs.slice().sort((x,y)=>x[0]-y[0])
    let s=BigInt(r)
    for(let j=0;j<rows.length;j++){
      if(j&&rows[j][0]===rows[j-1][0])return null
      s+=BigInt(rows[j][1])
    }
    return s===BigInt(t)?rows.map(([id,x])=>id+"="+x).join(",")+";"+r+";"+t:null
  }
  // Double-check with a direct four-entry allocation table and exact small sums.
  const groups=new Map(),pairs=[]
  let all=0,valid=0,badSum=0,repeated=0
  function enumerate(depth){
    if(depth){
      const slots=[null,null,null,null]
      let repeat=false,total=0
      for(const [id,v] of pairs){
        if(slots[id]!==null)repeat=true
        slots[id]=v
        total+=v
      }
      for(let r=-1;r<=1;r++)for(let t=-5;t<=5;t++){
        all++
        const k=canonical(pairs,r,t)
        if(repeat){repeated++;check(k===null);continue}
        if(total+r!==t){badSum++;check(k===null);continue}
        valid++
        const sig=JSON.stringify([slots,r,t]),g=groups.get(k)??{sig,count:0,depth}
        check(k!==null&&g.sig===sig)
        g.count++
        groups.set(k,g)
      }
    }
    if(depth===4)return
    for(let i=0;i<4;i++)for(let v=-1;v<=1;v++){
      pairs.push([i,v]);enumerate(depth+1);pairs.pop()
    }
  }
  enumerate(0)
  const sizes=[0,0,0,0,0]
  for(const g of groups.values()){
    check(g.count===[1,1,2,6,24][g.depth])
    sizes[g.depth]++
  }
  check(groups.size===3*(4**4-1))
  const hi=2n**63n-1n,lo=-(2n**63n)
  const cap=Array.from({length:256},(_,i)=>[i,i<128?hi:lo])
  check(canonical(cap,128,0)!==null&&canonical(cap,127,0)===null)
  check(canonical([],0,0)===null&&canonical([...cap,[256,0]],128,0)===null)
  check(canonical(cap,128,0)===canonical(cap.slice().reverse(),128,0))
  // Same durable, unsealed segment. Equal-sequence hash consistency is given
  // as a Boolean. A poisoned owner cannot answer even a missing lookup.
  const outcomes={error:0,none:0,ack:0,pending:0}
  function actual(n,w,match,poison,id,exact){
    if(poison||w>n||n-w>1||!match)return "error"
    if(id>n)return "none"
    if(!exact)return "error"
    return id<=w?"ack":"pending"
  }
  for(let n=0;n<=6;n++)for(let w=0;w<=7;w++)
  for(const match of [false,true])for(const poison of [false,true])
  for(let id=1;id<=7;id++)for(const exact of [false,true]){
    const records=Array.from({length:n},(_,i)=>i+1)
    const acknowledged=records.slice(0,w)
    const missing=records.slice(w)
    let expect="error"
    if(!poison&&match&&acknowledged.length===w&&missing.length<=1){
      if(!records.includes(id))expect="none"
      else if(exact)expect=acknowledged.includes(id)?"ack":"pending"
    }
    const got=actual(n,w,match,poison,id,exact)
    check(got===expect)
    outcomes[got]++
  }
  return {all,valid,badSum,repeated,groups:groups.size,sizes,extremes:5,outcomes}
}

export function sourceCheck(base,src){
  const check=(x,m)=>{if(!x)throw Error(m)}
  const between=(s,a,b)=>{
    const i=s.indexOf(a),j=s.indexOf(b,i+a.length)
    check(i>=0&&j>=0,a)
    return s.slice(i,j)
  }
  const before=base["causal_v2.rs"],after=src["causal_v2.rs"],body=src["credit_canonical.rs"]
  const pure=between(before,"    require_digest(batch.support_digest","\n}\n")
  check(body.endsWith(pure+"\n}\n"),"canonical body")
  check(after.includes("batch.allocator.validate(now)?;\n    credit_canonical::canonical_credit_batch(batch)\n}"),"live order")
  check(body.indexOf("if batch.allocations.len() > MAX_CREDIT_ALLOCATIONS {")>=0&&
    body.indexOf("batch.allocations.len()")<body.indexOf("batch.clone()"),"bounded copy")
  const w=src["production.rs"],ledger=src["ledger.rs"]
  const fields=[...between(src["model.rs"],"pub struct CreditAllocationBatchRecordV2","\n}")
    .matchAll(/^    pub (\w+):/gm)].map(m=>m[1])
  const setter=s=>[...s.matchAll(/^            (\w+):/gm)].map(m=>m[1])
  const method=between(src["historical_append.rs"],"    pub fn historical_credit_receipt(","    fn historical_record(")
  const live=between(w,"let event = LedgerEvent::CreditBatchV2(","self.commit(")
  check(fields.length===15&&String(setter(live))===String(fields)&&String(setter(method))===String(fields),"event fields")
  const serialized=between(ledger,"fn push_credit_batch(","\n}")
  for(const field of fields)check(serialized.includes("value."+field),"serialization "+field)
  for(const key of ["self.historical_record(&batch.batch_id)?","record.predecessor_chain_digest != expected_predecessor",
    "evidence.role != LearningEvidenceRoleV1::CreditAllocator","evidence.principal_id != original.allocator_id",
    "evidence.principal_id != batch.allocator.principal_id","historical_credit_digest(batch)?",
    "credit_batch_signing_payload_v2(batch, digest)","evidence.payload_digest != Digest32::of_bytes(&payload)",
    "allocator_controller_id: original.allocator_controller_id.clone()","authentication_digest: signed_evidence_digest(evidence)",
    "self.historical_receipt(record, witness, LedgerEvent::CreditBatchV2(expected))"])check(method.includes(key),key)
  check(!/(&mut self|\.commit\(|\.advance\(|\bnow\b|finalize_credit_batch|\.append_)/.test(method),"read-only surface")
  check(src["historical_append.rs"].split("    fn historical_record(")[1]===
    base["historical_append.rs"].split("    fn historical_record(")[1],"shared implementation")
  check(src["historical_append_tests.rs"].replaceAll("pub(super) ","")===base["historical_append_tests.rs"],"fixture")
  check(src["production_tests.rs"].startsWith(base["production_tests.rs"]),"tests")
  check(ledger.includes("normalize_event(&mut event)?;")&&ledger.includes(".sort_by_key(|allocation| allocation.target_artifact_id.clone());"),"canonical event")
  const tests=[...src["historical_credit_tests.rs"].matchAll(/#\[test\]\nfn (\w+)\(/g)].map(m=>m[1])
  check(tests.length===6,"tests")
  return {fields,pureBytes:pure.length,tests}
}

export function rejectChanges(base,src){
  const changes=[
    ["causal_v2.rs","batch.allocator.validate(now)?;",""],
    ["credit_canonical.rs","conserved !=","conserved =="],
    ["credit_canonical.rs","if batch.allocations.len() >","if batch.allocations.len() >="],
    ["historical_append.rs","evidence.principal_id != batch.allocator.principal_id","false"],
    ["historical_append.rs","allocator_controller_id: original.allocator_controller_id.clone()","allocator_controller_id: original.allocator_id.clone()"],
    ["historical_append.rs","    fn historical_record(","    fn historical_record( "],
    ["historical_append.rs","let digest = historical_credit_digest(batch)?;","let digest = Digest32::ZERO;"],
    ["historical_append.rs","let expected = CreditAllocationBatchRecordV2 {","let expected = CreditAllocationBatchRecordV2 {\n            unexpected: 0,"]
  ]
  let n=0
  for(const [k,a,b] of changes){
    const changed={...src,[k]:src[k].replace(a,b)}
    if(src[k]===changed[k])throw Error("missing fixture text")
    try{sourceCheck(base,changed)}catch{n++;continue}
    throw Error("missed change "+k+" "+a)
  }
  return n
}
