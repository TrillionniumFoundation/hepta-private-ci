// ES-module tests. Pass the parsed fact_port/guard.weights.json to runRepairTests().
import {makeRepair} from "./repair.js";
import {makeOrgan} from "../web_organ/organ.js";
const records={"prior":{"groups":[[[4,50,5]]],"labels":["Ada","Old Site","Root Kit","Spare","Thin"],"lex":"06e7cd7bbb7335e088549600cbe5cfd7e6f03e5802b12a5bffa454936e39c54d","prior":[[1,108,2],[3,50,1]],"schema":"Hepta.Fact.1"},"empty":{"groups":[],"labels":["Ada","Old Site","Root Kit"],"lex":"5964c5f422290b4b654b3bbe17d96cf938b1c631a10087a1f0e4495f716bd927","prior":[[1,108,2],[3,50,1]],"schema":"Hepta.Fact.1"},"sole":{"groups":[[[1,108,3]]],"labels":["Ada","New Site","Old Site","Root Kit"],"lex":"53635fb34fb45eee5496ab30becda44fe29df69e06a342c089f6a504332ee172","prior":[[1,108,2],[4,50,1]],"schema":"Hepta.Fact.1"},"paired":{"groups":[[[1,108,2],[3,50,1]]],"labels":["Ada","Old Site","Root Kit"],"lex":"5964c5f422290b4b654b3bbe17d96cf938b1c631a10087a1f0e4495f716bd927","prior":[],"schema":"Hepta.Fact.1"},"dupe":{"groups":[[[1,108,2]],[[1,108,2],[4,50,5]]],"labels":["Ada","Old Site","Root Kit","Spare","Thin"],"lex":"06e7cd7bbb7335e088549600cbe5cfd7e6f03e5802b12a5bffa454936e39c54d","prior":[[3,50,1]],"schema":"Hepta.Fact.1"},"collateral":{"groups":[[[1,108,3]]],"labels":["Ada","June","Old Site","Root Kit"],"lex":"24aba14cf3b3a3868c0dfd749bbc99d477b6aca9d40055e35e17997e83c26e10","prior":[[3,169,2],[4,50,1]],"schema":"Hepta.Fact.1"}};

export function runRepairTests(guard){
  let checks=0;
  const insist=(ok,why)=>{checks++;if(!ok)throw Error(why)};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const call=(h,msg)=>{
    const x=h.dispatch(msg);
    insist(x.authority==="DENY_ALL"&&x.external_actions===0,"scope");
    return x;
  };
  const state=h=>call(h,{op:"state"}).state;
  const ask=(h,text)=>call(h,{op:"query",text}).answer;
  function edit(h,edge,verify,retain=[],extra={}){
    return call(h,{op:"correct",authorized:true,expected:state(h),edge,verify,retain,...extra});
  }
  function restore(h){return call(h,{op:"revert",authorized:true,expected:state(h)})}
  function refused(h,reason,attempt) {
    const initial=state(h),r=attempt();
    insist(r.status==="rejected"&&r.reason===reason,"expected "+reason+", got "+r.reason);
    insist(same(state(h),initial),"failed plan changed committed state");
    return r;
  }
  const q="Who is the CEO of the employer of Arin Field?";
  const no="Who is the CEO of Arin Field?";
  const cn="「青禾手册」的作者的雇主的首席执行官是谁？";
  const money="Which currency is used in the country of the headquarters of the developer of Cloud Recorder?";
  const edge=["Lumen Works","P169","Mira Lake","Rowan Sky"];
  const edge2=["栖林工坊","P169","宁知松","季雨"];
  const h=makeRepair(guard),initial=state(h);
  insist(ask(h,q)==="Mira Lake"&&ask(h,no)===null,"root");
  refused(h,"no_permission",()=>edit(h,edge,[q],[],{authorized:false}));
  refused(h,"unknown_or_stale_edge",()=>edit(h,[...edge.slice(0,2),"Unknown",edge[3]],[q]));
  refused(h,"no_before_witness",()=>edit(h,edge,[no]));
  refused(h,"not_authorized_program",()=>edit(h,edge,[cn]));
  refused(h,"alias_collision",()=>edit(h,[...edge.slice(0,3),"Mira lake"],[q]));
  refused(h,"obligations",()=>edit(h,edge,[]));
  refused(h,"no_history",()=>restore(h));
  const held=refused(h,"retention_failure",()=>edit(h,edge,[q],[q]));
  insist(held.attempts[0].discardUndos===2&&held.attempts[0].discardVerified,"failed check undo");
  const zero=edit(h,[...edge.slice(0,3),edge[2]],[q],[cn]);
  insist(zero.status==="unchanged"&&zero.forks===0&&zero.writes===0&&same(initial,state(h)),"no-op");
  const first=edit(h,edge,[q],[cn,money,no]);
  insist(first.status==="corrected"&&first.forks===1&&first.writes===2,"first");
  insist(first.state.id==="16dbe983fa1f7f221fc6e762da57d89ca62ab286d039f6ab678a7bbc88590c92","published identity");
  insist(ask(h,q)==="Rowan Sky"&&ask(h,no)===null&&ask(h,money)==="Silver Mark","first target");
  refused(h,"stale",()=>edit(h,edge2,[cn],[],{expected:initial}));
  const next=edit(h,edge2,[cn],[q,money]);
  insist(next.status==="corrected"&&next.forks===0&&next.writes===2,"reuse branch");
  insist(ask(h,cn)==="季雨"&&ask(h,q)==="Rowan Sky","commit two");
  refused(h,"stale",()=>call(h,{op:"revert",expected:first.state,authorized:true}));
  const b=restore(h);
  insist(b.status==="reverted"&&b.state.id===first.state.id&&b.state.epoch===6&&ask(h,cn)==="宁知松","restore second");
  const a=restore(h);
  insist(a.status==="reverted"&&a.undos===2&&a.state.id===initial.id&&a.state.epoch===8,"restore first");
  insist(ask(h,q)==="Mira Lake"&&ask(h,no)===null,"root back");
  refused(h,"stale",()=>edit(h,edge,[q],[],{expected:initial}));

  // Exhaust both authorized one-step edits and both two-step orders for the original fact.
  const probe=makeOrgan(guard);
  const index=guard.groups.findIndex(g=>g.some(([s,r,target])=>
      guard.labels[s-1]===edge[0]&&"P"+r===edge[1]&&guard.labels[target-1]===edge[2]));
  const add={op:"add",group:[[edge[0],edge[1],edge[3]]]},drop={op:"drop",index};
  const small=[];
  for(const order of [[add,drop],[drop,add]]){
    const lane="mode"+small.length;
    let head=call(probe,{op:"fork",lane:"parent",name:lane,expected:initial}).state;
    const terminal=[];
    for(const step of order){
      head=call(probe,{...step,lane,expected:head}).state;
      terminal.push(call(probe,{op:"query",text:q,lane,expected:head}).answer);
    }
    insist(same(terminal,[null,"Rowan Sky"])&&head.id===first.state.id,"minimal authorized plan");
    small.push({order:order.map(t=>t.op),terminal});
  }
  // Replay the discovered counterexample against the unprotected fact cell.
  const extra=money.replace(/\?$/," recently?");
  const shadow="Cloud Recorder recently";
  const raw=makeOrgan(guard);
  const lane="exposed";
  let v=call(raw,{op:"fork",lane:"parent",name:lane,expected:initial}).state;
  const rawQuestion=text=>call(raw,{op:"query",lane,text,expected:v}).answer;
  insist(rawQuestion(extra)==="Silver Mark"&&rawQuestion(money)==="Silver Mark","before overlap");
  v=call(raw,{op:"drop",lane,index:6,expected:v}).state;
  v=call(raw,{op:"add",lane,group:[["栖林工坊","P169",shadow]],expected:v}).state;
  insist(rawQuestion(cn)===shadow&&rawQuestion(money)==="Silver Mark"&&rawQuestion(extra)===null,"hidden regression");
  refused(h,"anchor_overlap",()=>edit(h,[...edge2.slice(0,3),shadow],[cn]));
  insist(ask(h,extra)==="Silver Mark","extra preserved");
  // A legitimate distinct record containing an old name is also conservatively refused.
  refused(h,"anchor_overlap",()=>edit(h,[...edge.slice(0,3),"Arin Field Junior"],[q]));

  const all={},t="「Root Kit」的作者的雇主是谁？",e=["Ada","P108","Old Site","New Site"];
  for(const [kind,fixture] of Object.entries(records)){
    const desk=makeRepair({...fixture,head:guard.head}),start=state(desk),before=ask(desk,t);
    const r=edit(desk,e,[t]);
    const out=ask(desk,t);
    if(kind==="empty")insist(r.status==="corrected"&&r.writes===1&&before===null,"activate prior");
    if(kind==="sole")insist(r.writes===2&&r.attempts.length===2&&r.attempts[0].plan==="drop"&&
       r.attempts[0].discardUndos===1&&r.attempts[0].discardVerified,"one-step loses witness");
    if(kind==="paired")insist(r.writes===2&&r.attempts[0].outcome==="passed","two-row transaction");
    const reasons={prior:"target_not_verified",dupe:"ambiguous_owner",collateral:"collateral_change"};
    if(reasons[kind])insist(r.status==="rejected"&&r.reason===reasons[kind],"negative "+kind);
    if(r.status==="corrected"){
      insist(out==="New Site","fixture result");
      const restored=restore(desk);
      insist(restored.status==="reverted"&&restored.state.id===start.id&&ask(desk,t)===before,"fixture reverted");
    }else insist(same(state(desk),start)&&before===out,"fixture isolation");
    all[kind]={before,out,status:r.status,reason:r.reason||null,attempts:r.attempts};
  }
  return {checks,small,zero:zero.writes,first,second:next,rollback:a,fixtures:all,shadowedRaw:true,blocked:true};
}
