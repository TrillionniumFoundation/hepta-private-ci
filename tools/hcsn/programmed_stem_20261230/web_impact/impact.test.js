// V8 regression harness. Inputs are synthetic and confined to a single in-memory function.
import {makeImpact} from "./impact.js";
import {fullAnchor} from "./full.js";

const endpoint={"op":"correct","authorized":true,"subject":"Arin Field","via":[108],"edge":["Lumen Works","P169","Mira Lake","P169","Rowan Sky"],"allowResolved":false,"retain":["「青禾手册」的作者的雇主的首席执行官是谁？","Who is the CEO of Arin Field?"]};
const relation={"op":"correct","authorized":true,"subject":"Silver Port","via":[17],"edge":["Cedar Union","P36","Cedar Centre","P37","Cedar Common"],"allowResolved":true,"retain":["Who is the CEO of the employer of Arin Field?","Which currency is used in the country of the headquarters of the developer of Cloud Recorder?"]};
const counterexamples=[{"groups":[[[1,38,3]],[[5,38,3]]],"labels":["Blue Land","North Hamlet","Silver","What","Yonder"],"lex":"a812f5d11d9303740f88385c4d4d30e137a741d43c36e534c54f4624b4b3270f","prior":[[2,17,1],[4,17,5]],"schema":"Hepta.Fact.1"},{"groups":[[[1,108,4]]],"labels":["Ada","June","New Site","Old Site","Root Kit"],"lex":"e52e6f4610c89cf9d2e5776341c038fa9869ffd248ac8ae4c4e993d451802018","prior":[[3,169,2],[4,169,2],[5,50,1]],"schema":"Hepta.Fact.1"},{"groups":[[[1,108,2]]],"labels":["Ada","Old Site","Root Kit"],"lex":"5964c5f422290b4b654b3bbe17d96cf938b1c631a10087a1f0e4495f716bd927","prior":[[1,108,2],[3,50,1]],"schema":"Hepta.Fact.1"},{"groups":[[[2,38,4]],[[6,36,1]]],"labels":["Amber","Blue Land","North Hamlet","Silver","What","Yonder"],"lex":"b88d295024bb0b1370e9af0229cf69eea58cf6636ced28dffff762a2784c341c","prior":[[3,17,2],[5,17,6]],"schema":"Hepta.Fact.1"}];
const changes=[{"i":0,"subject":"What","via":[17],"edge":["Yonder","P38","Silver","P38","Amber"]},{"i":1,"subject":"Root Kit","via":[50],"edge":["Ada","P108","Old Site","P108","New Site"]},{"i":2,"subject":"Root Kit","via":[50],"edge":["Ada","P108","Old Site","P27","Old Site"]},{"i":3,"subject":"What","via":[17],"edge":["Yonder","P36","Amber","P38","Amber"]}];
function check(ok,msg){if(!ok)throw Error(msg)}
function call(instance,message){
  const answer=instance.dispatch(message);
  check(answer.authority==="DENY_ALL"&&answer.external_actions===0,"scope");
  return answer;
}
const current=h=>call(h,{op:"state"}).state;
const inquiry=(h,text)=>call(h,{op:"query",text});
function use(h,body){
  return call(h,{expected:current(h),...body});
}
function summary(result){
  const {stats,structure,obstacles,candidateId,kept,target}=result.report;
  return {status:result.status,target,stats,structure,kept,obstacles,candidateId};
}
// Predeclared examples for a future typed query guard. This only partitions the
// already-measured changes. It is not an implementation of a general strict query engine.
function prepareSignatures(report) {
  const mismatches=[],matches=[];
  for(const row of report.changes){
    if(row.lang!=="en")continue;
    const replies=[row.before,row.after].filter(z=>z.answer!==null);
    const exact=replies.every(v=>JSON.stringify(v.relations)===JSON.stringify(row.rels));
    const record=[row.subject,row.rels,replies[0].relations];
    if(exact)matches.push(record);
    else mismatches.push(record);
  }
  const repeated=mismatches.filter(([,rels])=>new Set(rels).size<rels.length).length;
  check(mismatches.length===128&&repeated===92&&matches.length===2,"precheck");
  return {repeated,distinct:mismatches.length-repeated,matches,mismatches};
}
export function localTests(data){
  const h=makeImpact(data),v=current(h);
  const blocked=use(h,endpoint);
  check(blocked.status==="rejected"&&blocked.report.obstacles.includes("other_english_effect"),"strict policy");
  check(current(h).id===v.id&&current(h).epoch===0,"reject changed committed state");
  const typed=prepareSignatures(blocked.report);
  const oldQ="「Silver Port」的所在国的首都是什么？";
  const newQ="「Silver Port」的所在国的官方语言是什么？";
  check(inquiry(h,oldQ).answer==="Cedar Centre"&&inquiry(h,newQ).answer===null,"before");
  check(use(h,{...relation,authorized:false}).status==="rejected","authorization");
  check(use(h,{...relation,edge:["Cedar Union","P36","Cedar Centre","P38","Cedar Common"]}).reason==="occupied","occupied");
  const keep=use(h,{...relation,retain:[oldQ]});
  check(keep.status==="rejected"&&keep.report.obstacles.includes("retention"),"explicit preservation");
  const result=use(h,relation);
  check(result.status==="corrected"&&result.report.structure.deltas.length===6,"move relation");
  check(inquiry(h,oldQ).answer===null&&inquiry(h,newQ).answer==="Cedar Common","after");
  check(use(h,{op:"revert",authorized:true,expected:v}).reason==="stale","stale");
  const final=use(h,{op:"revert",authorized:true});
  check(final.state.epoch===4&&final.state.id===v.id&&inquiry(h,oldQ).answer==="Cedar Centre","rollback");
  const extra=[];
  for(const {i,...body} of changes){
    const obj={...counterexamples[i],head:data.head};
    const other=makeImpact(obj);
    const proposal={...body,allowResolved:true,op:"review",authorized:false,retain:[]};
    const decision=use(other,proposal),report=decision.report;
    check(report&&current(other).epoch===0,"review changed state");
    if(i===0||i===3){
      const shadow=report.changes.find(r=>r.lang==="zh"&&r.subject==="North Hamlet");
      check(shadow.before.answer==="Silver"&&shadow.after.status==="conflict","multiple anchors");
      check(!report.structure.deltas.some(d=>d.start==="North Hamlet"),"unexpected structural change");
    }
    if(i===1){
      const d=report.structure.deltas.find(row=>row.rels.length===3);
      check(!d.sameTrace&&d.sameEndpoint&&report.obstacles.includes("middle_of_program"),"same value");
    }
    if(i===2){
      check(report.structure.deltas.some(d=>d.sameTrace&&d.before.active&&!d.after.active),"lost witness");
    }
    extra.push(summary(decision));
  }
  return {endpoint:summary(blocked),relation:summary(result),extra,typed};
}

export function fullTests(data){
  const first=makeImpact(data),summary=use(first,endpoint).report;
  const names=[...data.labels,endpoint.edge[4]];
  const entire=names.map(subject=>fullAnchor(data,{...endpoint,subject},summary));
  const special={...counterexamples[3],head:data.head};
  const probe=makeImpact(special);
  const {i,...body}=changes[3];
  const shared=use(probe,{op:"review",authorized:false,allowResolved:true,retain:[],...body});
  const shadow=fullAnchor(special,{...body,subject:"North Hamlet"},shared.report);
  check(entire.every(v=>!v.wrong)&&shadow.wrong===0,"pruning mismatch");
  return {entire,shadow};
}
