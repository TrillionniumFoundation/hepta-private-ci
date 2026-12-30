import {readFileSync,writeFileSync,lstatSync} from "node:fs";
import {join} from "node:path";
import {checked,digest,need,mean} from "./history_probe.mjs";
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
const IDS={"17809":"9aac8e4a9fa1afa4b8af20d99effecfa92e03c05","17818":"6278a8ed39f10485cf9f3ac498635afb5ea2f4b4","17826":"5b2b56fcb945e5ce822e349265739f9981d10d2b"};
function completeAnalysis(read){
 const raw=n=>checked(read(IDS[n]),IDS[n]);
 const a=raw(17809),b=raw(17818),c=raw(17826);
 const init=JSON.parse(utf(a)),test=JSON.parse(utf(b)),gate=JSON.parse(utf(c));
 need(a.length===5410292&&b.length===898491&&c.length===764&&test.gate_sha256===digest(c),'input binding');
 const fields=['correct','wrong','completed','read','cost','reward','utility'];
 const equal=(x,y)=>need(Math.abs(x-y)<1e-10,'summary mismatch');
 function summarize(rows,which,rate){
   const groups=new Map();
   let calls=0;
   for(const item of rows){
     let name=which===1?item.policy:item.family;
     let group=groups.get(name)||new Map();
     let key=JSON.stringify([item.seed,item.session]);
     need(!group.has(key),'duplicate arm');
     const fee=which===1?item.charged_read_cost:item.charged_cost;
     need(item.label_access_after_terminal===true&&item.counts.READ===item.counts.content_invocations&&
          item.counts.READ===item.counts.packet_file_reads&&item.completed_jobs===item.counts.FIRE&&
          0<=item.correct_jobs&&item.correct_jobs<=item.completed_jobs&&item.completed_jobs<=2,'record');
     const good=item.correct_jobs,bad=item.completed_jobs-good;
     equal(good-bad,item.reward);equal(good-bad-fee,item.utility);calls+=item.counts.READ;
     group.set(key,{seed:item.seed,correct:good,wrong:bad,completed:item.completed_jobs,read:item.counts.READ,cost:fee,reward:good-bad,utility:item.utility});
     groups.set(name,group);
   }
   let base=groups.get('ordinary_boundary'),learned=groups.get(which===1?'learned_value':'full_value');
   const keys=[...base.keys()],seeds=[...new Set([...base.values()].map(v=>v.seed))].sort((x,y)=>x-y);
   need(base.size===200&&seeds.length===5&&groups.size===(which===1?7:4),'population');
   let policies={};
   for(const [name,values] of groups){
     need(values.size===keys.length&&keys.every(k=>values.has(k)),'pairing');
     let score=Object.fromEntries(fields.map(k=>[k,mean(keys.map(i=>values.get(i)[k]))]));
     let up=(which===1?init.analysis.summaries:test.summaries).find(r=>which===1?r.policy===name&&r.multiplier===rate:r.family===name);
     equal(score.utility,up.mean_utility);
     equal(score.completed,which===1?up.completed_jobs_per_session:up.mean_completed_jobs);
     equal(score.read,which===1?up.mean_READ:up.mean_reads);
     policies[name]=score;
   }
   const diff=keys.map(k=>learned.get(k).utility-base.get(k).utility);
   let perSeed=seeds.map(s=>{
     let v=keys.filter(k=>base.get(k).seed===s).map(k=>learned.get(k).utility-base.get(k).utility);
     need(v.length===40,'cohort');return mean(v);
   });
   let ref=which===1?init.analysis.primary_contrasts.find(r=>r.multiplier===rate):test.primary;
   equal(ref.mean,mean(perSeed));
   perSeed.forEach((z,i)=>equal(z,ref.paired_seed_differences[i]));
   const d=Object.fromEntries(fields.map(k=>[k,mean(keys.map(i=>learned.get(i)[k]-base.get(i)[k]))]));
   equal(d.utility,d.correct-d.wrong-d.cost);
   const leaveOneOut=seeds.map((s,i)=>mean(perSeed.filter((_,j)=>i!==j)));
   return {sessions:keys.length,positions:rows.length,registration_multiplier:rate,read_events:calls,policies,
           candidate_minus_ordinary:d,per_seed:perSeed,leave_one_seed_out_range:[Math.min(...leaveOneOut),Math.max(...leaveOneOut)],
           session_deltas:{better:diff.filter(z=>z>1e-12).length,worse:diff.filter(z=>z< -1e-12).length,tied:diff.filter(z=>Math.abs(z)<=1e-12).length},
           original_interval:which===1?ref.family95:ref.interval95,original_gate:which===1?ref.corrected_positive:ref.benefit_passed};
 }
 const original=[.5,1.5,3].map(m=>summarize(init.rows.filter(r=>r.multiplier===m),1,m));
 need(original.reduce((s,r)=>s+r.read_events,0) + 640===init.total_actual_content_invocations&&init.rows.length===4200,'events');
 const repair=summarize(test.rows,2,null);
 let qualification={};
 for(let item of gate.details){
   equal(mean(item.seed_regrets),item.mean);equal(Math.max(...item.seed_regrets),item.maximum);
   let pass=item.mean<=.05&&item.maximum<=.08;
   need(pass===item.passed,'gate');
   qualification[item.family]={mean:item.mean,peak:item.maximum,passed:pass};
 }
 return {source_ranks:IDS,distinct_records:3,bytes:a.length+b.length+c.length,rows:init.rows.length+test.rows.length,
   original,reported_calibration_invocations:640,qualification,development_gate:gate.passed,repair};
}

const [cache,target]=process.argv.slice(2);
if(!target)throw Error("use node history_task_value.mjs CACHE OUTPUT");
const out=completeAnalysis(oid=>{
 const p=join(cache,oid),st=lstatSync(p);
 if(!st.isFile()||st.isSymbolicLink()||st.size>5410292)throw Error("record bound");
 return readFileSync(p).toString("base64");
});
writeFileSync(target,JSON.stringify(out,null,2)+"\n",{flag:"wx"});
