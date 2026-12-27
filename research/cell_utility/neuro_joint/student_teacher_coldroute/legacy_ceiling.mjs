/* Reconstruct every safe and unrestricted leader from the pre-existing archives. */
export function oldCeilings(source,credit,cases,old,unpack) {
  function check(ok) {if (!ok) throw new Error("archived row mismatch");}
  check(cases.archive===credit.source);
  const details={},summary={};
  let validated=0;
  const seen=new Set();
  const objective = (a,b) => !a || b[1]>a[1] ? b : a;
  const getValue = record => record ? Math.max(0,record[1]) : 0;
  const gcd = (x,y) => y===0 ? Math.abs(x) : gcd(y,x%y);
  const reduced = (a,b) => {
    const g=gcd(a,b);
    return String(a/g)+(g===b ? "" : "/"+String(b/g));
  };
  for (const [name,[domain,exact,priceColumn,rate,scale]] of Object.entries(cases.cases)) {
    const rows=unpack(old.pages[name][1],old.fields.length);
    details[name]=[];
    for (const [j,order] of ["forward","reverse"].entries()) {
      const key=domain+"/"+order;
      const fees=unpack(source.conditions[key].meters,16);
      const ledger=unpack(credit.conditions[key][1],4);
      const base=Math.max(...cases.benchmark.map(k => rows[j*old.arms.length+old.arms.indexOf(k)][5]));
      const panels={};
      for (const [kind,width] of [["bound",12],["basic",4]]) {
        const group=Array.from({length:3},()=>[0,0,null,null,null]);
        let slot=-1;
        for(let budget=1;budget<=12;budget++)
          for(let a=0;a<=budget;a++)
            for(let b=0;b<=budget-a;b++) {
              slot++;
              if(exact && budget!==12) continue;
              const c=budget-a-b;
              const n=Number(a>0)+Number(b>0)+Number(c>0);
              const out=group[n-1];
              const charge=fees[slot];
              check(charge[0]*budget===charge[1]);
              for(let index=0;index<width;index++) {
                const code=slot*12+index;
                const [raw,harm,alerts,hits]=ledger[code];
                check(raw===5*hits-alerts && harm<=alerts-hits);
                const reads=charge[1];
                const state=charge[10+Math.floor(index/2)];
                const net=scale*raw-rate*(priceColumn===2?reads:state);
                const point=[code,net,raw,harm,alerts,hits,reads,state];
                out[0]++;
                out[2]=objective(out[2],point);
                if (!harm) {
                  out[1]++;
                  out[3]=objective(out[3],point);
                }
                if (!out[4] || harm<out[4][3]) out[4]=point;
                seen.add(key+"/"+code);
                validated++;
              }
            }
        check(slot===453);
        panels[kind]=group;
      }
      details[name].push([base,panels]);
    }
    summary[name]={};
    for(const mode of ["bound","basic"]) {
      const best=[],full=[],rivals=[],frozen=[];
      let forced=0,positive=0;
      for(const [base,table] of details[name]) {
        const [one,two,three]=table[mode];
        best.push(getValue(three[3]));
        full.push(getValue(three[2]));
        rivals.push(Math.max(getValue(one[3]),getValue(two[3])));
        frozen.push(base);
        forced+=three[4][3];
        positive+=Number(getValue(three[3])>0);
      }
      const average = a => reduced(a[0]+a[1],scale*2);
      const compare = r => {
        const d=[best[0]-r[0],best[1]-r[1]];
        return {wins:d.filter(x=>x>0).length,losses:d.filter(x=>x<0).length,
                ties:d.filter(x=>x===0).length,mean:average(d)};
      };
      summary[name][mode]={mean:average(best),unlimited:average(full),positive_orders:positive,
        forced_min_harm:forced,against_frozen:compare(frozen),against_protected:compare(rivals)};
    }
  }
  return {details,summary,examined:validated,unique:seen.size};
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
const base = "../student_teacher_crossdelayedvotes/";

const prior=oldCeilings(read(base+"actions.json"),read(base+"scores.json"),
                        read("choices.json"),read("old_scores.json"),unpack);
assert.deepEqual(prior, read("legacy_ceiling.json"));
if(process.argv.includes("--full")){
  const repeated=read("old_protected.json");
  for (const k of ["details","summary"]) assert.deepEqual(prior[k],repeated[k]);
}
console.log(JSON.stringify(prior.summary));
