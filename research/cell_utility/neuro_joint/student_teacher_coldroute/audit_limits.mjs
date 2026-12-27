/* Independent validation of charged envelopes and the comparison against executable arms. */
export function auditLimits(conf,scores,old,limits,decode) {
  const insist = x => {if(!x) throw new Error("inconsistent limit record");};
  const sizes=[];
  for(let n=1;n<=12;n++)for(let a=0;a<=n;a++)for(let b=0;b<=n-a;b++)sizes.push([a,b,n-a-b]);
  const modes=["original","pooled","split","family"];
  const out={};
  const sum=a=>a.reduce((u,v)=>u+v,0);
  const ratio=(a,b,t)=>{
    const [x,y=1]=t.split("/").map(Number);
    insist(x*b===a*y && Number.isSafeInteger(a*y) && Number.isSafeInteger(x*b));
  };
  for(const [name,[,exact,col,rate,den]] of Object.entries(conf.cases)){
    const pages=decode(scores.pages[name][1],scores.fields.length);
    const arms=scores.arms.length, gates=scores.gates.length;
    const candidates=conf.benchmark.filter(k=>k!=="silent").map(x=>scores.arms.indexOf(x));
    const values=limits.results[name];
    const baselines=[];
    const tally={candidateChecks:0,paidDecreases:0,freeRefinements:0,headChanges:0};
    const decrease={};
    insist(values.length===64);
    for(const [j,record] of values.entries()){
      const panel=pages.slice(j*arms*gates,(j+1)*arms*gates);
      const n=panel[0][17]/2, active=n+1-panel[0][13];
      const valid=panel.filter((v,i)=>candidates.includes(Math.floor(i/gates)));
      const frozen=Math.max(0,...valid.filter((v,i)=>i%gates===0).map(v=>v[5]));
      const enlarged=Math.max(0,...valid.map(v=>v[5]));
      const oldRow=old.details[name][j];
      insist(frozen===oldRow[0] && enlarged>=frozen);
      baselines.push([frozen,enlarged]);
      const storage=(kind,layout)=>{
        const levels=[0,sum(layout)+1,layout.reduce((p,v)=>p*(v+1),1),n];
        return Math.ceil(levels[kind]/8);
      };
      for (const scope of ["bound","basic"]) {
        for (let m=0;m<3;m++){
          const prior=oldRow[1][scope][m][3];
          let last=Math.max(0,prior?prior[1]:0), lastPaid=last;
          for(const [kind,mode] of modes.entries()){
            const pair=record[mode][scope][m];
            for(const [paid,v] of pair.entries()){
              const [id,ticks,gross,alerts,hits,kept,reads,state,extra]=v;
              const s=sizes[Math.floor(id/12)];
              insist(scope==="bound" || id%12<4);
              insist(s.filter(Boolean).length===m+1 && (!exact || sum(s)===12));
              insist(reads===active*sum(s) && kept>=0 && kept<=active);
              insist(gross===5*hits-alerts && gross>=0 && hits<=alerts);
              insist(extra===paid*storage(kind,s));
              insist(ticks===gross*den-rate*(col===2?reads:state+extra));
              if(scope==="basic")insist(record[mode].bound[m][paid][1]>=ticks);
              tally.candidateChecks++;
            }
            const [free,paid]=pair;
            const cost=col===2?0:rate*storage(kind,sizes[Math.floor(free[0]/12)]);
            insist(free[1]>=paid[1] && paid[1]>=free[1]-cost);
            const hi=Math.max(0,free[1]),lo=Math.max(0,paid[1]);
            insist(kind===0 ? hi===last : hi>=last);
            if(hi>last)tally.freeRefinements++;
            if(lo<lastPaid){
              tally.paidDecreases++;
              const k=scope+"/"+(m+1)+"/"+mode;
              if(!decrease[k])decrease[k]=[j,lastPaid,lo];
            }
            if(free[0]!==paid[0]) tally.headChanges++;
            last=hi;
            lastPaid=lo;
          }
        }
        for(const [i,line] of panel.entries()){
          const [id,,harm,,,ticks]=line;
          if(harm!==0 || scope==="basic"&&id%12>=4)continue;
          const q=sizes[Math.floor(id/12)].filter(Boolean).length;
          const k=i%gates,mode=k===0?"original":k===2||k===3?"split":"pooled";
          insist(ticks<=Math.max(0,record[mode][scope][q-1][0][1]));
        }
      }
    }
    for(const [key,actual] of Object.entries(limits.summary[name])){
      const [mode,scope,fee]=key.split("/");
      const k=Number(fee==="paid");
      const rows=values.map(r=>r[mode][scope].map(v=>v[k]));
      const best=rows.map(v=>Math.max(v[2][1],0));
      const fewer=rows.map(v=>Math.max(v[0][1],v[1][1],0));
      ratio(sum(best),64*den,actual.mean);
      insist(best.filter(v=>v>0).length===actual.positive);
      insist(new Set(rows.map(v=>v[2][0])).size===actual.distinct_heads);
      for (const [comparison,rival] of [["against_original",baselines.map(v=>v[0])],
             ["against_enlarged",baselines.map(v=>v[1])],["against_fewer",fewer]]){
        const row=actual[comparison];
        const diff=best.map((v,i)=>v-rival[i]);
        ratio(sum(diff),64*den,row.mean);
        insist(row.wins===diff.filter(v=>v>0).length && row.ties===diff.filter(v=>v===0).length);
        insist(row.losses===diff.filter(v=>v<0).length);
      }
    }
    out[name]={tally,decrease};
  }
  return out;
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

const found=auditLimits(read("choices.json"),read("family_scores.json"),
                        read("fresh_protected.json"),read("family_limits.json"),unpack);
assert.deepEqual(found,read("limits_checked.json"));
console.log(JSON.stringify(found));
