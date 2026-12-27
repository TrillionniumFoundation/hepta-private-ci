/* Cross-check the first returned summary against the prior locked candidate traffic.
 * This excludes controls' raw scores and row-level labels. Later, --full also binds all outputs.
 */
export function reconcile(actions,config,trial,unpack) {
  function check(p) {if (!p) throw new Error("candidate receipt mismatch");}
  const equal = (a,b,text) => {
    const [p,q=1n] = String(text).split("/").map(BigInt);
    check(BigInt(a)*q===BigInt(b)*p);
  };
  check(actions.mode==="fresh" && actions.arms[0]==="candidate");
  const results={};
  for (const [tag,[topic,,col,rate,scale,mode,limit]] of Object.entries(config.cases)) {
    const [n,orders]=actions.cases[topic];
    const panel=trial.report[tag];
    const candidate=panel.policies.candidate;
    check(n===panel.families && orders.length===panel.permutations && orders.length===64);
    const tally=Object.fromEntries(actions.columns.slice(1).map(k=>[k,0]));
    const choice={};
    const ready=[];
    const ids=config.routes[tag].candidate;
    for (const record of orders) {
      const all=unpack(record[3][tag][2],actions.columns.length);
      check(all.length===actions.arms.length);
      const selected=all[0];
      const code=selected[0];
      check(ids.includes(code) && record[1]===0);
      choice[code]=(choice[code]||0)+1;
      const start=selected[actions.columns.indexOf("ready")]-1;
      check(start>0 && start<n);
      if (mode!=="count") check(code===ids[Number((mode==="short")!==(start<=limit))]);
      ready.push(start);
      for(let i=1;i<selected.length;i++) tally[actions.columns[i]]+=selected[i];
    }
    check(JSON.stringify(choice)===JSON.stringify(candidate.choices));
    const m=candidate.sum_fields;
    for(const [name,x] of Object.entries(tally)) check(x===m[name]);
    check(m.reads*5+orders.length*(n+1)===m.packet_bytes);
    check(m.hits*5-m.alerts===m.raw && m.losses===candidate.harmed_units);
    check(m.net_scaled===m.raw*scale-rate*(col===2?m.reads:m.persistent+m.selector));
    equal(m.net_scaled,scale,candidate.net);
    for (const metric of [panel.against_frozen,panel.against_per_order]) {
      check(metric.wins+metric.ties+metric.losses===64);
      const [num,den=1] = String(metric.total).split("/").map(Number);
      equal(num,den*64,metric.mean);
    }
    results[tag]={choices:choice,wait:[Math.min(...ready),Math.max(...ready)],
      bytes:["packet_bytes","binding_ids","ready","requests","current_keys","answers","family_ends","harness"]
        .reduce((s,key)=>s+tally[key],0)};
  }
  const m=trial.report.mms;
  check(m.against_frozen.wins===6 && !m.strict_test && !m.protected_test);
  let rejected=0n,comb=1n;
  for(let i=0;i<m.against_frozen.wins;i++){rejected+=comb;comb=comb*(64n-BigInt(i))/BigInt(i+1);}
  const total=1n<<64n;
  const primary=total-rejected;
  let universe=1n;
  for(let i=1n;i<=40n;i++) universe*=i;
  equal(primary,total,m.sign_tail[0]);
  equal(4160n,universe,m.sign_tail[1]);
  equal(primary*universe+4160n*total,universe*total,m.sign_tail[2]);
  return results;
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

import {createHash} from "node:crypto";
const trial=read("score_receipt.json");
const totals=reconcile(read("fresh_actions.json"),read("choices.json"),trial,unpack);
assert.deepEqual(totals,read("matched_receipt.json"));
if(process.argv.includes("--full")) {
  for (const [file,spec] of Object.entries(trial.files)) {
    const bytes=readFileSync(new URL(file,import.meta.url));
    assert.equal(bytes.length,spec.bytes);
    assert.equal(createHash("sha256").update(bytes).digest("hex"),spec.sha256);
  }
  const full=read("fresh_report.json");
  for(const [tag,row] of Object.entries(trial.report))
    for (const [key,val] of Object.entries(row))
      if (key==="policies") assert.deepEqual(val.candidate,full[tag][key].candidate);
      else assert.deepEqual(val,full[tag][key]);
}
console.log(JSON.stringify(totals));
