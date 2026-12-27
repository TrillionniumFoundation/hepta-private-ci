/* Validate the selected records, billing identities and every reported aggregate.
 * The Python program enumerates the menus and verifies selected actions independently.
 */
export function verifyCeilings(data, scores, config, unpack) {
  const require = ok => {if (!ok) throw new Error("ceiling inconsistency");};
  const gcd = (a,b) => b === 0 ? Math.abs(a) : gcd(b,a%b);
  const ratio = (a,b) => {
    const g = gcd(a,b);
    return g === b ? String(a/g) : String(a/g)+"/"+String(b/g);
  };
  const sum = a => a.reduce((p,q) => p+q,0);
  const slots = [];
  for (let n=1; n<=12; n++) for(let i=0;i<=n;i++) for(let j=0;j<=n-i;j++) slots.push([i,j,n-i-j]);
  const proof = {};
  for (const [topic, cases] of Object.entries(data.details)) {
    const [, exact, col, unit, scale] = config.cases[topic];
    const width = scores.arms.length;
    const records = unpack(scores.pages[topic][1],scores.fields.length);
    const frozen = config.benchmark.map(b => scores.arms.indexOf(b));
    const charged = scores.fields.indexOf("net_scaled");
    require(cases.length*width === records.length);
    proof[topic]={};
    for (const [profile, models] of [["basic",4],["bound",12]]) {
      const history = [],less=[],all=[],comparison=[];
      let covered=0,atLeast=0,zeroSource=0;
      for (const [d,[benchmark,menus]] of cases.entries()) {
        const rows = records.slice(d*width,(d+1)*width);
        require(benchmark === Math.max(...frozen.map(i=>rows[i][charged])));
        const safe=[];
        const harmful=[];
        for (const [j,[card,acceptable,best,eligible,minimum]] of menus[profile].entries()) {
          const n = j+1;
          const combinations = exact?[3,33,55]:[36,198,220];
          require(card === combinations[j]*models);
          require(acceptable>=0 && acceptable<=card && (eligible===null)===(acceptable===0));
          for (const entry of [best,eligible,minimum]) {
            if (entry===null) continue;
            const [id,net,raw,damage,alerts,hits,reads,persistent]=entry;
            const q=slots[Math.floor(id/12)];
            require(id%12<models && q.filter(Boolean).length===n && (!exact || sum(q)===12));
            require(raw===5*hits-alerts && hits<=alerts && damage>=0 && damage<=alerts-hits);
            require(net===raw*scale-unit*(col===2?reads:persistent));
            require(reads===sum(q)*(rows[0][17]/2-rows[0][13]+1));
            require(net<=best[1] && damage>=minimum[3]);
          }
          require((acceptable!==0)===(minimum[3]===0));
          require(eligible===null || eligible[3]===0);
          if (best[3]===0) require(best[0]===eligible[0]);
          safe.push(eligible===null?0:Math.max(0,eligible[1]));
          harmful.push(minimum[3]);
          if (n===3) all.push(Math.max(0,best[1]));
        }
        history.push(safe[2]);
        less.push(Math.max(safe[0],safe[1]));
        comparison.push(benchmark);
        atLeast+=harmful[2];
        if (safe[2]>0) covered++;
        if (menus[profile][2][1]===0) zeroSource++;
      }
      const summary=data.summary[topic][profile];
      require(summary.positive_orders===covered && summary.forced_min_harm===atLeast);
      require(summary.mean===ratio(sum(history),scale*history.length));
      require(summary.unlimited===ratio(sum(all),scale*history.length));
      for (const [tag,other] of [["against_protected",less],["against_frozen",comparison]]) {
        const table=summary[tag];
        const diff=history.map((v,i)=>v-other[i]);
        require(table.mean===ratio(sum(diff),scale*history.length));
        require(table.wins===diff.filter(x=>x>0).length && table.losses===diff.filter(x=>x<0).length);
        require(table.ties===diff.filter(x=>x===0).length);
      }
      if (topic==="mms" && history.length===64) {
        require(summary.required===40);
        require(summary.upper_clears===(sum(history)>sum(comparison) && summary.against_frozen.wins>=40));
      }
      proof[topic][profile]={orders:cases.length,noUndamaged:zeroSource,
                              forcedMinHarm:atLeast,positive:covered};
    }
  }
  return proof;
}

import { readFileSync } from "node:fs";
import { inflateSync } from "node:zlib";


function unpack(base64, width) {
  const buf = inflateSync(Buffer.from(base64, "base64"));
  if (buf.length % (4*width)) throw new Error("partial record");
  return Array.from({length: buf.length/(4*width)}, (_, i) =>
    Array.from({length: width}, (_, j) => buf.readInt32LE((i*width+j)*4)));
}
function read(name) {
  return JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
}

const mode = process.argv[2];
if (!["old","fresh"].includes(mode)) throw new Error("pass old or fresh");
const out = verifyCeilings(read(mode+"_protected.json"),read(mode+"_scores.json"),
                           read("choices.json"),unpack);
console.log(JSON.stringify(out,null,2));
