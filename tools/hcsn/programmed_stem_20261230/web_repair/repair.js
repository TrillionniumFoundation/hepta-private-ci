// In-memory bounded corrections on the published fact cell. No I/O or user authentication.
// The caller owns the authorization decision; "authorized" asserts only this particular intent.
// Mutations apply to a private child. Pure JSON requests, no external callbacks.
import {makeOrgan} from "../web_organ/organ.js";

const POLICY={authority:"DENY_ALL",external_actions:0};
const own=(x,k)=>Object.prototype.hasOwnProperty.call(x,k);
const record=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const fields=(o,keys)=>record(o)&&Object.keys(o).length===keys.length&&keys.every(k=>own(o,k));
const key=JSON.stringify,copy=x=>JSON.parse(key(x));
const roles=new Map([[50,"作者"],[178,"开发者"],[108,"雇主"],[169,"首席执行官"],
  [159,"总部"],[17,"所在国"],[36,"首都"],[27,"国籍"],[38,"货币"],[37,"官方语言"],[30,"所在洲"]]);
const reverse=new Map([...roles].map(([k,v])=>[v,k]));
class Refusal extends Error {}
function insist(ok,why) {if(!ok)throw new Refusal(why)}
function uniqueText(x){
  return x.toLowerCase().replaceAll("ß","ss").replaceAll("ς","σ").normalize("NFKD")
    .replace(/\p{M}/gu,"").match(/[\p{L}\p{N}]+/gu)?.join(" ")||"";
}
const equivalent=new Map();
for(const line of "United States of America|USA|U.S.A.|US|U.S.|United States\nUnited Kingdom|UK|U.K.|Britain|Great Britain|United Kingdom of Great Britain and Northern Ireland\nCzech Republic|Czechia\nTurkey|Türkiye\nRussia|Russian Federation\nChina|People's Republic of China|PRC\nSouth Korea|Republic of Korea\nNorth Korea|Democratic People's Republic of Korea\nEast Timor|Timor-Leste\nBahamas|the Bahamas\nGambia|the Gambia\nIvory Coast|Côte d'Ivoire\nUnited Arab Emirates|UAE\nGermany|Federal Republic of Germany\nMyanmar|Burma\nIran|Islamic Republic of Iran\nCape Verde|Cabo Verde\nNorth Macedonia|Republic of Macedonia\nMicronesia|Federated States of Micronesia\nWashington D.C.|Washington DC\nKyiv|Kiev\nEswatini|Swaziland".split("\n")){
  const [name,...others]=line.split("|");
  for(const alias of others)equivalent.set(uniqueText(alias),uniqueText(name));
}
function identity(s){
  const word=uniqueText(s);return equivalent.get(word)||word;
}
function readable(x){
  return typeof x==="string" && x.length>0 && x.length<=256 && x===x.trim() &&
         !/[\p{C}\p{Z}「」]/u.test(x.replace(/ /g,"")) && !!identity(x);
}
const triple=(entry,schema)=>[schema.labels[entry[0]-1],"P"+entry[1],schema.labels[entry[2]-1]];
function unpack(schema){
  insist(schema.prior.length<=256&&schema.groups.length<=48,"model_limit");
  const lift=row=>triple(row,schema);
  const prior=schema.prior.map(lift),groups=schema.groups.map(g=>g.map(lift));
  return {prior,groups};
}
const addr=(x,r)=>key([x,r]);
const equal=(a,b)=>key(a)===key(b);
function claim(graph,[source,r,from,to]){
  insist([source,from,to].every(readable)&&typeof r==="string"&&
      /^P[1-9][0-9]{0,5}$/.test(r)&&roles.has(+r.slice(1)),"edge");
  const existing=new Set();
  const locate=row=>row[0]===source&&row[1]===r;
  for(const [s,,v] of [...graph.prior,...graph.groups.flat()]){
    existing.add(s);existing.add(v);
  }
  insist([...existing].every(v=>v===to||identity(v)!==identity(to)),"alias_collision");
  insist(from===to||identity(from)!==identity(to),"alias_collision");
  if(!existing.has(to)){
    // A new label containing an old anchor can suppress it even outside canonical questions.
    const variants=s=>[...new Set([uniqueText(s),identity(s),
      ...Array.from(equivalent,([alias,k])=>k===identity(s)?alias:null).filter(Boolean)])];
    const added=variants(to);
    for(const v of existing)for(const a of added)for(const b of variants(v)){
      const padded=x=>" "+x+" ";
      insist(!padded(a).includes(padded(b))&&!padded(b).includes(padded(a)),"anchor_overlap");
    }
  }
  const old=graph.prior.filter(locate);
  insist(old.length<=1,"ambiguous_prior");
  const owners=graph.groups.map((g,i)=>g.some(locate)?i:-1).filter(i=>i>=0);
  insist(owners.length<=1,"ambiguous_owner");
  const previous=owners.length?graph.groups[owners[0]].find(locate):old[0];
  insist(previous&&previous[2]===from,"unknown_or_stale_edge");
  if(from===to)return [{name:"unchanged",ops:[]}];
  const updated=[source,r,to];
  if(!owners.length)return [{name:"add",ops:[{op:"add",group:[updated]}]}];
  const index=owners[0],g=graph.groups[index],out=[];
  if(g.length===1 && old[0]?.[2]===to)out.push({name:"drop",ops:[{op:"drop",index}]});
  const replacement=g.map(row=>locate(row)?updated:row);
  out.push({name:"replace",ops:[{op:"drop",index},{op:"add",group:replacement}]});
  return out;
}
function change(graph,ops){
  const groups=graph.groups.slice();
  for(const op of ops) {
    if(op.op==="drop")groups.splice(op.index,1);
    else groups.push(op.group);
  }
  return {prior:graph.prior,groups};
}

// Different algorithm from the original BigInt intersection: enumerate one functional world at a time.
// Include silent prior-only paths to catch an unexpected change from abstention to an unrelated answer.
function catalog(graph){
  let visits=0;
  const table=new Map(),names=new Set();
  const base=new Map();
  for(const edge of graph.prior){
    const a=addr(edge[0],edge[1]);
    base.set(a,base.has(a)?null:edge);
  }
  for(const group of graph.groups.length?graph.groups:[[]]){
    const world=new Map(base);
    for(const row of group)world.set(addr(row[0],row[1]),row);
    const outgoing=new Map();
    for(const row of world.values())if(row){
      const [s,r,d]=row;
      names.add(s);names.add(d);
      insist(readable(s)&&readable(d)&&roles.has(+r.slice(1)),"unsupported_graph");
      if(!outgoing.has(s))outgoing.set(s,[]);
      outgoing.get(s).push(row);
    }
    function go(root,node,path,seen){
      for(const row of outgoing.get(node)||[]){
        insist(++visits<=20000,"graph_limit");
        const target=row[2];
        if(seen.has(target))continue;
        const t=[...path,row],ids=t.map(v=>+v[1].slice(1));
        if(t.length>=2){
          const q="「"+root+"」的"+ids.map(r=>roles.get(r)).join("的")+"是什么？";
          if(!table.has(q))table.set(q,{root,ids,ends:new Set()});
          table.get(q).ends.add(key(row));
          insist(table.size<=512,"query_limit");
        }
        if(t.length<4)go(root,target,t,new Set([...seen,target]));
      }
    }
    for(const root of outgoing.keys())go(root,root,[],new Set([root]));
  }
  return {table,names};
}
function program(text,response,before) {
  const m=/^「([^「」]+)」((?:的[^的是？?]+){2,4})是(?:谁|什么|哪里)[？?]$/u.exec(text);
  let subject,ids;
  if(m){
    subject=m[1];
    ids=m[2].split("的").slice(1).map(v=>reverse.get(v));
    insist(ids.every(Boolean),"unrecognized_program");
    if(response.answer!==null)insist(equal(ids,response.relations),"unexpected_program");
  }else{
    insist(response.status==="hypothesis","no_before_witness");
    const subjects=[...before.names].filter(s=>text.endsWith(" of "+s+"?"));
    insist(subjects.length===1,"ambiguous_anchor");
    subject=subjects[0];ids=response.relations;
  }
  return "「"+subject+"」的"+ids.map(r=>roles.get(r)).join("的")+"是什么？";
}
function isTarget(record,edge){
  return !!record&&record.ends.size===1&&record.ends.has(key(edge));
}
function observe(cell,text){
  if(cell.probes.has(text))return cell.probes.get(text);
  const r=cell.organ.dispatch({op:"query",lane:cell.lane,text,expected:cell.state});
  insist(r.status!=="rejected"&&r.status!=="budget","invalid_probe");
  const result={answer:r.answer,status:r.status,relations:r.relations};
  cell.probes.set(text,result);
  return result;
}
function prepare(before,old,edge,queries,retained) {
  const from=edge.slice(0,3);
  return {
    verify:queries.map(text=>{
      const response=observe(old,text);
      const q=program(text,response,before);
      insist(isTarget(before.table.get(q),from),"not_authorized_program");
      if(response.answer===null)insist(text.startsWith("「")&&["inactive","declined"].includes(response.status),"ambiguous_before");
      else insist(response.answer===edge[2],"old_mismatch");
      return {text,q};
    }),
    retain:retained.map(text=>[text,observe(old,text)])
  };
}
function validate(before,after,old,next,edge,spec,report){
  const from=edge.slice(0,3),to=[edge[0],edge[1],edge[3]];
  for(const {text,q} of spec.verify){
    const label=observe(next,text);
    report.explicit++;
    insist(label.status==="hypothesis"&&label.answer===to[2]&&
      equal(label.relations,before.table.get(q).ids)&&isTarget(after.table.get(q),to),"target_not_verified");
  }
  for(const [text,response] of spec.retain){
    report.retained++;
    insist(equal(response,observe(next,text)),"retention_failure");
  }
  const all=new Set([...before.table.keys(),...after.table.keys()]);
  insist(all.size<=512,"query_limit");
  for(const q of all){
    report.canonical++;
    const pre=observe(old,q),post=observe(next,q),record=before.table.get(q);
    const targeted=isTarget(record,from);
    if(targeted){
      insist(isTarget(after.table.get(q),to),"ambiguous_result");
      if(pre.answer!==null||post.answer!==null){
        insist(post.answer===edge[3]&&equal(post.relations,record.ids),"incomplete_correction");
        report.entailments++;
      }
    } else {
      insist(pre.answer===post.answer&&equal(pre.relations,post.relations),"collateral_change");
    }
  }
}

function init(data){
  const organ=makeOrgan(data),lane="parent",got=organ.dispatch({op:"state",lane});
  insist(got.state,"model");
  return {organ,lane,state:got.state,probes:new Map()};
}
function applyStep(cell,op){
  const next=cell.organ.dispatch({...op,lane:cell.lane,expected:cell.state});
  insist(next.state,"engine_rejected");
  cell.lane=next.lane;
  cell.state=next.state;
  cell.probes.clear();
}
function open(root,steps,branch){
  const candidate=init(root);
  if(branch)applyStep(candidate,{op:"fork",name:"working"});
  for(const op of steps)applyStep(candidate,op);
  return candidate;
}
function roll(cell,count,id){
  for(let j=0;j<count;j++)applyStep(cell,{op:"undo"});
  insist(cell.state.id===id,"rollback_mismatch");
}
function version(cell,expected){
  insist(fields(expected,["id","epoch"])&&expected.id===cell.state.id&&
    Number.isSafeInteger(expected.epoch)&&expected.epoch===cell.state.epoch,"stale");
}
function accept(result){return {...result,...POLICY}}

export function makeRepair(data){
  const root=copy(data);
  let graph=unpack(root),live=init(root),catalog0=catalog(graph);
  const log=[],applied=[];
  function view(extra={}){return accept({lane:live.lane,state:{...live.state},...extra})}
  function dispatch(raw){
    const attempts=[];
    try{
      insist(record(raw)&&typeof raw.op==="string","bad_request");
      const message=key(raw);
      insist(message.length<=65536,"request_limit");
      const m=JSON.parse(message);
      if(m.op==="state"){
        insist(fields(m,["op"]),"shape");
        return view();
      }
      if(m.op==="query"){
        insist(fields(m,["op","text"])||fields(m,["op","text","expected"]),"shape");
        if(own(m,"expected"))version(live,m.expected);
        return live.organ.dispatch({op:"query",lane:live.lane,text:m.text,expected:live.state});
      }
      insist(m.op==="correct"||m.op==="revert","unsupported");
      insist(m.authorized===true,"no_permission");
      version(live,m.expected);
      const common=["op","expected","authorized"];
      if(m.op==="revert"){
        insist(fields(m,common),"shape");
        insist(applied.length,"no_history");
        const rec=applied[applied.length-1];
        const candidate=open(root,log,true);
        roll(candidate,rec.count,rec.id);
        for(const [text,label] of rec.probes)insist(equal(observe(candidate,text),label),"restoration_mismatch");
        live=candidate;
        graph=rec.graph;
        catalog0=rec.catalog;
        applied.pop();
        for(let j=0;j<rec.count;j++)log.push({op:"undo"});
        return view({status:"reverted",undos:rec.count,restored:rec.probes.length,
          scratchForks:1,replayedWrites:log.length-rec.count});
      }
      insist(fields(m,[...common,"edge","verify","retain"]),"shape");
      const {edge,verify,retain}=m;
      insist(Array.isArray(edge)&&edge.length===4&&Array.isArray(verify)&&Array.isArray(retain)&&
        verify.length>=1&&verify.length<=8&&retain.length<=24&&
        [...verify,...retain].every(x=>typeof x==="string"&&x.length>0&&x.trim()===x),"obligations");
      const variants=claim(graph,edge);
      live.probes.clear();
      const spec=prepare(catalog0,live,edge,verify,retain);
      for(const plan of variants){
        const report={plan:plan.name,writes:plan.ops.length,scratchForks:Number(!!plan.ops.length),
          replayedWrites:plan.ops.length?log.length:0,explicit:0,retained:0,canonical:0,
          entailments:0,discardUndos:0};
        attempts.push(report);
        const branch=live.lane==="parent"&&plan.ops.length>0;
        if(plan.ops.length)insist(log.length+plan.ops.length<=128,"replay_limit");
        const candidate=plan.ops.length?open(root,log,true):live;
        insist(candidate.state.id===live.state.id&&candidate.state.epoch===live.state.epoch,"replay_mismatch");
        let n=0;
        try{
          for(const op of plan.ops){applyStep(candidate,op);n++}
          const updated=change(graph,plan.ops),after=catalog(updated);
          validate(catalog0,after,live,candidate,edge,spec,report);
          if(plan.ops.length){
            const probes=new Set([...verify,...retain,...catalog0.table.keys(),...after.table.keys()]);
            applied.push({count:n,id:live.state.id,graph,catalog:catalog0,
              probes:Array.from(probes,text=>[text,observe(live,text)])});
            log.push(...plan.ops);
            graph=updated;catalog0=after;live=candidate;
          }
          report.distinctNextReads=candidate.probes.size;
          report.outcome="passed";
          return view({status:n?"corrected":"unchanged",forks:Number(branch),writes:n,attempts});
        }catch(err){
          roll(candidate,n,live.state.id);
          report.discardUndos=n;
          for(const text of new Set([...verify,...retain]))insist(equal(observe(candidate,text),observe(live,text)),"rollback_changed");
          report.discardVerified=true;
          if(!(err instanceof Refusal))throw err;
          report.outcome=err.message;
        }
      }
      return view({status:"rejected",reason:attempts[attempts.length-1].outcome,attempts});
    } catch(e){
      return view({status:"rejected",reason:e instanceof Refusal?e.message:"bad_request",attempts});
    }
  }
  return Object.freeze({dispatch});
}
