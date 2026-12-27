/* Descriptive extrema after observing the fresh panel, with simultaneous order-only bounds. */
export function auditPairs(config,scores,decode) {
  const need = value => {if(!value)throw new Error("invalid two-head comparison");};
  const out={};
  const denom=1000000n;
  for(const [name,meta] of Object.entries(config.cases)){
    const rows=decode(scores.pages[name][1],scores.fields.length);
    const width=scores.arms.length, arms=scores.arms;
    need(rows.length===64*width && scores.fields[2]==="losses" && scores.fields[5]==="net_scaled");
    const result={wins:0,ties:0,losses:0,netGap:0,denominator:64*meta[4],
                  eitherCanBeSafe:0,forcedHarmSum:0,positiveNet:0,allSafeGap:0};
    for(let j=0;j<64;j++) {
      const read = tag => rows[j*width+arms.indexOf(tag)];
      const pair = ["left","right"].map(read);
      const base = Math.max(...config.benchmark.map(tag=>read(tag)[5]));
      const minBad = Math.min(...pair.map(v=>v[2]));
      const free = Math.max(0,...pair.map(v=>v[5]));
      const safe = Math.max(0,...pair.filter(v=>v[2]===0).map(v=>v[5]));
      const gap = free-base;
      result.wins+=Number(gap>0);
      result.ties+=Number(gap===0);
      result.losses+=Number(gap<0);
      result.netGap+=gap;
      result.eitherCanBeSafe+=Number(minBad===0);
      result.forcedHarmSum+=minBad;
      result.positiveNet+=Number(free>0);
      result.allSafeGap+=safe-base;
    }
    need(result.eitherCanBeSafe===0 && result.netGap<0);
    let n=Number(rows[0][17])/2, factorial=1n;
    need(scores.fields[17]==="family_ends" && Number.isInteger(n));
    for(let j=2;j<=n;j++) factorial*=BigInt(j);
    // A separate family of four one-sided bounds. All 64 rows harm on each side.
    const rejected=i => (i**64n*factorial+4160n*denom**64n)*80n<=factorial*denom**64n;
    let lo=0n,hi=denom;
    while(hi>lo+1n){
      const mid=(lo+hi)/2n;
      if(rejected(mid))lo=mid;
      else hi=mid;
    }
    need(rejected(lo) && !rejected(hi));
    result.bothHarmLowerPPM=Number(lo);
    out[name]=result;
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

const out=auditPairs(read("choices.json"),read("fresh_scores.json"),unpack);
assert.deepEqual(out,read("pair_extrema.json"));
console.log(JSON.stringify(out));
