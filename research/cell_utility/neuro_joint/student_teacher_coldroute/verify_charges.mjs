/* Independently reconstruct the pressure comparison from the two predecessor ledgers.
 * No invocation of the Python trial or loader. All fees and differences use integer ticks.
 */
export function checkCharges(config, actions, ledger, fields) {
  function require(ok) {
    if (!ok) throw new Error("inconsistent campaign table");
  }
  require(config.archive === ledger.source);
  const slots = [];
  for (let n=1; n<=12; n++) {
    for (let a=0; a<=n; a++) {
      for (let b=0; b<=n-a; b++) slots.push([a,b,n-a-b]);
    }
  }
  const answer = {};
  for (const [tag, settings] of Object.entries(config.cases)) {
    const [topic, full, column, unit, scale] = settings;
    const cases = config.routes[tag];
    const actors = cases.candidate;
    const records = [];
    for (const [d, order] of ["forward","reverse"].entries()) {
      const test = topic + "/" + order;
      const keys = actions.conditions[test];
      const scores = fields(ledger.conditions[test][1],4);
      const usage = fields(keys.meters,16);
      require(usage.length === slots.length && scores.length === 12*slots.length);
      const same = id => usage[Math.floor(id/12)];
      function charge(id, wrong, tableBytes) {
        const block = same(id);
        const k = slots[Math.floor(id/12)].reduce((s,v) => s+v,0);
        require(block[1] === k*block[0] && block[2] === keys.families.length+1+5*block[1]);
        const [gain,,calls,right] = scores[id];
        require(gain === 5*right - calls);
        const quantity = column === 2 ? block[wrong ? 0 : 1]
                                      : block[10+Math.floor((id%12)/2)] + tableBytes;
        require(column === 2 || column === 7);
        return gain*scale - unit*quantity;
      }
      const strongest = [0,0];
      const fixed = [null,null];
      const first = [null,null];
      for (let id=0; id<scores.length; id++) {
        const row = slots[Math.floor(id/12)];
        if (full && row.reduce((a,b)=>a+b,0)!==12) continue;
        const n = row.filter(x=>x>0).length;
        if (n>2) continue;
        for (const wrong of [false,true]) {
          const tab = wrong ? first : fixed;
          const value = charge(id,wrong,0);
          if (tab[n-1]===null || value>tab[n-1][1]) tab[n-1]=[id,value];
          strongest[Number(wrong)] = Math.max(strongest[Number(wrong)],value);
        }
      }
      let frozen = 0;
      for (const name of config.benchmark) {
        const head = cases[name];
        if (!head.length) continue;
        const id = head.length === 1 ? head[0] : head[d];
        frozen = Math.max(frozen,charge(id,false,head.length === 1 ? 2 : 7));
      }
      const candidate = charge(actors[d],false,7);
      require(strongest[0] >= frozen);
      records.push({
        code:actors[d],scale,precommittedGap:candidate-frozen,
        correctedGap:candidate-strongest[0],priorGap:candidate-strongest[1],
        correctedWinners:fixed,priorWinners:first
      });
    }
    answer[tag]=records;
  }
  return answer;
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
const out = checkCharges(read("choices.json"), read(base+"actions.json"),
                         read(base+"scores.json"), unpack);
assert.deepEqual(out, read("charges.json"));
console.log(JSON.stringify(out));
