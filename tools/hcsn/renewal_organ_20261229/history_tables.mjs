import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function csv(source){
 const table=[]; let row=[],s='',state='start';
 function field(){row.push(s);s='';state='start'}
 function end(){field();if(row.some(t=>t!==''))table.push(row);row=[];}
 for(let i=0;i<source.length;i++){
   let c=source[i];
   if(state==='quoted'){
     if(c==='"'){if(source[i+1]==='"'){s+=c;i++;}else state='closed'}
     else s+=c;
   }else if(c===',')field();
   else if(c==='\n'||c==='\r'){if(c==='\r'&&source[i+1]==='\n')i++;end()}
   else if(c==='"'){need(state==='start','misplaced quote');state='quoted'}
   else {need(state!=='closed','after quoted value');s+=c;state='unquoted'}
 }
 need(state!=='quoted','unclosed quote');
 if(s||row.length||state==='closed')end();
 return table;
}
function number(s){return /^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?$/.test(s)&&Number.isFinite(Number(s))}
function loadTables(map,read){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='2b90719b4d14f71bc7ecd411e2b80bb84fe1b6d35fe27ed39828435d86bb9814','T inventory');
 need(JSON.stringify(csv('one,two\r\n"a,""b""",\r\nx,"y\nz"\n'))===JSON.stringify([['one','two'],['a,"b"',''],['x','y\nz']]),'csv test');
 let tables={},rows=[],stats={files:0,bytes:0,data_rows:0,cells:0,numeric:0,blank:0,nonfinite_symbols:0,duplicate_header_files:0};
 for(const [label,oid] of Object.entries(map)){
   const raw=checked(read(oid),oid);need(raw.length<=2625000,'size');
   const [head,...body]=csv(utf(raw).replace(/^\uFEFF/,''));
   need(head?.length&&body.every(r=>r.length===head.length),'rectangular '+label);
   let nums=0,blank=0,nf=0,dupes=+(new Set(head).size!==head.length);
   for(const r of body)for(let s of r){
     s=s.trim();if(!s)blank++;else if(number(s))nums++;else if(/^[+-]?(?:infinity|inf|nan)$/i.test(s))nf++;
   }
   stats.files++;stats.bytes+=raw.length;stats.data_rows+=body.length;stats.cells+=head.length*body.length;
   stats.numeric+=nums;stats.blank+=blank;stats.nonfinite_symbols+=nf;stats.duplicate_header_files+=dupes;
   rows.push([+label.slice(1),raw.length,head.length,body.length,nums,blank,nf,dupes]);
   tables[label]={head,body};
 }
 function records(i,columns){
   const {head,body}=tables['T'+i];
   need(columns.every(c=>head.includes(c))&&new Set(head).size===head.length,'headers');
   return body.map(row=>Object.fromEntries(head.map((h,j)=>[h,number(row[j])?Number(row[j]):row[j]])));
 }
 return {records,report:{stats,columns:['T0','bytes','headers','rows','numeric','blank','nonfinite_symbols','duplicate_header'],rows}};
}
function compare(map,read){
 const {records,report}=loadTables(map,read);
 const total=(rows,key)=>rows.reduce((a,t)=>{need(Number.isFinite(t[key]),'number '+key);return a+t[key]},0);
 const avg=(rows,key)=>total(rows,key)/rows.length;
 const unique=(rows,key)=>new Set(rows.map(t=>t[key])).size;
 const groups= (rows,keys)=>{
   const m=new Map();for(let r of rows){const k=JSON.stringify(keys.map(h=>r[h]));if(!m.has(k))m.set(k,[]);m.get(k).push(r)}return [...m.values()];
 };
 const gate=records(23791,['before','frozen','reencoded','after','accepted','iteration','mode','limit']);
 const success=gate.filter(t=>t.accepted>0),short=success.filter(t=>t.accepted<1);
 const risk=gate.filter(r=>r.frozen<r.before&&r.reencoded>r.before);
 const riskyReduced=risk.filter(r=>r.accepted>0);
 const example=[...risk].sort((a,b)=>(b.reencoded-b.before)-(a.reencoded-a.before))[0];
 const gateGroups=groups(gate,['mode','limit']);
 for(const rs of gateGroups)for(let i=0;i<rs.length;i++){
    const t=rs[i];need(t.iteration===i+1&&(!i||rs[i-1].after===t.before),'editing chain');
    need([0,.125,.25,.5,1].includes(t.accepted),'admissible step');
    need((t.accepted>0?t.after<t.before-1e-11:t.before===t.after),'gate acceptance');
    need(t.accepted!==1||t.after===t.reencoded,'whole step');
 }
 report.directgate={T:23791,steps:gate.length,configs:gateGroups.length,frozen_benefit:gate.filter(t=>t.frozen<t.before).length,
    reencoded_harm_after_frozen_benefit:risk.length,reencoded_harm_more_than_1e_11:risk.filter(t=>t.reencoded-t.before>1e-11).length,
    accepted:success.length,shortened:short.length,harm_recovered_by_shortening:riskyReduced.length,reject:gate.length-success.length,
    surrogate_cumulative_for_fixed_before:total(gate,'frozen')-total(gate,'before'),
    actual_full_cumulative_for_fixed_before:total(gate,'reencoded')-total(gate,'before'),
    max_one_step_harm:example.reencoded-example.before,worst_case:[example.mode,example.limit,example.iteration,example.before,example.frozen,example.reencoded,example.accepted,example.after],
    change_along_accepted_chains:total(gate,'after')-total(gate,'before')};
 const bindings=[[6199,"1B","41","1"],[7759,"1B","128","0"],[8121,"0.1B","128","1"],[10136,"1B","41","0"],[12896,"1B","128","1"],[17586,"0.1B","41","0"],[20593,"0.5B","128","0"],[24561,"0.1B","41","1"],[26178,"0.5B","128","1"],[26382,"0.5B","41","1"],[29389,"0.1B","128","0"],[37517,"0.5B","41","0"]];
 const panels={},fashion=[],spatial=new Map();
 for(let [id,size,k,j] of bindings){
    const rs=records(id,['index','carry_clipped','plain_clipped','reset_clipped']);
    need(rs.length===256&&unique(rs,'index')===256,'image panel size');
    const ids=rs.map(t=>t.index).sort((a,b)=>a-b);
    if(panels[j])need(JSON.stringify(panels[j])===JSON.stringify(ids),'matching panel');
    else panels[j]=ids;
    const key=k+':'+j;
    if(!spatial.has(key))spatial.set(key,new Map(rs.map(r=>[r.index,r.plain_clipped])));
    need(rs.every(r=>r.plain_clipped===spatial.get(key).get(r.index)),'direct control');
    const methods={};for(let s of ['raw','clipped']){
      const a='plain_'+s,b='carry_'+s,c='reset_'+s;
      methods[s]={direct:avg(rs,a),carry:avg(rs,b),reset:avg(rs,c),carry_better_than_direct:rs.filter(r=>r[b]<r[a]).length,
       carry_worse_than_direct:rs.filter(r=>r[b]>r[a]).length,carry_better_than_reset:rs.filter(r=>r[b]<r[c]).length};
    }
    fashion.push({T:id,size,k:+k,panel:+j,...methods});
 }
 report.fashion={exposures:256*fashion.length,unique_ids:new Set(Object.values(panels).flat()).size,
    clipped_carry_worse_than_direct:fashion.reduce((s,r)=>s+r.clipped.carry_worse_than_direct,0),
    raw_carry_worse_than_direct:fashion.reduce((s,r)=>s+r.raw.carry_worse_than_direct,0),
    clipped_carry_better_than_reset:fashion.reduce((s,r)=>s+r.clipped.carry_better_than_reset,0),
    clipped_groups_mean_carry_better_than_reset:fashion.filter(r=>r.clipped.carry<r.clipped.reset).length,
    clipped_excess_loss:fashion.map(r=>r.clipped.carry-r.clipped.direct),panels:fashion};
 const rs=records(3061,['method','seed','order','step','test_acc','test_mse','disagreements']);
 const ref=records(6627,['method','order','seeds','test_acc','test_mse','validation_disagreements']);
 const stats=[];let peak=0;
 for(const r of ref){
    let set=rs.filter(t=>t.method===r.method&&t.order===r.order),end=set.filter(t=>t.step===8);
    need(set.length===8*r.seeds&&end.length===r.seeds&&unique(end,'seed')===r.seeds,'terminal counts');
    need(groups(set,['seed']).every(g=>g.map(t=>t.step).sort().join(',')==='1,2,3,4,5,6,7,8'),'steps');
    need(total(end,'disagreements')===r.validation_disagreements,'summary count');
    peak=Math.max(peak,Math.abs(avg(end,'test_acc')-r.test_acc),Math.abs(avg(end,'test_mse')-r.test_mse));
    stats.push({method:r.method,order:r.order,terminal_seeds:end.length,terminal_test_acc:avg(end,'test_acc'),terminal_test_mse:avg(end,'test_mse'),
       terminal_val_disagreements:total(end,'disagreements'),observed_prefixes:set.filter(r=>Number.isFinite(r.disagreements)).length,observed_prefix_val_disagreements:total(set.filter(r=>Number.isFinite(r.disagreements)),'disagreements')});
 }
 report.rewrite={T:[3061,6627],rows:rs.length,groups:stats.length,max_acc_mse_discrepancy:peak,summary:stats};
 const p=records(15550,['method','count','ball','local','changed','fallback','safe_changes','seed','reverse']);
 report.preserve={T:15550,rows:p.length,summary:groups(p,['method']).map(g=>{
    need(groups(g,['seed','reverse']).length===g.length,'preserve config');
    need(g.every(t=>t.ball<=t.local&&t.local+t.fallback===t.count&&t.safe_changes<=t.changed),'preserve row');
    return {method:g[0].method,rows:g.length,exposures:total(g,'count'),ball:total(g,'ball'),local:total(g,'local'),changed:total(g,'changed'),fallback:total(g,'fallback'),safe_changes:total(g,'safe_changes')};
 })};
 const tr=records(9772,['mode','mask','method','step','accuracy','loss','rms','changed']);
 let pairs=0,gaps=[0,0,0,0];
 for(const g of groups(tr,['mode','mask','step'])){
    const x=g.find(t=>t.method==='shared'),y=g.find(t=>t.method==='woodbury');
    need(x&&y&&unique(g,'method')===g.length,'shared reference');pairs++;
    for(const [k,s] of ['accuracy','loss','rms','changed'].entries())gaps[k]=Math.max(gaps[k],Math.abs(x[s]-y[s]));
 }
 report.update={T:9772,rows:tr.length,shared_woodbury_pairs:pairs,max_gaps_accuracy_loss_rms_changed:gaps,
    hx_av_terminal:tr.filter(t=>t.mode==='hx'&&t.step===8&&t.mask==='av').map(t=>[t.method,t.accuracy,t.changed])};
 return report;
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}
const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(compare(map,read))+'\n',{flag:'wx'});
