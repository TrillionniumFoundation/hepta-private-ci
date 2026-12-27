/* Per-permutation control and exact charge decomposition. No resampling. */
export function decompose(config, scores, decode) {
  const result = {};
  function verify(rule) {
    if (!rule) throw new Error("route or cost mismatch");
  }
  for (const [name, parameters] of Object.entries(config.cases)) {
    const [, , costColumn, unit, scale] = parameters;
    const d = costColumn === 7 ? 5*unit : 0;
    const [first, second] = config.routes[name].candidate;
    verify(first !== second);
    const keys = scores.fields;
    const raw = decode(scores.pages[name][1], keys.length);
    const count = raw.length / scores.arms.length;
    verify(Number.isSafeInteger(count) && count > 0 && count <= 64);
    const records = Array.from({length: count}, (_, index) => {
      const group = {};
      for (const [j,arm] of scores.arms.entries()) {
        const row = raw[index*scores.arms.length+j];
        group[arm] = Object.fromEntries(keys.map((k,i) => [k,row[i]]));
      }
      const {candidate, flipped, left, right, silent} = group;
      verify(left.id === first && right.id === second && silent.net_scaled === 0);
      const chooseLeft = candidate.id === first;
      for (const [selector, single] of [[candidate,chooseLeft?left:right],
                                        [flipped,chooseLeft?right:left]]) {
        for (const key of keys) {
          if (key === "selector") verify(selector[key] === 7 && single[key] === 2);
          else if (key === "net_scaled") verify(selector[key]+d === single[key]);
          else verify(selector[key] === single[key]);
        }
      }
      const diff = left.net_scaled - right.net_scaled;
      const rivals = (names) => Math.max(...names.map(k => group[k].net_scaled));
      return {
        group, chooseLeft, diff,
        frozen: rivals(config.benchmark),
        pressure: rivals(["best_single","best_double","silent"]),
        perfect: Math.max(left.net_scaled, right.net_scaled)
      };
    });
    const sum = (expr) => records.reduce((a,r) => a+expr(r),0);
    const net = (arm) => sum(r => r.group[arm].net_scaled);
    const n = sum(r => Number(r.chooseLeft));
    const x = sum(r => r.chooseLeft?r.diff:0);
    const y = sum(r => r.chooseLeft?0:-r.diff);
    const total = net("candidate");
    const staticBest = Math.max(net("left"),net("right"));
    const gap = total-staticBest;
    const income = total + count*d;
    verify(gap === Math.min(x,y)-count*d);
    verify(income === net("right")+x && income === net("left")+y);
    const branchBest = total + Math.max(0,-x) + Math.max(0,-y);
    const perfect = sum(r => r.perfect);
    verify(branchBest >= total && branchBest >= net("flipped"));
    verify(perfect >= branchBest + count*d);
    const policies = {};
    for (const key of ["candidate","flipped","left","right","fixed_3"]) {
      policies[key] = {
        ticks: net(key),
        damagedUnits: sum(r => r.group[key].losses),
        damagedOrders: sum(r => Number(r.group[key].losses>0))
      };
    }
    result[name] = {
      count, scale, d, meanDenominator: count*scale,
      branchLeft: [n,x], branchRight: [count-n,y],
      policies, staticBest, branchBest, perfect,
      gaps: {
        staticBest: gap, allowingSilence: total-Math.max(staticBest,0),
        priorFixedTriple: total-net("fixed_3"),
        frozen: total-sum(r => r.frozen), pressure: total-sum(r => r.pressure),
        branchBest: total-branchBest, perfect: total-perfect
      }
    };
  }
  return result;
}

/* Synthetic checks. Run against the same pure function used by the archived-panel audit. */
function testDecomposition() {
  const config = {cases:{mobile:[null,true,7,5,356]},routes:{mobile:{candidate:[3,4]}},
                  benchmark:["altern","silent"]};
  const arms = ["left","right","fixed_3","candidate","flipped","silent","altern","best_single","best_double"];
  const fields = ["id","losses","selector","net_scaled","requests"];
  const table = (n,m,pick) => {
    const left = [3,2,2,n,4], right = [4,0,2,m,6];
    function route(row) {return [row[0],row[1],7,row[3]-25,row[4]];}
    const off = [-1,0,0,0,0];
    return [left,right,left,route(pick?left:right),route(pick?right:left),off,off,off,off];
  };
  const replay = (...rows) => decompose(config,{arms,fields,pages:{mobile:[null,rows.flat()]}},v=>v).mobile;
  const check = cond => {if (!cond) throw new Error("bad decomposition")};
  const x = replay(table(100,25,true),table(20,80,false));
  check(x.gaps.staticBest === 10 && x.gaps.perfect === -50);
  check(x.gaps.branchBest === 0 && x.policies.candidate.damagedUnits === 2);
  const y = replay(table(100,25,false),table(20,80,true));
  check(y.gaps.staticBest === -125 && y.gaps.branchBest === -135);
  const z = replay(table(100,25,true),table(20,80,true));
  check(z.gaps.staticBest === -50 && z.gaps.branchBest === 0);
  check(z.branchRight[0] === 0 && z.branchRight[1] === 0);
  const t = replay(table(-80,-130,true),table(-130,-80,false));
  check(t.gaps.allowingSilence === -210 && t.gaps.staticBest === 0);
  const invalid = table(1,2,true);
  invalid[3][4]++;
  let rejected = false;
  try {replay(invalid);} catch {rejected = true;}
  check(rejected);
}

testDecomposition();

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
const out = decompose(read("choices.json"), read(mode+"_scores.json"), unpack);
console.log(JSON.stringify(out,null,2));
