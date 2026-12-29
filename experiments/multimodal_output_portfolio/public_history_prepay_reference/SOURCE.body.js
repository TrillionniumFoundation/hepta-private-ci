"use strict";
let consumed=false;
return function runPublicHistoryPrepayReference(){
 if(consumed)throw new Error("REFERENCE_ALREADY_CONSUMED");consumed=true;
 const counters={checks:0,fraction_operations:0,nodes:0,membership_references:0};
 const caps={checks:256,fraction_operations:30000,fraction_bits:1024,nodes:4096,rows:64,events_per_row:32};
 const cases=[],rejections=[];
 let complete=false,first_error=null,current_case="setup";
 const reject=code=>{throw new Error(code);},abs=a=>a<0n?-a:a;
 function q(n,d=1n){
  if(++counters.fraction_operations>caps.fraction_operations)reject("FRACTION_WORK_CAP");
  n=BigInt(n);d=BigInt(d);if(d===0n)reject("ZERO_DENOMINATOR");if(d<0n){n=-n;d=-d;}
  let a=abs(n),b=d;while(b){const t=a%b;a=b;b=t;}n/=a;d/=a;
  if(abs(n).toString(2).length>caps.fraction_bits||d.toString(2).length>caps.fraction_bits)reject("FRACTION_BITS_CAP");
  return[n,d];
 }
 const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>q(a[0]*b[1],a[1]*b[0]);
 const cmp=(a,b)=>{const n=a[0]*b[1]-b[0]*a[1];return n<0n?-1:n>0n?1:0;};
 const shown=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]),eq=(a,b)=>cmp(a,b)===0;
 function check(ok,label){if(++counters.checks>caps.checks)reject("CHECK_CAP");if(!ok)reject("ASSERT:"+label);}
 function pow(a,n){if(!Number.isInteger(n)||n<0||n>9)reject("DURATION_DOMAIN");let r=q(1);for(let i=0;i<n;i++)r=mul(r,a);return r;}
 function phi(e,m){
  if(cmp(e,q(1))<0||cmp(m,q(-4))<0||cmp(m,q(0))>0)reject("FLOW_DOMAIN");
  return div(mul(mul(q(4),e),m),add(q(4),mul(sub(q(1),e),m)));
 }
 function mean(xs){if(!xs.length)reject("ZERO_MASS");return div(xs.reduce(add,q(0)),q(xs.length));}
 function event(tick,ordinal,phase,label,fee=0){return{tick,ordinal,phase,label,fee};}
 function row(id,gross,events,complete=true){return{sample_id:id,evidence:"evidence:"+id,gross,events,complete};}
 const late=[
  row("A",-1,[event(1,0,"payment","prepay.done",0),event(1,1,"service","service.start"),event(2,0,"ack","output.ack")]),
  row("B",-2,[event(1,0,"mark","still.pending"),event(3,0,"payment","prepay.done",1),event(3,1,"service","service.start"),event(4,0,"ack","output.ack")])
 ];
 const early=late.map(r=>({...r,events:[event(0,1,"mark","declared.initial."+r.sample_id),...r.events]}));
 function prepare(rows,c0=0){
  if(!Array.isArray(rows)||!rows.length||rows.length>caps.rows)reject("ROW_DOMAIN");
  if(!Number.isInteger(c0)||c0<0||c0>4)reject("COST_DOMAIN");
  const ids=new Set(),evidence=new Set(),nets=[],final_costs=[];
  for(const r of rows){
   if(typeof r.sample_id!=="string"||!r.sample_id||r.sample_id.length>64||ids.has(r.sample_id))reject("SAMPLE_ID");
   if(typeof r.evidence!=="string"||!r.evidence||r.evidence.length>128||evidence.has(r.evidence))reject("EVIDENCE");
   ids.add(r.sample_id);evidence.add(r.evidence);
   if(r.complete!==true)reject("INCOMPLETE_ROW");
   if(!Array.isArray(r.events)||!r.events.length||r.events.length>caps.events_per_row)reject("EVENT_SHAPE");
   let previous={tick:0,ordinal:0},cost=c0,payments=0,acks=0;
   for(let k=0;k<r.events.length;k++){
    const e=r.events[k];
    if(!Number.isInteger(e.tick)||e.tick<0||e.tick>11||!Number.isInteger(e.ordinal)||e.ordinal<0||e.ordinal>65535)reject("INSTANT_DOMAIN");
    if(e.tick<previous.tick||(e.tick===previous.tick&&e.ordinal<=previous.ordinal))reject("EVENT_ORDER");
    if(e.tick>previous.tick&&e.ordinal!==0)reject("ORDINAL_RESET");
    if(e.tick-previous.tick>9)reject("DURATION_DOMAIN");
    if(!["mark","payment","service","ack"].includes(e.phase)||typeof e.label!=="string"||!e.label||e.label.length>64)reject("PUBLIC_EVENT");
    if(!Number.isInteger(e.fee)||e.fee<0||e.fee>4||(e.phase!=="payment"&&e.fee!==0))reject("EVENT_FEE");
    if(e.phase==="payment"&&++payments>1)reject("REPEATED_PREPAYMENT");
    cost+=e.fee;if(cost>4)reject("COST_DOMAIN");
    if(e.phase==="ack"&&(++acks!==1||k!==r.events.length-1))reject("ACK_ORDER");
    previous=e;
   }
   if(acks!==1||!Number.isInteger(r.gross)||r.gross-cost < -4||r.gross-cost > 0)reject("TERMINAL_DOMAIN");
   nets.push(q(r.gross-cost));final_costs.push(cost);
  }
  return{rows,nets,final_costs};
 }
 function evaluate(rows,clock=q(2),c0=0){
  const source=prepare(rows,c0),memberships=[],node_start=counters.nodes,reference_start=counters.membership_references;
  function visit(indices,depth,at,prefix){
   if(++counters.nodes>caps.nodes)reject("NODE_CAP");
   counters.membership_references+=indices.length;
   memberships.push({prefix,original_indices:indices.slice()});
   const finished=indices.filter(i=>source.rows[i].events.length===depth);
   if(finished.length){
    if(finished.length!==indices.length)reject("AMBIGUOUS_TERMINAL");
    return mean(indices.map(i=>source.nets[i]));
   }
   const first=source.rows[indices[0]].events[depth],groups=new Map();
   for(const i of indices){
    const e=source.rows[i].events[depth];
    if(e.tick!==first.tick||e.ordinal!==first.ordinal)reject("NEXT_PUBLIC_INSTANT_MISMATCH");
    // The key excludes sample ID, evidence and private gross.
    const key=JSON.stringify([e.tick,e.ordinal,e.phase,e.label,e.fee]);
    if(!groups.has(key))groups.set(key,[]);groups.get(key).push(i);
   }
   const seen=new Set();let sum=q(0),mass=0;
   for(const[key,child]of groups){
    for(const i of child){if(seen.has(i))reject("DUPLICATE_MEMBERSHIP");seen.add(i);}
    const value=visit(child,depth+1,first,prefix.concat([key]));
    sum=add(sum,mul(q(child.length),value));mass+=child.length;
   }
   if(mass!==indices.length||seen.size!==indices.length)reject("MASS_CONSERVATION");
   return phi(pow(clock,first.tick-at.tick),div(sum,q(mass)));
  }
  const value=visit(rows.map((_,i)=>i),0,{tick:0,ordinal:0},[]);
  return{value,original_sample_count:rows.length,final_costs:source.final_costs,memberships,
   nodes:counters.nodes-node_start,membership_references:counters.membership_references-reference_start};
 }
 try{
 current_case="random-prepay";
 const l=evaluate(late),e=evaluate(early);
 check(eq(l.value,q(-68,21)),"late");
 check(eq(e.value,q(-152,49)),"early");
 check(eq(sub(e.value,l.value),q(20,147)),"disclosure-gap");
 const wrong_mean=phi(q(8),q(-2));
 check(eq(wrong_mean,q(-32,9)),"wrong-mean-duration");
 check(!eq(wrong_mean,l.value)&&!eq(wrong_mean,e.value),"mean-duration-distinct");
 check(JSON.stringify(l.final_costs)==="[0,1]"&&JSON.stringify(e.final_costs)==="[0,1]","fees-once");
 check(l.original_sample_count===2&&e.original_sample_count===2&&l.membership_references>2,"membership-not-new-samples");
 cases.push({name:"random-prepay",late:shown(l.value),early:shown(e.value),gap:shown(sub(e.value,l.value)),
  wrong_mean:shown(wrong_mean),late_nodes:l.nodes,early_nodes:e.nodes,
  late_membership_references:l.membership_references,early_membership_references:e.membership_references,original_samples:2});
 current_case="rational-clock-profiles";
 const profiles=[];
 for(const clock of[q(1),q(17,16),q(3,2),q(2)]){
  current_case="clock:"+shown(clock);
  const a=evaluate(late,clock),b=evaluate(early,clock);
  const analytic_late=phi(clock,mean([phi(clock,q(-1)),phi(pow(clock,3),q(-3))]));
  const analytic_early=mean([phi(pow(clock,2),q(-1)),phi(pow(clock,4),q(-3))]);
  check(eq(a.value,analytic_late)&&eq(b.value,analytic_early),"whole-tree-vs-closed-expression");
  check(eq(clock,q(1))?eq(a.value,b.value):cmp(b.value,a.value)>0,"strict-convex-disclosure-order");
  profiles.push({clock:shown(clock),late:shown(a.value),early:shown(b.value),gap:shown(sub(b.value,a.value))});
 }
 cases.push({name:"declared-rational-clock-profiles",profiles,canonical_p0_clock_claim:false});
 current_case="hidden-source-membership";
 const hidden=[row("H1",-1,[event(1,0,"ack","same.public.ack")]),row("H2",-3,[event(1,0,"ack","same.public.ack")])];
 const hm=evaluate(hidden),hmReverse=evaluate([...hidden].reverse());
 check(eq(hm.value,phi(q(2),q(-2)))&&eq(hm.value,hmReverse.value),"hidden-row-mixture-before-flow");
 check(hm.nodes===2&&hm.memberships[1].original_indices.length===2,"private-ids-do-not-split");
 const illegal=mean([phi(q(2),q(-1)),phi(q(2),q(-3))]);
 check(cmp(illegal,hm.value)>0,"hidden-row-separate-flow-leaks");
 const action_a=mean([q(-1),q(-3)]),action_b=mean([q(-3),q(-1)]);
 check(eq(action_a,q(-2))&&eq(action_b,q(-2))&&cmp(q(-1),action_a)>0,"public-action-vs-private-oracle");
 cases.push({name:"hidden-source-membership",value:shown(hm.value),illegal_private_flow:shown(illegal),
  public_best_action:"-2",illegal_private_selector:"-1",memberships:hm.memberships});
 current_case="zero-tick";
 const zero=[row("Z",-2,[event(0,1,"payment","prepay.done",1),event(0,2,"service","service.start"),event(0,3,"ack","output.ack")])];
 const z=evaluate(zero);
 check(eq(z.value,q(-3))&&z.nodes===4&&z.final_costs[0]===1,"zero-tick-keeps-order-fee-and-nodes");
 check(eq(phi(q(2),q(-3)),q(-24,7))&&!eq(z.value,phi(q(2),q(-3))),"invented-tick-changes-value");
 cases.push({name:"zero-tick",value:shown(z.value),wrong_added_tick:"-24/7",wrong_double_fee:"-4",nodes:z.nodes,original_samples:1});
 current_case="known-wait-semigroup";
 const split=late.map(r=>({...r,events:r.events.slice()}));
 split[1].events.splice(1,0,event(2,0,"mark","deterministic.pending"));
 check(eq(evaluate(split).value,l.value),"split-known-wait-semigroup");
 function expectRejected(name,rows,code){
  current_case="reject:"+name;
  let error=null;try{evaluate(rows);}catch(e){error=e.message;}
  rejections.push({name,expected:code,actual:error});check(error===code,"rejection:"+name);
 }
 expectRejected("unknown-row-retained",late.map((r,i)=>({...r,complete:i===0})),"INCOMPLETE_ROW");
 expectRejected("duplicate-source-id",[late[0],{...late[1],sample_id:"A"}],"SAMPLE_ID");
 expectRejected("duplicate-evidence",[late[0],{...late[1],evidence:"evidence:A"}],"EVIDENCE");
 expectRejected("unannounced-private-duration",[late[0],{...late[1],events:late[1].events.slice(1)}],"NEXT_PUBLIC_INSTANT_MISMATCH");
 expectRejected("zero-tick-ordinal-backtrack",[row("bad",-2,[event(0,1,"payment","prepay.done",1),event(0,1,"ack","output.ack")])],"EVENT_ORDER");
 expectRejected("double-prepay",[row("bad",-1,[event(0,1,"payment","prepay.done",1),event(0,2,"payment","prepay.done",1),event(0,3,"ack","output.ack")])],"REPEATED_PREPAYMENT");
 expectRejected("empty-source",[],"ROW_DOMAIN");
 complete=true;current_case="complete";
 }catch(error){first_error={name:error.name,message:error.message};}
 return{schema:"hepta.public-history-prepay-exact-reference.v2",complete,first_error,current_case,
  scope:"Declared finite rational-clock examples only; no physical-law inference, native Q32 claim, model run, source admission or deployment.",
  cases,rejections,counters,caps,reference_entry_calls:1,model_calls:0,native_calls:0,H_calls:0};
};
