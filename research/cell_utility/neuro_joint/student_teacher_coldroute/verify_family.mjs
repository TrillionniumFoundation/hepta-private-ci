/* Audit the complete fee ledger and nesting of implemented masks. */
export function checkMasks(config,prior,trial,summary,decode){
  function check(v){if(!v)throw new Error("family record mismatch");}
  function equal(a,b,t){const [n,d=1]=t.split("/").map(Number);check(a*d===b*n);}
  const receipt={};
  for(const [topic,[,,col,rate,scale]] of Object.entries(config.cases)){
    const old=decode(prior.pages[topic][1],prior.fields.length);
    const rows=decode(trial.pages[topic][1],trial.fields.length);
    const arms=trial.arms.length, gates=trial.gates.length;
    const rivals=config.benchmark.filter(x=>x!=="silent").map(k=>trial.arms.indexOf(k));
    check(arms===12 && gates===6 && rows.length===64*arms*gates);
    check(trial.gates.join(",")==="original,pooled,any,each,robust,all_positive");
    const row=(j,a,k)=>rows[(j*arms+a)*gates+k];
    const byOrder=[];
    let changed=0;
    for(let j=0;j<64;j++){
      const rivalsByGate=trial.gates.map((_,k)=>Math.max(0,...rivals.map(i=>row(j,i,k)[5])));
      byOrder.push(rivalsByGate);
      for(let a=0;a<arms;a++){
        const base=old[j*prior.arms.length+prior.arms.indexOf(trial.arms[a])];
        check(base.every((v,i)=>v===row(j,a,0)[i]));
        for(let k=0;k<gates;k++){
          const x=row(j,a,k);
          check(x[0]===base[0] && x[1]===5*x[4]-x[3] && x[2]<=x[3]-x[4]);
          check(x[5]===scale*x[1]-rate*(col===2?x[6]:x[11]+x[12]));
          for(let i=6;i<x.length;i++) check(x[i]===base[i]+Number(k>0&&i===12));
          changed+=Number(x[3]!==base[3]);
        }
        for(const [small,large] of [[5,3],[3,1],[4,1],[1,2],[2,0]]){
          const x=row(j,a,small),y=row(j,a,large);
          check(x[3]<=y[3] && x[4]<=y[4] && x[3]-x[4]<=y[3]-y[4]);
        }
      }
    }
    for(let a=0;a<arms;a++)for(let k=0;k<gates;k++){
      const expected=summary[topic][trial.arms[a]][trial.gates[k]];
      const entries=byOrder.map((_,j)=>row(j,a,k));
      const sum=col=>entries.reduce((s,e)=>s+e[col],0);
      for(let i=1;i<trial.fields.length;i++)check(expected.totals[trial.fields[i]]===sum(i));
      equal(sum(5),scale*64,expected.net_mean);
      equal(scale*sum(1)-sum(5),scale,expected.fee);
      check(expected.harmed_orders===entries.filter(e=>e[2]>0).length);
      check(expected.safe_positive===entries.filter(e=>e[2]===0&&e[5]>0).length);
      check(expected.positive_orders===entries.filter(e=>e[5]>0).length);
      for(const [key,fn] of [["against_original",v=>v[0]],["against_enlarged",v=>Math.max(...v)],
                            ["against_same",v=>v[k]]]){
        const diff=entries.map((e,j)=>e[5]-fn(byOrder[j]));
        const r=expected[key];
        check(r.wins===diff.filter(v=>v>0).length && r.losses===diff.filter(v=>v<0).length);
        check(r.ties===diff.filter(v=>v===0).length);
        const total=diff.reduce((a,b)=>a+b,0);
        equal(total,64*scale,r.mean);
        equal(total,scale,r.total);
        equal(Math.min(...diff),scale,r.minimum);
        equal(Math.max(...diff),scale,r.maximum);
      }
    }
    receipt[topic]={checked:rows.length,changed};
  }
  return receipt;
}

import { readFileSync } from "node:fs";
import { inflateSync } from "node:zlib";
import { strict as assert } from "node:assert";

function unpack(base64, width) {
  const buf = inflateSync(Buffer.from(base64, "base64"));
  if (buf.length % (4*width)) throw new Error("partial record");
  return Array.from({length: buf.length/(4*width)}, (_, i) =>
    Array.from({length: width}, (_, j) => buf.readInt32LE((i*width+j)*4)));
}
function read(name) {
  return JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
}

const checks=checkMasks(read("choices.json"),read("fresh_scores.json"),read("family_scores.json"),
                        read("family_report.json"),unpack);
assert.deepEqual(checks,read("family_checked.json"));
console.log(JSON.stringify(checks));
