/* Simultaneous, order-only bounds for the four frozen comparisons and harm indicators. */
export function intervals(report) {
  const insist = ok => {if (!ok) throw new Error("invalid order statistic");};
  const G = 1000000n;
  const den = G**64n;
  const bin = [1n];
  for (let j=1n;j<=64n;j++) bin.push(bin.at(-1)*(65n-j)/j);
  const goals = {mms:40,mms12:40,mobile12:32,service:21};
  const result = {};
  for (const [topic,n] of Object.entries(goals)) {
    const rec = report[topic];
    insist(rec.families===n && rec.permutations===64);
    let factorial = 1n;
    for (let j=2n;j<=BigInt(n);j++) factorial*=j;
    function reject(i,k) {
      let numer = 0n;
      for(let j=k;j<=64;j++) numer+=bin[j]*i**BigInt(j)*(G-i)**BigInt(64-j);
      // 16 one-sided endpoints. Add one whole-panel exclusion bound to each test.
      return (numer*factorial+den*4160n)*320n <= den*factorial;
    }
    function lower(k) {
      if (k===0) return 0n;
      let low=0n,high=G;
      while (high>low+1n) {
        const mid=(low+high)/2n;
        if (reject(mid,k)) low=mid;
        else high=mid;
      }
      insist(reject(low,k) && !reject(high,k));
      return low;
    }
    function bound(k) {
      insist(Number.isSafeInteger(k) && k>=0 && k<=64);
      return {count:k,low:Number(lower(k)),high:Number(G-lower(64-k))};
    }
    const {wins,losses,ties}=rec.against_frozen;
    insist(wins+losses+ties===64);
    result[topic]={strictWin:bound(wins),anyHarm:bound(rec.policies.candidate.harmed_orders)};
  }
  return {scale:Number(G),tailDenominator:320,estimates:result};
}

import { readFileSync } from "node:fs";
const panel=JSON.parse(readFileSync(new URL("score_receipt.json",import.meta.url),"utf8")).report;
console.log(JSON.stringify(intervals(panel),null,2));
