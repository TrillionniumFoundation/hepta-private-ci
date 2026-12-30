// Pure in-memory finite-domain impact verifier for the existing web_organ cell.
// One active correction per instance, reversible. No network, file or device capabilities.
import {makeOrgan} from "../web_organ/organ.js";

const forms=[
 [50,"作者","author"],[178,"开发者","developer"],[108,"雇主","employer"],
 [169,"首席执行官","CEO"],[159,"总部","headquarters"],[17,"所在国","country"],
 [36,"首都","capital"],[27,"国籍","citizenship"],[38,"货币","currency"],
 [37,"官方语言","official language"],[30,"所在洲","continent"]
];
const terms=new Map(forms.map(([r,zh,en],i)=>[r,{zh,en,bit:1<<i}]));
const senses=["是谁？","是谁?","是什么？","是什么?","是哪里？","是哪里?"];
const auth={authority:"DENY_ALL",external_actions:0};
const key=JSON.stringify,copy=x=>JSON.parse(key(x));
const same=(x,y)=>key(x)===key(y);
const shape=(x,names)=>!!x&&typeof x==="object"&&!Array.isArray(x)&&
  Object.keys(x).length===names.length&&names.every(n=>Object.prototype.hasOwnProperty.call(x,n));
class Stop extends Error {}
function check(ok,msg){if(!ok)throw new Stop(msg)}
const addr=(s,r)=>key([s,r]);
const code=(s,rel)=>key([s,rel]);
const action=(s,rel)=>"「"+s+"」的"+rel.map(r=>terms.get(r).zh).join("的");
const question=(s,rel)=>"What is the "+[...rel].reverse().map(r=>terms.get(r).en).join(" of the ")+" of "+s+"?";
const bitset=rels=>rels.reduce((x,r)=>x|terms.get(r).bit,0);
const programs=[];
function generate(prefix){
  if(prefix.length>=2)programs.push({rels:prefix,needed:bitset(prefix)&~terms.get(17).bit});
  if(prefix.length<4)for(const [r] of forms)generate([...prefix,r]);
}
generate([]);
const tokens=x=>x.toLowerCase().normalize("NFKD").replace(/\p{M}/gu,"").match(/[\p{L}\p{N}]+/gu)||[];
// Exclude all dictionary-alias subjects from this small proof profile. Even an alias
// without a relation can change anchor counts and cause shadowing.
const aliases=new Set();
for(const s of "United States of America|USA|U.S.A.|US|U.S.|United States\nUnited Kingdom|UK|U.K.|Britain|Great Britain|United Kingdom of Great Britain and Northern Ireland\nCzech Republic|Czechia\nTurkey|Türkiye\nRussia|Russian Federation\nChina|People's Republic of China|PRC\nSouth Korea|Republic of Korea\nNorth Korea|Democratic People's Republic of Korea\nEast Timor|Timor-Leste\nBahamas|the Bahamas\nGambia|the Gambia\nIvory Coast|Côte d'Ivoire\nUnited Arab Emirates|UAE\nGermany|Federal Republic of Germany\nMyanmar|Burma\nIran|Islamic Republic of Iran\nCape Verde|Cabo Verde\nNorth Macedonia|Republic of Macedonia\nMicronesia|Federated States of Micronesia\nWashington D.C.|Washington DC\nKyiv|Kiev\nEswatini|Swaziland".split(/[|\n]/))aliases.add(tokens(s).join(" "));
function label(s){
  return typeof s==="string"&&s.length<=56&&/^[A-Za-z0-9一-鿿]+(?: [A-Za-z0-9一-鿿]+){0,3}$/u.test(s)&&
    !aliases.has(tokens(s).join(" "));
}
function numeric(r){
  check(typeof r==="string"&&/^P[1-9][0-9]{0,5}$/.test(r)&&terms.has(+r.slice(1)),"relation");
  return +r.slice(1);
}
function unpack(data){
  check(data.labels.length<=40&&data.labels.every(label)&&data.groups.length>0&&
    data.groups.length<=32&&data.prior.length<=200,"profile");
  const decode=([a,r,b])=>[data.labels[a-1],r,data.labels[b-1]];
  const old={prior:data.prior.map(decode),groups:data.groups.map(rows=>rows.map(decode))};
  check([...old.prior,...old.groups.flat()].every(row=>terms.has(row[1])),"relation");
  return old;
}
function plan(base,source,request){
  const edge=request.edge;
  check(Array.isArray(edge)&&edge.length===5,"edge");
  const [s,id1,x,id2,y]=edge,old=numeric(id1),fresh=numeric(id2);
  check([s,x,y].every(label)&&(old!==fresh||x!==y),"edge");
  const labels=new Set([...source.labels,y]);
  check(new Set(Array.from(labels,k=>tokens(k).join(" "))).size===labels.size,"collision");
  const owners=base.groups.map((g,j)=>g.some(([a,r])=>s===a&&r===old)?j:-1).filter(j=>j>=0);
  check(owners.length===1,"owner");
  const index=owners[0],before=[s,old,x],after=[s,fresh,y];
  check(base.groups[index].some(e=>same(before,e)),"wrong_old_value");
  if(old!==fresh)check(![...base.prior,...base.groups.flat()].some(([a,r])=>a===s&&r===fresh),"occupied");
  const groups=base.groups.map((g,j)=>j===index?g.map(e=>same(before,e)?after:e):g);
  const named=groups[index].map(([a,r,b])=>[a,"P"+r,b]);
  const {subject,via}=request;
  check(labels.has(subject)&&Array.isArray(via)&&via.length>=1&&via.length<=3&&
    via.every(r=>Number.isSafeInteger(r)&&terms.has(r)),"goal");
  const pair=[[...via,old],[...via,fresh]];
  return {index,before,after,labels:[...labels],group:named,graph:{prior:base.prior,groups},pair};
}
function catalog(graph){
  // Enumerate every one-transaction world. Group identities are aligned before and after
  // conceptually, even though web_organ's actual drop/add appends a new last group.
  const prior=new Map();
  for(const e of graph.prior){
    const k=addr(e[0],e[1]);
    prior.set(k,prior.has(k)?null:e);
  }
  const catalog=new Map();
  let visits=0;
  graph.groups.forEach((g,j)=>{
    const world=new Map(prior),changed=new Set(g.map(e=>addr(e[0],e[1])));
    for(const e of g)world.set(addr(e[0],e[1]),e);
    const by=new Map();
    for(const e of world.values())if(e){
      if(!by.has(e[0]))by.set(e[0],[]);
      by.get(e[0]).push(e);
    }
    function go(start,node,seen,path,m){
      for(const e of by.get(node)||[]){
        check(++visits<=30000,"graph_budget");
        if(seen.has(e[2]))continue;
        const t=path.concat([e]),n=m+Number(changed.has(addr(e[0],e[1])));
        if(t.length>=2){
          const rels=t.map(row=>row[1]),k=code(start,rels);
          if(!catalog.has(k))catalog.set(k,{start,rels,byWorld:new Map(),active:false});
          const record=catalog.get(k);
          record.byWorld.set(j,{path:t,active:n>0,complete:n===g.length});
          record.active||=n>0;
          check(catalog.size<=1024,"program_budget");
        }
        if(t.length<4)go(start,e[2],new Set([...seen,e[2]]),t,n);
      }
    }
    for(const start of by.keys())go(start,start,new Set([start]),[],0);
  });
  return catalog;
}

function auditGraph(pre,post,p){
  const deltas=[],active=new Map();
  const keys=new Set([...pre.keys(),...post.keys()]);
  let identicalWorlds=0,visiblePaths=0;
  for(const k of keys){
    const a=pre.get(k),b=post.get(k);
    if(a?.active||b?.active)active.set(k,a||b);
    const {start,rels}=a||b;
    for(let j=0;j<p.graph.groups.length;j++){
      const left=a?.byWorld.get(j),right=b?.byWorld.get(j);
      if(left||right)visiblePaths++;
      if(same(left,right)){identicalWorlds++;continue}
      check(j===p.index,"unrelated_world_changed");
      const witness=e=>e[0]===p.before[0]&&(e[1]===p.before[1]||e[1]===p.after[1]);
      const touched=left?.path.findIndex(witness)>=0?left.path.findIndex(witness):right?.path.findIndex(witness);
      check(touched>=0&&touched<=3,"unexplained_delta");
      const changedAtEnd=touched===rels.length-1;
      const sameTrace=!!left&&!!right&&same(left.path,right.path);
      const sameEndpoint=!!left&&!!right&&left.path.at(-1)[2]===right.path.at(-1)[2];
      deltas.push({start,rels,world:j,touched,changedAtEnd,sameTrace,sameEndpoint,
                   before:left||null,after:right||null});
    }
  }
  return {active,deltas,visiblePaths,identicalWorlds};
}
function observe(h,lane,text){
  const r=h.dispatch({op:"query",lane,text});
  check(["hypothesis","declined","signature","conflict","inactive","budget"].includes(r.status),"invalid_query");
  return {status:r.status,answer:r.answer,relations:r.relations};
}
function project(r){
  return r.answer===null?null:[r.answer,r.relations];
}
function targets(index,root,response,terminal){
  if(response.answer===null)return true;
  const choices=index.get(code(root,response.relations));
  if(!choices||response.answer!==terminal[2])return false;
  const paths=Array.from(choices.byWorld.values()).filter(t=>t.active);
  return !!paths.length&&paths.every(w=>same(w.path.at(-1),terminal));
}
const fixedWords=new Set(tokens("What is the of "+forms.map(a=>a[2]).join(" ")));
function cover(s,active){
  const first=new Set([...tokens(s),...fixedWords]),masks=new Set();
  for(const node of active.values()){
    if(first.has(tokens(node.start)[0]))masks.add(bitset(node.rels));
  }
  const answers=new Map();
  return needed=>{
    if(!answers.has(needed)){
      let ok=false;
      for(const m of masks)if((m&needed)===needed){ok=true;break}
      answers.set(needed,ok);
    }
    return answers.get(needed);
  };
}

function exactTerm(index,subject,r,end,english){
  if(r.answer===null)return true;
  if(!targets(index,subject,r,end))return false;
  if(!english)return true;
  // The public result does not reveal its anchor. Conservatively exclude alternative anchors
  // that can carry the same response and program, even if a longer label might shadow them.
  const words=" "+tokens(english).join(" ")+" ";
  for(const candidate of index.values()){
    if(candidate.start===subject||!same(candidate.rels,r.relations)||
        !words.includes(" "+tokens(candidate.start).join(" ")+" "))continue;
    for(const e of candidate.byWorld.values())
      if(e.active&&e.path.at(-1)[2]===r.answer)return false;
  }
  return true;
}
function checkSurface(h,pre,post,structure,p,req){
  const surface=[],active=structure.active,stats={
    subjects:p.labels.length,programsPerSubject:programs.length,
    chineseTotal:programs.length*p.labels.length*6,englishTotal:programs.length*p.labels.length,
    chineseRead:0,englishRead:0,changedChinese:0,changedEnglish:0,offProgramEnglish:0,
    collateralChinese:0,collateralEnglish:0,structuralKeys:structure.deltas.length,
    missingGraphAnswers:0,alternateAbstentions:0
  };
  const read=text=>[observe(h,"parent",text),observe(h,"trial",text)];
  function inspect(lang,subject,rels,text,before,after){
    if(before.answer===null&&after.answer===null&&before.status!==after.status)stats.alternateAbstentions++;
    if(same(project(before),project(after)))return;
    const en=lang==="en";
    const offProgram=[before,after].some(v=>v.answer!==null&&!same(v.relations,rels));
    const bound=exactTerm(pre,subject,before,p.before,en&&text)&&exactTerm(post,subject,after,p.after,en&&text);
    const protectedChange=!bound||offProgram&&!req.allowResolved;
    if(!en)check(!offProgram,"signature");
    if(en){
      stats.changedEnglish++;
      stats.offProgramEnglish+=+offProgram;
      stats.collateralEnglish+=+protectedChange;
      stats.missingGraphAnswers+=+(!active.has(code(subject,rels)));
    }else{
      stats.changedChinese+=6;
      stats.collateralChinese+=6*Number(protectedChange);
    }
    surface.push({lang,subject,rels,before,after,bound,offProgram,protectedChange});
  }

  // All six endings compile to the same translated sentence. Check their equality on every
  // potentially positive (root, program). Signature enforcement proves silence outside this set.
  for(const {start,rels} of active.values()){
    const prefix=action(start,rels),one=read(prefix+senses[0]);
    for(const suffix of senses.slice(1))check(same(one,read(prefix+suffix)),"different_suffix");
    stats.chineseRead+=6;
    inspect("zh",start,rels,prefix,...one);
  }
  for(const subject of p.labels){
    const eligible=cover(subject,active);
    for(const {rels,needed} of programs){
      if(!eligible(needed))continue;
      check(++stats.englishRead<=40000,"surface_limit");
      const text=question(subject,rels);
      inspect("en",subject,rels,text,...read(text));
    }
  }
  stats.chineseExcluded=stats.chineseTotal-stats.chineseRead;
  stats.englishExcluded=stats.englishTotal-stats.englishRead;
  const kept=req.retain.map(text=>{
    const [left,right]=read(text);
    return same(left,right);
  });
  const [prior,after]=p.pair.map(rels=>read(action(req.subject,rels)+senses[0]));
  const target=prior[0].answer===p.before[2]&&after[1].answer===p.after[2]&&
    targets(pre,req.subject,prior[0],p.before)&&targets(post,req.subject,after[1],p.after)&&
    (p.before[1]===p.after[1]||prior[1].answer===null&&after[0].answer===null);
  const obstacles=[];
  if(!target)obstacles.push("target_unproven");
  if(structure.deltas.some(d=>!d.changedAtEnd))obstacles.push("middle_of_program");
  if(stats.collateralChinese)obstacles.push("other_chinese_effect");
  if(stats.collateralEnglish)obstacles.push("other_english_effect");
  if(kept.some(ok=>!ok))obstacles.push("retention");
  return {stats,kept,target,obstacles,changes:surface};
}

// A single candidate transaction replaces a group row. A committed reversal requires undoing both
// operations on the private lane and reproducing the original content id. Epoch is session-local.
export function makeImpact(data) {
  const source=copy(data),initial=makeOrgan(source),base=unpack(source),pre=catalog(base);
  const root=initial.dispatch({op:"state",lane:"parent"}).state;
  let session={id:root.id,epoch:0},working=null;
  function result(x){return {...x,state:{...session},lane:working?"trial":"parent",...auth}}
  function cycle(m) {
    check(session.id===m.expected?.id&&session.epoch===m.expected?.epoch&&
          shape(m.expected,["id","epoch"]),"stale");
    if(m.op==="revert"){
      check(shape(m,["op","authorized","expected"])&&m.authorized===true&&working,"revert");
      const prior=working.organ.dispatch({op:"state",lane:"trial"}).state;
      check(prior.id===session.id,"version");
      undo(working.organ,prior);
      working=null;
      session={id:root.id,epoch:session.epoch+2};
      return result({status:"reverted"});
    }
    check(!working&&["review","correct"].includes(m.op),"busy_or_unsupported");
    check(shape(m,["op","expected","authorized","edge","via","subject","retain","allowResolved"])&&
      (m.authorized===true||m.op==="review"&&m.authorized===false)&&
      Array.isArray(m.retain)&&m.retain.length<=24&&m.retain.every(q=>typeof q==="string"&&q.length<=1024)&&
      typeof m.allowResolved==="boolean","request");
    const p=plan(base,source,m),post=catalog(p.graph),structure=auditGraph(pre,post,p);
    const h=makeOrgan(source);
    let state=h.dispatch({op:"fork",lane:"parent",name:"trial",expected:root}).state;
    for(const edit of [{op:"drop",index:p.index},{op:"add",group:p.group}]){
      state=h.dispatch({...edit,lane:"trial",expected:state}).state;
      check(state,"bad_edit");
    }
    const report=checkSurface(h,pre,post,structure,p,m);
    report.structure={deltas:structure.deltas,viewPairs:structure.visiblePaths,
       identicalWorldKeys:structure.identicalWorlds,activeKeys:structure.active.size};
    report.candidateId=state.id;
    if(m.op==="review"||report.obstacles.length){
      undo(h,state);
      return result({status:report.obstacles.length?"rejected":"reviewed",report});
    }
    working={organ:h};
    session={id:state.id,epoch:session.epoch+2};
    return result({status:"corrected",report});
  }
  function undo(h,state){
    for(let i=0;i<2;i++)state=h.dispatch({op:"undo",lane:"trial",expected:state}).state;
    check(state?.id===root.id,"restore_failed");
  }
  return Object.freeze({dispatch(raw){
    try{
      const s=key(raw);check(s&&s.length<=65536,"size");
      const m=JSON.parse(s);
      if(m.op==="state"&&shape(m,["op"]))return result({});
      if(m.op==="query"&&shape(m,["op","text"])){
        const r=(working?.organ||initial).dispatch({op:"query",text:m.text,lane:working?"trial":"parent"});
        return result(r);
      }
      return cycle(m);
    } catch(e){return result({status:"rejected",reason:e instanceof Stop?e.message:"request"})}
  }});
}
