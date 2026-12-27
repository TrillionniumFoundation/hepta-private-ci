// Independent outward-rounded integer check of both adjacent grid points.
// BigInt is used before doing any arithmetic on the data.
function verify(rows, group) {
  function requireFact(test) {
    if (!test) throw new Error("invalid input or unsuccessful endpoint check");
  }
  requireFact(Array.isArray(rows) && rows.length === 2048);
  const series = [[], [], []];
  for (const r of rows) {
    requireFact(Array.isArray(r) && r.length === 2 && r.every(Number.isSafeInteger));
    const [d, c] = r.map(BigInt);
    requireFact(d >= 0n && d <= 6000000000000n && c >= 0n && c <= 2000000000000n);
    series[0].push(100n*d);
    series[1].push(100n*c);
    series[2].push(d + 100n*c);
  }
  function reject(a, m) {
    if (m === 0n) return true;  // floor at zero
    const unit = 1n << 128n;
    let low = 0n, high = 0n;
    for (let j=16n; j>=0n; --j) {
      const den = m << j;
      let l = unit, u = unit;
      for (const x of a) {
        const b = den - m + x;
        l = l*b/den;
        u = (u*b + den-1n)/den;
        if (u===0n) break;
      }
      low += l;
      high += u;
    }
    if (low >= 61200n*unit) return true;
    if (high < 61200n*unit) return false;
    throw new Error("insufficient interval precision");
  }
  const grid = [];
  for (const [i,k] of ["calls","mean","joint"].entries()) {
    const out = group[k], a = series[i];
    requireFact(Number.isSafeInteger(out.grid) && out.grid>=0 && out.n===a.length);
    requireFact(a.filter(v=>v>0n).length===out.positive);
    requireFact(a.reduce((x,y)=>x+y,0n)===BigInt(out.total));
    const m = BigInt(out.grid);
    requireFact(reject(a,m) && !reject(a,m+1n));
    grid.push(m);
  }
  const [p,q] = group.lower.split("/").map(BigInt);
  const split = grid[0]+100n*grid[1], joint = 100n*grid[2];
  requireFact(q>0n && p*10000000000000000n===q*(split>joint?split:joint));
  return 3;
}
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
const read=(p)=>readFileSync(new URL(p,import.meta.url));
const hash=(b)=>createHash("sha256").update(b).digest("hex");
const doc=JSON.parse(read("bounds.json").toString().replace(/"total":(\d+)/g,'"total":"$1"'));
if (doc.alpha!=="1/200" || doc.scale!==1e14 ||
    hash(read("PROTOCOL.zh.md"))!==doc.protocol || hash(read("solve.py"))!==doc.source)
  throw new Error("invalid protocol");
let items=0;
for (const panel of ["plain","stress"]) {
  for (const law of ["guard","learned","independent"]) {
    const file="d_"+panel+"_"+law+".json";
    const raw=read("../e6_static_guard/"+file);
    const group=doc.groups[file];
    if (hash(raw)!==group.pin) throw new Error("changed input");
    items+=verify(JSON.parse(raw.toString()),group);
  }
}
if (items!==18) throw new Error("missing group");
console.log("verified",items);
