// Optional synchronous query compiler for web_organ. One mutable cell family, no external effects.
import {makeOrgan} from "../web_organ/organ.js";

const fields=[
  [50,"作者","author","writer","撰写者"],
  [178,"开发者","developer","software developer","开发方"],
  [108,"雇主","employer","employing organization","雇用单位"],
  [169,"首席执行官","CEO","chief executive officer","执行长"],
  [159,"总部","headquarters","head office","总部所在地"],
  [17,"所在国","country","nation","所在国家"],
  [36,"首都","capital","capital city","首都名称"],
  [27,"国籍","citizenship","country of citizenship","公民身份所属国"],
  [38,"货币","currency","official currency","货币名称"],
  [37,"官方语言","official language","official language","官方用语"],
  [30,"所在洲","continent","continent","所在大洲"]
];
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const own=(a,k)=>Object.prototype.hasOwnProperty.call(a,k);
const plain=o=>o!==null&&typeof o==="object"&&!Array.isArray(o);
const shape=(o,names)=>plain(o)&&Object.keys(o).length===names.length&&names.every(k=>own(o,k));
const lower=x=>x.toLowerCase();
const zh=new Map(),cn=new Map(),eng=new Map();
for(const [r,a,b,c,d] of fields){
  zh.set(r,a);
  for(const word of [a,d])cn.set(word,r);
  for(const word of [b,c])eng.set(lower(word),r);
}
const rels=Array.from(eng,([w,r])=>[w.split(" "),r]);
function has(q,i,phrase){
  return i+phrase.length<=q.length&&phrase.every((s,j)=>s===q[i+j]);
}
function chinese(s,names,offer){
  const m=/^(.+?)(?:是谁|是什么|是哪里|在哪里)$/u.exec(s);
  if(!m)return;
  const bodies=[m[1]];
  if(m[1].startsWith("请问"))bodies.push(m[1].slice(2));
  for(const body of bodies)for(const label of names){
    for(const subject of [label,"「"+label+"」"]){
      if(!lower(body).startsWith(lower(subject)+"的"))continue;
      const ids=body.slice(subject.length+1).split("的").map(x=>cn.get(x));
      if(ids.every(Boolean))offer(label,ids);
    }
  }
}
function english(s,names,offer){
  const t=lower(s).replaceAll("’","'");
  if(!/^[a-z0-9一-鿿]+(?:'s)?(?: [a-z0-9一-鿿]+(?:'s)?)*$/u.test(t))return;
  const q=t.replaceAll("'s"," 's").split(" ");
  if(q.length>64)return;
  const headers=[[["what","is"],[]],[["who","is"],[]],[["where","is"],[]],
                 [["which","currency","is","used","in"],[38]]];
  // Leading "the R of" phrases bind from the outside in. Subject-side
  // possessives bind from the inside out. Try all legal subject spans.
  function possessive(name,i,seq,outer){
    if(i===q.length){offer(name,seq.concat(outer));return}
    if(q[i]!=="'s"||seq.length+outer.length>=4)return;
    for(const [list,r] of rels)
      if(has(q,i+1,list))possessive(name,i+1+list.length,[...seq,r],outer);
  }
  function phrase(i,outer){
    for(const name of names){
      const tokens=lower(name).split(" ");
      if(has(q,i,tokens))possessive(name,i+tokens.length,[],outer);
    }
    if(q[i]!=="the"||outer.length>=4)return;
    for(const [list,r] of rels){
      const j=i+1+list.length;
      if(has(q,i+1,list)&&q[j]==="of")phrase(j+1,[r,...outer]);
    }
  }
  for(const [header,tail] of headers)if(has(q,0,header))phrase(header.length,tail);
}
// Returns the requested program, never the target. An ambiguous parse is
// rejected before inspecting which path can produce an answer.
export function parseQuestion(raw,names){
  if(typeof raw!=="string"||raw.length>320||!/^[^?\r\n？\t]+[?？]$/u.test(raw))
    return {reason:"syntax"};
  const body=raw.slice(0,-1),options=new Map();
  const offer=(subject,relations)=>{
    const req={subject,relations};
    options.set(JSON.stringify(req),req);
  };
  chinese(body,names,offer);
  english(body,names,offer);
  if(options.size!==1)return {reason:options.size?"ambiguous":"syntax"};
  const only=options.values().next().value;
  if(only.relations.length<2||only.relations.length>4)return {reason:"arity"};
  return only;
}

const address=(s,r)=>s+":"+r;
const simple=s=>typeof s==="string"&&s.length<=64&&/^[A-Za-z0-9一-鿿]+(?: [A-Za-z0-9一-鿿]+){0,7}$/u.test(s);
// Exclude alternative entity names from this finite profile. Otherwise a spelling
// supplied to add could rename an existing subject in the original normalizer.
const alias=new Set();
for(const word of "United States of America|USA|U S A|US|U S|United States|United Kingdom|UK|U K|Britain|Great Britain|United Kingdom of Great Britain and Northern Ireland|Czech Republic|Czechia|Turkey|Turkiye|Russia|Russian Federation|China|People s Republic of China|PRC|South Korea|Republic of Korea|North Korea|Democratic People s Republic of Korea|East Timor|Timor Leste|Bahamas|the Bahamas|Gambia|the Gambia|Ivory Coast|Cote d Ivoire|United Arab Emirates|UAE|Germany|Federal Republic of Germany|Myanmar|Burma|Iran|Islamic Republic of Iran|Cape Verde|Cabo Verde|North Macedonia|Republic of Macedonia|Micronesia|Federated States of Micronesia|Washington D C|Washington DC|Kyiv|Kiev|Eswatini|Swaziland".split("|"))
  alias.add(lower(word));
function requireValid(ok){if(!ok)throw new TypeError("strict profile")}
function compile(prior,groups){
  requireValid(prior.length<=512&&groups.length<=128);
  const names=new Map(),base=new Map();
  function edge(row){
    requireValid(Array.isArray(row)&&row.length===3&&zh.has(row[1]));
    for(const s of [row[0],row[2]]){
      requireValid(simple(s)&&!alias.has(lower(s)));
      requireValid(!names.has(lower(s))||names.get(lower(s))===s);
      names.set(lower(s),s);
    }
    return address(row[0],row[1]);
  }
  for(const row of prior){
    const k=edge(row);
    base.set(k,base.has(k)?null:row[2]);
  }
  const worlds=groups.map(g=>{
    requireValid(Array.isArray(g)&&g.length>0&&g.length<=4);
    const overlay=new Map();
    for(const row of g){
      const k=edge(row);
      requireValid(!overlay.has(k));
      overlay.set(k,row[2]);
    }
    return overlay;
  });
  requireValid(names.size<=256);
  return {prior,groups,names:Array.from(names.values()),base,worlds};
}
function evidence(view,{subject,relations}){
  const answers=new Set();
  let complete=false;
  for(const overlay of view.worlds){
    let s=subject,edits=0;
    const seen=new Set([s]);
    for(const r of relations){
      const k=address(s,r);
      if(overlay.has(k)){s=overlay.get(k);edits++}
      else s=view.base.get(k);
      if(!s||seen.has(s)){s=null;break}
      seen.add(s);
    }
    if(!s||!edits)continue;
    answers.add(s);
    if(edits===overlay.size)complete=true;
  }
  if(!answers.size)return {reason:"missing"};
  if(answers.size>1)return {reason:"conflict"};
  if(!complete)return {reason:"partial"};
  return {candidate:answers.values().next().value};
}
function revised(v,m){
  const groups=v.groups.slice();
  if(m.op==="drop"){
    requireValid(Number.isSafeInteger(m.index)&&m.index>=0&&m.index<groups.length);
    groups.splice(m.index,1);
  }else{
    requireValid(Array.isArray(m.group)&&m.group.length>=1&&m.group.length<=4);
    groups.push(m.group.map(row=>{
      requireValid(Array.isArray(row)&&row.length===3&&typeof row[1]==="string"&&/^P[1-9][0-9]{0,5}$/.test(row[1]));
      return [row[0],Number(row[1].slice(1)),row[2]];
    }));
  }
  return compile(v.prior,groups);
}

const rejected=()=>({status:"rejected",authority:"DENY_ALL",external_actions:0});
function query(h,m,v){
  const {lane}=m,shared=h.dispatch({op:"state",lane});
  requireValid(shared.state&&(
    shape(m,["op","lane","text"])||shape(m,["op","lane","text","expected"])));
  if(own(m,"expected"))requireValid(shape(m.expected,["id","epoch"])&&
    shared.state.id===m.expected.id&&shared.state.epoch===m.expected.epoch);
  const refuse=(status,step)=>({...shared,status,step,answer:null,relations:[]});
  if(!v.worlds.length)return refuse("inactive","inactive");
  const program=parseQuestion(m.text,v.names);
  if(program.reason)return refuse(program.reason==="arity"?"declined":"signature",program.reason);
  const pre=evidence(v,program);
  if(pre.reason)return refuse(pre.reason==="conflict"?"conflict":"declined",pre.reason);
  const text="「"+program.subject+"」的"+program.relations.map(r=>zh.get(r)).join("的")+"是什么？";
  const read=h.dispatch({op:"query",lane,expected:shared.state,text});
  requireValid(read.state&&same(read.state,shared.state));
  if(read.status!=="hypothesis")return refuse(read.status,"gate");
  if(pre.candidate!==read.answer||!same(read.relations,program.relations))
    return refuse("signature","agreement");
  return {...read,step:"accepted"};
}
// Mutations and version checks still run on the original cell. The named
// preflight belongs to the same synchronous call and follows successful edits only.
export function makeStrict(data){
  const h=makeOrgan(data);
  const named=([a,r,b])=>[data.labels[a-1],r,data.labels[b-1]];
  const root=compile(data.prior.map(named),data.groups.map(g=>g.map(named)));
  const family=new Map([["parent",{view:root,stack:[]}]]);
  function handle(m){
    requireValid(plain(m)&&family.has(m.lane));
    const c=family.get(m.lane);
    if(m.op==="query")return query(h,m,c.view);
    const candidate=m.op==="add"||m.op==="drop"?revised(c.view,m):null;
    const answer=h.dispatch(m);
    if(!answer.state)return answer;
    if(candidate){c.stack.push(c.view);c.view=candidate}
    else if(m.op==="fork")family.set(answer.lane,{view:c.view,stack:[]});
    else if(m.op==="undo")c.view=c.stack.pop();
    return answer;
  }
  return Object.freeze({dispatch(input){
    try{
      const s=JSON.stringify(input);
      requireValid(s&&s.length<=1048576);
      return handle(JSON.parse(s));
    }catch{return rejected()}
  }});
}
