// Post-lock only. Predictions and selection have already been published.
import {readFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {deepStrictEqual} from 'node:assert';
import {chosen,replay} from './mass_transfer.mjs';
const {joint}=await import(pathToFileURL(join(resolve(process.argv[3]),'paired_admission.mjs')));
const read=file=>readFileSync(join(process.argv[2],file),'utf8');
const data=file=>JSON.parse(readFileSync(new URL(file,import.meta.url),'utf8'));

// Scoring
function evaluate(record,lock) {
  const {selection,all_prior}=JSON.parse(read('massive_v.json')).second;
  const p=JSON.parse(read('massive_panel.json'));
  const ids=Object.values(p.ids).flat().map(([id])=>String(id));
  const n=selection.length;
  if(n!==220 || new Set([...ids,...selection.map(([id])=>String(id))]).size!==ids.length+n ||
     all_prior.length!==10*n)throw Error('holdout');
  const seq=m=>Array.from({length:m},(_,i)=>i);
  function build(clean){
    return [null,...record.all.slice(1).map(([,pred])=>selection.map(([,y],h)=>
      seq(6).map(k=>{
        const i=h*10+4+k;
        return clean && all_prior[i]!=='0'?null:Number(pred[i]===y);
      })))];
  }
  function review(f,rows){
    const a=joint(f,rows);
    const totals=rows.map(batch=>batch?batch.reduce((s,r)=>s+r.reduce((t,x)=>t+(x||0),0),0):0);
    const selected=f.map(i=>totals[i]);
    const delta=selected.map((s,i)=>s-totals[i]);
    let bad=0, worst=[],changed=0,allPairs=0;
    for(const e of a.edges) {
      let down=false;
      if(e.a!==e.b)changed++;
      for(const [k,[n,w,l]] of e.pairs.entries()) {
        allPairs+=n;
        if(w<l)down=true;
        if(w-l===a.worst && a.worst<0) worst.push([e.i,e.j,k,w,l]);
      }
      bad+=Number(down);
    }
    return {...a,allPairs,changed,bad,losses:worst,delta,selected,
            total:selected.reduce((x,y)=>x+y),net:delta.reduce((x,y)=>x+y)};
  }
  const candidates={all:seq(16),original:lock.control,first:lock.result.least.f};
  const score=rows=>Object.fromEntries(Object.entries(candidates).map(
    ([k,f])=>[k,review(f,rows)]));
  return {questions:n,complete:score(build(false)),clean:score(build(true))};
}

// CLI
const prediction=replay(), lock=data('mass_transfer.json');
deepStrictEqual(chosen(prediction),lock);
const report=evaluate(prediction,lock);
deepStrictEqual(report,data('mass_transfer_score.json'));
for(const [group,g] of Object.entries(report)) if(typeof g==='object')
  for(const [key,a] of Object.entries(g))
    console.log(group,key,a.total,a.net,a.bad,a.declines,a.worst,a.pass,a.evidence);
