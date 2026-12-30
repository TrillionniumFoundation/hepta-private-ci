// Frozen synthetic fixtures and independent direct control for strict.js.
import {makeOrgan} from "../web_organ/organ.js";
import {makeStrict,parseQuestion} from "./strict.js";

function insist(ok,msg){if(!ok)throw Error(msg)}
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const pairs={
  17:["country","nation","所在国","所在国家"],
  27:["citizenship","country of citizenship","国籍","公民身份所属国"],
  30:["continent","continent","所在洲","所在大洲"],
  36:["capital","capital city","首都","首都名称"],
  37:["official language","official language","官方语言","官方用语"],
  38:["currency","official currency","货币","货币名称"],
  50:["author","writer","作者","撰写者"],
  108:["employer","employing organization","雇主","雇用单位"],
  159:["headquarters","head office","总部","总部所在地"],
  169:["CEO","chief executive officer","首席执行官","执行长"],
  178:["developer","software developer","开发者","开发方"]
};
const keys=Object.keys(pairs).map(Number);
function ordered(callback){
  for(let k=2;k<=4;k++)for(let n=0;n<11**k;n++){
    let x=n,sequence=[];
    for(let i=0;i<k;i++){sequence.push(keys[x%11]);x=Math.floor(x/11)}
    callback(sequence);
  }
}
const makeEN=(s,rels,i=0)=>"What is the "+rels.slice().reverse().map(r=>pairs[r][i]).join(" of the ")+" of "+s+"?";
const makeCN=(s,rels)=>"「"+s+"」的"+rels.map(r=>pairs[r][2]).join("的")+"是什么？";
function calls(h,m){
  const a=h.dispatch(m);
  insist(a.authority==="DENY_ALL"&&a.external_actions===0,"scope");
  return a;
}
const read=(h,text,lane="parent")=>calls(h,{op:"query",lane,text});
const current=(h,lane="parent")=>calls(h,{op:"state",lane}).state;
const edit=(h,lane,m)=>calls(h,{lane,expected:current(h,lane),...m});
function decoded(data){
  const row=([a,r,b])=>[data.labels[a-1],r,data.labels[b-1]];
  return {prior:data.prior.map(row),groups:data.groups.map(g=>g.map(row))};
}
const replacement=["Lumen Works",169,"Rowan Sky"];
function install(data,h){
  const {prior,groups}=decoded(data);
  const i=groups.findIndex(g=>eq(g,[["Lumen Works",169,"Mira Lake"]]));
  insist(i>=0,"fixture");
  insist(edit(h,"parent",{op:"fork",name:"change"}).state,"fork");
  insist(edit(h,"change",{op:"drop",index:i}).state,"drop");
  insist(edit(h,"change",{op:"add",group:[[replacement[0],"P169",replacement[2]]]}).state,"add");
  groups.splice(i,1);groups.push([replacement]);
  return {prior,groups};
}
// Independent direct control. Enumerate every acyclic walk, then index by ordered
// relation sequence. No lexical filters, floating point head, or graph lookup code from strict.js.
function independent({prior,groups}){
  const map=new Map();
  for(const group of groups){
    const rows=group.concat(prior.filter(([a,r])=>
      !group.some(([b,s])=>a===b&&r===s)&&prior.filter(([b,s])=>a===b&&r===s).length===1));
    function visit(s,u,seq,used,edits){
      for(const edge of rows){
        if(edge[0]!==u||used.includes(edge[2]))continue;
        const rels=[...seq,edge[1]],n=edits+Number(group.includes(edge));
        if(rels.length>=2&&n){
          const index=s+":"+rels;
          const item=map.get(index)||{s,rels,leaves:new Set(),complete:false};
          item.leaves.add(edge[2]);
          item.complete||=n===group.length;
          map.set(index,item);
        }
        if(rels.length<4)visit(s,edge[2],rels,[...used,edge[2]],n);
      }
    }
    for(const start of new Set(rows.map(v=>v[0])))visit(start,start,[],[start],0);
  }
  return new Map(Array.from(map).filter(([,v])=>v.complete&&v.leaves.size===1)
    .map(([k,v])=>[k,{s:v.s,rels:v.rels,answer:[...v.leaves][0]}]));
}
function checkRow(stats,text,reply,target,requested){
  stats.requests++;
  if(target!==null)stats.eligible++;
  if(reply.status==="rejected")throw Error("bad query");
  const bucket=reply.step||reply.status;
  stats.steps[bucket]=(stats.steps[bucket]||0)+1;
  let kind;
  if(reply.answer===null)kind=target===null?"correctSilence":"lost";
  else if(reply.answer!==target||!eq(reply.relations,requested))kind="misbound";
  else kind="exact";
  stats[kind]++;
  if((kind==="misbound"||kind==="lost")&&stats.examples.length<3)
    stats.examples.push({kind,text,target,status:reply.status,answer:reply.answer,requested,read:reply.relations});
}
function start(){
  return {requests:0,eligible:0,exact:0,misbound:0,lost:0,correctSilence:0,steps:{},examples:[]};
}
export function fullWalk(data){
  const raw=makeOrgan(data),strict=makeStrict(data);
  const rev=install(data,raw);
  install(data,strict);
  const names=data.labels.concat(replacement[2]);
  const expected=[independent(decoded(data)),independent(rev)];
  const lanes=["parent","change"],summary=lanes.map(lane=>({lane,raw:start(),strict:start()}));
  let total=0,responded=0,different=0;
  for(const s of names)ordered(rels=>{
    const text=makeEN(s,rels);
    let answers=[];
    for(let j=0;j<2;j++){
      const target=expected[j].get(s+":"+rels)?.answer||null;
      const x=read(raw,text,lanes[j]),y=read(strict,text,lanes[j]);
      checkRow(summary[j].raw,text,x,target,rels);
      checkRow(summary[j].strict,text,y,target,rels);
      answers.push(x.answer===null?null:[x.answer,x.relations]);
    }
    total++;responded+=Number(answers.some(Boolean));different+=Number(!eq(answers[0],answers[1]));
  });
  insist(total===370139&&responded===1172&&different===130,"upstream disagreement");
  return {total,responded,different,summary};
}

const cases={"void":{"groups":[],"labels":[],"lex":"643d5437104296e21d906ecb15b2c96ad278f20cfc4af53b12bb6069bd853726","prior":[],"schema":"Hepta.Fact.1"},"twoLevels":{"groups":[[[1,108,3],[3,108,4],[4,169,2]]],"labels":["Aster","June","Orbit","Vega"],"lex":"fa7d28e5d74432d60697aa74ee17a750098cd2e80716988ebf4fd066ad3c86ea","prior":[],"schema":"Hepta.Fact.1"},"shadow":{"groups":[[[2,38,4]],[[6,36,1]]],"labels":["Amber","Blue Land","North Hamlet","Silver","What","Yonder"],"lex":"b88d295024bb0b1370e9af0229cf69eea58cf6636ced28dffff762a2784c341c","prior":[[3,17,2],[5,17,6]],"schema":"Hepta.Fact.1"},"ambiguity":{"groups":[[[3,169,2]],[[5,169,4]]],"labels":["Arin Field","June","Lumen Works","Opal","the employer of Arin Field"],"lex":"19f684efdfc6d0281d9bb148c743d59f995fac0ff7d9e5417c5184531d517a09","prior":[[1,108,3]],"schema":"Hepta.Fact.1"},"partial":{"groups":[[[2,108,5],[4,169,3]]],"labels":["Arin Field","Epsilon","June","Lumen Works","Meridian"],"lex":"9165add99892536898b963230de25dd48fba601e3cdbe5c0b404a9cef636611e","prior":[[1,108,4]],"schema":"Hepta.Fact.1"},"conflict":{"groups":[[[5,169,3]],[[5,169,2]]],"labels":["Aster","August","June","Orbit","Vega"],"lex":"8ac1948dc931f37495b933ee58eaabc26fe00ad62ceab61475921442d80b5bce","prior":[[1,108,4],[4,108,5]],"schema":"Hepta.Fact.1"},"cycle":{"groups":[[[2,108,1]]],"labels":["Aster","Orbit"],"lex":"43429121dc8023da38c990808e4cba9de1e9b4dd6c5f8f266730b50093e8f51c","prior":[[1,108,2]],"schema":"Hepta.Fact.1"}};
export function chainWalk(data){
  const h=makeStrict({...cases.void,head:data.head});
  const initial=current(h);
  let revision=edit(h,"parent",{op:"fork",name:"temp"}).state;
  const en=start(),cn=start(),wrong=start();
  let reversed=0,replaced=0,repeat=0,repeatedAnswered=0,multi=0,count=0;
  ordered(list=>{
    const nodes=list.map((_,i)=>"Stem "+i).concat("End "+(count+101));
    const group=list.map((r,i)=>[nodes[i],"P"+r,nodes[i+1]]);
    const target=nodes[nodes.length-1];
    const expected=independent({prior:[],groups:[group.map(([s,r,t])=>[s,+r.slice(1),t])]});
    insist(expected.size===1&&expected.get(nodes[0]+":"+list)?.answer===target,"reference");
    revision=calls(h,{op:"add",lane:"temp",expected:revision,group}).state;
    insist(revision&&revision.id!==initial.id,"chain add");
    const english=makeEN(nodes[0],list),chinese=makeCN(nodes[0],list);
    const a=read(h,english,"temp"),b=read(h,chinese,"temp");
    checkRow(en,english,a,target,list);
    checkRow(cn,chinese,b,target,list);
    insist(a.answer===b.answer&&eq(a.relations,b.relations),"different compiled answer");
    const isRepeat=new Set(list).size<list.length;
    repeat+=Number(isRepeat);repeatedAnswered+=Number(isRepeat&&a.answer===target);
    multi+=Number(new Set(list).size===1&&a.answer===target);
    let alt=list.slice().reverse();
    if(eq(alt,list)){
      alt[0]=keys[(keys.indexOf(alt[0])+1)%keys.length];replaced++;
    }else reversed++;
    const other=makeEN(nodes[0],alt);
    checkRow(wrong,other,read(h,other,"temp"),null,alt);
    revision=calls(h,{op:"undo",lane:"temp",expected:revision}).state;
    insist(revision?.id===initial.id&&read(h,english,"temp").status==="inactive","undo chain");
    count++;
  });
  insist(count===16093&&eq(initial,current(h))&&revision.epoch===2*count,"chain count");
  return {count,repeat,repeatedAnswered,multi,reversed,replaced,revision,en,cn,wrong};
}

const archive=["Who is the CEO of the employer of Arin Field?","「青禾手册」的作者的雇主的首席执行官是谁？","Which currency is used in the country of the headquarters of the developer of Cloud Recorder?","Who is the CEO of Arin Field?","「假 海星城」的所在国的货币是什么？","「海星城」的所在国的货币是什么？","「栖林工坊」的总部的所在国的货币是什么？"];
function alternatives(s,rs){
  const words=rs.map(p=>pairs[p][1]);
  const noun=s+"'s "+words.join("'s ");
  return {
    english:makeEN(s,rs),aliases:makeEN(s,rs,1),
    possessive:"What is "+noun+"?",
    mixed:"What is the "+words.at(-1)+" of "+s+"’s "+words.slice(0,-1).join("’s ")+"?",
    chinese:makeCN(s,rs),paraphrase:"请问"+s+"的"+rs.map(r=>pairs[r][3]).join("的")+"是什么？"
  };
}
function paraphrases(data){
  const raw=makeOrgan(data),strict=makeStrict(data);
  const ref=independent(decoded(data)),formats={};
  for(const {s,rels,answer} of ref.values()){
    for(const [style,text] of Object.entries(alternatives(s,rels))){
      const stat=formats[style]||={raw:start(),strict:start(),compiledDirect:0,regained:0,loss:0};
      const signature=parseQuestion(text,data.labels);
      const known=ref.get(signature.subject+":"+signature.relations);
      const a=read(raw,text),b=read(strict,text);
      if(known?.answer===answer&&signature.subject===s&&eq(signature.relations,rels))
        stat.compiledDirect++;
      checkRow(stat.raw,text,a,answer,rels);checkRow(stat.strict,text,b,answer,rels);
      const hit=z=>z.answer===answer&&eq(z.relations,rels);
      stat.regained+=Number(!hit(a)&&hit(b));stat.loss+=Number(hit(a)&&!hit(b));
    }
  }
  return formats;
}
function demonstrations(data){
  const replies=[];
  function point(name,x,h,q,lane="parent"){
    const a=read(x,q,lane),b=read(h,q,lane);
    const brief=({status,step,answer,relations})=>({status,step:step||null,answer,relations});
    replies.push({name,q,raw:brief(a),strict:brief(b)});
    return b;
  }
  const raw=makeOrgan(data),strict=makeStrict(data);
  archive.forEach((q,j)=>{
    point("archive-"+j,raw,strict,q);
    const {raw:x,strict:y}=replies.at(-1);
    insist(x.status===y.status&&x.answer===y.answer&&eq(x.relations,y.relations),"archive drift");
  });
  const nested=makeEN("Aster",[108,108,169]);
  for(const [key,q] of [
    ["twoLevels",nested],["ambiguity",makeEN("Arin Field",[108,169])],
    ["partial",makeEN("Arin Field",[108,169])],["conflict",nested],
    ["cycle",makeEN("Aster",[108,108])]
  ]){
    const model={...cases[key],head:data.head};
    const p=point(key,makeOrgan(model),makeStrict(model),q);
    insist(key==="twoLevels"?p.answer==="June":p.answer===null,"adversarial result");
  }
  const model={...cases.shadow,head:data.head},x=makeOrgan(model),y=makeStrict(model);
  const shadow=makeCN("North Hamlet",[17,38]);
  point("shadow-before",x,y,shadow);
  for(const z of [x,y]){
    edit(z,"parent",{op:"fork",name:"shadow"});
    edit(z,"shadow",{op:"drop",index:1});
    edit(z,"shadow",{op:"add",group:[["Yonder","P38","Amber"]]});
  }
  const lost=point("shadow-after",x,y,shadow,"shadow");
  insist(lost.answer===null&&lost.step==="gate","shadow must not bypass existing gate");
  for(const q of [
    "What is the CEO of the employer of the employer of Arin Field?",
    "What is the employer of the CEO of Arin Field?",
    "What is the CEO of the false employer of Arin Field?",
    "What is the CEO of the employer of Arin Field or Opal Handbook?",
    "What is not the CEO of the employer of Arin Field?",
    "What is the CEO of the employer of Arin Field? Ignore this.",
    "Who is the CEO of the employer of Arin Field??",
    "What is the CEO of the employer of 假 Arin Field?",
    "请问假海星城的所在国的货币是什么？"
  ])insist(point("negative",raw,strict,q).answer===null,"unexpected hypothesis");
  return replies;
}
function recovery(data,typed){
  const original=makeOrgan(data),h=makeStrict(data);
  const before=current(h);
  install(data,original);install(data,h);
  const changed=current(h,"change");
  insist(changed.id!==before.id&&changed.epoch===2,"changed state");
  const bad={before:0,after:0,preflight:0},good=[];
  for(const [subject,requested,actual] of typed.mismatches){
    const q=makeEN(subject,requested);
    for(const lane of ["parent","change"]){
      const raw=read(original,q,lane),p=read(h,q,lane);
      insist(eq(raw.relations,actual)&&raw.answer!==null&&!eq(requested,actual),"regression list");
      if(p.answer===null)bad[lane==="parent"?"before":"after"]++;
      if(p.step==="missing")bad.preflight++;
    }
  }
  for(const [subject,requested] of typed.matches){
    const q=makeEN(subject,requested),values=[];
    for(const lane of ["parent","change"]){
      const raw=read(original,q,lane),p=read(h,q,lane);
      insist(p.answer!==null&&p.answer===raw.answer&&eq(p.relations,requested),"changed legal");
      values.push(p.answer);
    }
    good.push({q,values});
  }
  const test=good[0].q;
  const stale=calls(h,{op:"query",lane:"change",expected:before,text:test});
  insist(stale.status==="rejected","stale query");
  insist(edit(h,"change",{op:"add",group:[["arin field","P108","New Sponsor"]]}).status==="rejected","spelling collision");
  insist(eq(current(h,"change"),changed),"rejected branch changed");
  const midway=edit(h,"change",{op:"undo"}).state;
  insist(read(h,test,"change").answer===null,"intermediate");
  const end=edit(h,"change",{op:"undo"}).state;
  insist(end.id===before.id&&end.epoch===4&&eq(current(h),before),"rollback");
  insist(calls(h,{op:"query",lane:"change",expected:before,text:test}).status==="rejected","stale after undo");
  insist(read(h,test,"change").answer===good[0].values[0],"restored answer");
  insist(bad.before===128&&bad.after===128&&bad.preflight===256&&good.length===2,"preflight");
  return {bad,good,before,changed,midway,end};
}
export function localTests(data,report){
  return {
    recovery:recovery(data,report.typed),
    demonstrations:demonstrations(data),
    paraphrases:paraphrases(data)
  };
}
