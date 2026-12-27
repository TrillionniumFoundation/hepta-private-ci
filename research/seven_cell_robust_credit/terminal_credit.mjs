// Two successful enqueues, a single FIFO owner, at most one queued item,
// one possible reader loss and one possible irreversible admission close.
// Validity and witness persistence are separate inputs. No real I/O.
export function interleavings(){
  const block={W:["takeW","lockW","append","witness","finishW"],Q:["takeQ","lockQ","finishQ"]}
  const sample={},stats={W:0,Q:0},reply={},read={},cold={}
  let traces=0,noneThenCommit=0,noneAfterCommit=0,changed=0,lostCommit=0
  const inc=(o,k)=>o[k]=(o[k]||0)+1
  for(const first of ["W","Q"]){
    const second=first==="W"?"Q":"W"
    for(let slot=1;slot<=block[first].length;slot++){
      const body=["send"+first,...block[first].slice(0,slot),"send"+second,
                  ...block[first].slice(slot),...block[second]]
      // Loss is either absent or after the write was successfully queued but
      // before the response. Closure may also happen before the first send.
      const loss=[-1]
      for(let j=body.indexOf("sendW")+1;j<=body.indexOf("finishW");j++)loss.push(j)
      for(const dropped of loss)for(let close=0;close<=body.length;close++)
      for(const valid of [false,true])for(const sync of [false,true]){
        let open=true,recv=true,committed=false,ack=false,poison=false
        let w=false,q=false,observed=null,answer=null,write=null
        let queue="",running=""
        const trace=[]
        for(let i=0;i<body.length;i++){
          if(close===i){open=false;trace.push("close")}
          if(dropped===i){recv=false;trace.push("drop")}
          const op=body[i]
          trace.push(op)
          if(op.startsWith("send")){
            if(queue)throw Error("capacity")
            queue=op.slice(4)
          }else if(op.startsWith("take")){
            if(queue!==op.slice(4)||running)throw Error("serialization")
            running=queue;queue=""
            if(running==="W")w=open
            else q=open
          }else if(op==="lockW"){
            w=w&&open&&valid
          }else if(op==="append")committed=w
          else if(op==="witness"){ack=committed&&sync;poison=committed&&!sync}
          else if(op==="finishW"){
            running=""
            write=!committed?"no-write":!sync?"unacknowledged":open?"ack":"changed-with-receipt"
            if(!recv)write="lost"
          }else if(op==="lockQ"){
            q=q&&open
            observed=!q?"closed":poison?"poisoned":ack?"ack":"none"
          }else if(op==="finishQ"){
            running=""
            answer=!open&&observed==="none"?"closed":
              !open&&observed==="ack"?"changed-with-history":observed
          }
        }
        const after=!committed?"none":ack?"ack":"pending"
        const expectedCommit=valid&&close>body.indexOf("lockW")
        if(committed!==expectedCommit||ack!==(expectedCommit&&sync))throw Error("clock")
        if(committed&&answer==="none"){
          if(first==="Q"){noneThenCommit++;if(sync&&dropped<0&&close===body.length)sample.late??={trace,valid,sync,answer,after}}
          else noneAfterCommit++
        }
        if(answer==="ack"||answer==="changed-with-history"){
          if(first!=="W"||after!=="ack")throw Error("unsound history")
        }
        if(write==="lost"&&committed)lostCommit++
        if(write==="changed-with-receipt"){
          if(after!=="ack")throw Error("receipt")
          changed++
        }
        if(write==="unacknowledged"&&after!=="pending")throw Error("witness")
        traces++;stats[first]++;inc(reply,write);inc(read,answer);inc(cold,after)
      }
    }
  }
  if(!noneThenCommit||noneAfterCommit||!changed||!lostCommit)throw Error("coverage")
  return {traces,stats,reply,read,cold,noneThenCommit,noneAfterCommit,changed,lostCommit,sample}
}

export function inspectSource(src){
  const check=(ok,why)=>{if(!ok)throw Error(why)}
  const code=src["shared_terminal_runtime.rs"]
  const proto=src["shared_terminal_runtime_protocol.rs"]
  const owner=src["shared_terminal_runtime_credit.rs"]
  const cases=src["shared_terminal_runtime_credit_tests.rs"]
  const ordered=(fragment,steps)=>{
    let cursor=0
    for(const step of steps){
      const i=fragment.indexOf(step,cursor)
      check(i>=0,step)
      cursor=i+step.length
    }
  }
  ordered(proto,["    Credit {","    HistoricalCredit {","::Credit { batch, .. }",
    "::HistoricalCredit { batch, .. }","!(1..=256).contains(&batch.allocations.len())",
    "let (response, receive)",".try_send(Command { request, response })"])
  ordered(code,["owner: SharedTerminalRuntimeOwnerV1 {","drain_after_credit: false,",
    "host.require_learning_sink(&self.learning)","self.execute(command.request",
    "if inject_drain && result.is_ok()","state.mark_draining()?;",
    "if matches!(state.automation_admission_ready()", "LedgerAcknowledged(*receipt)",
    "HistoricalAppend(*receipt)","command.response.send(result)"])
  ordered(code,["Request::Credit {","credit::Operation::Append","Request::HistoricalCredit {","credit::Operation::Inspect"])
  ordered(owner,["self.learning\n            .with_writer(","Self::require_admission(state, cancellation)?;",
    "Operation::Append =>","NativeMilliseconds.now()?","writer.append_credit_batch(predecessor, batch, evidence, now)?",
    "Ok(Reply::Append","Operation::Inspect =>","writer.historical_credit_receipt(predecessor, &batch, evidence)?",
    "Ok(Reply::HistoricalAppend"])
  check(owner.split(".now()?").length===2,"clock count")
  check(!/LedgerWriter::|\.sign\(|\.commit\(|\.await/.test(owner),"ownership")
  const policy=src["intuition_policy.rs"]
  ordered(policy,["fn with_writer<T>","FnOnce(&mut LedgerWriter)","let mut writer","lock()","operation(&mut writer)"])
  ordered(policy,["#[path = \"shared_terminal_runtime_tests.rs\"]","mod shared_terminal_runtime_tests;"])
  ordered(src["shared_terminal_runtime_tests.rs"],["shared_terminal_runtime_credit_tests.rs","mod credit_tests;"])
  ordered(src["native_terminal_owners_test_support.rs"],["if self.principals.len() == 4 => 3",
    ".take(if credit { 4 } else { 3 })","LedgerWitnessStore::recover(","LedgerRecovery::Acknowledged",
    "DurableLedger::recover(","LedgerWriter::from_durable("])
  const names=Array.from(cases.matchAll(/#\[tokio::test\]\nasync fn (\w+)\(/g),
    m=>"intuition_policy::shared_terminal_runtime_tests::credit_tests::"+m[1])
  check(names.length===5&&!cases.includes("pretty_assertions"),"registration")
  return names
}

export function regress(src){
  let rejected=0
  for(const [file,a,b] of [
    ["protocol","!(1..=256)","!(1..=257)"],
    ["protocol","::HistoricalCredit { batch, .. }","::HistoricalCredit { .. }"],
    ["credit","Self::require_admission(state, cancellation)?;",""],
    ["credit","NativeMilliseconds.now()?","0"],
    ["credit","self.learning\n            .with_writer(","other.with_writer("],
    ["credit","predecessor, &batch","Digest32::ZERO, &batch"],
    ["credit","Operation::Inspect => {","Operation::Inspect => { let _ = clock.now()?;"],
    ["","LedgerAcknowledged(*receipt)","LedgerCommittedUnacknowledged(*receipt)"],
    ["tests","mod credit_tests;",""]
  ]){
    const n="shared_terminal_runtime"+(file?"_"+file:"")+".rs"
    const x={...src,[n]:src[n].replace(a,b)}
    if(x[n]===src[n])throw Error("mutation")
    try{inspectSource(x)}catch{rejected++;continue}
    throw Error("mutation accepted "+a)
  }
  return rejected
}
