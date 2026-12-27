/* Exact branch-count check from binomial moments, with no orientation enumeration. */
export function counts(trial) {
  const comb = (n,k) => {
    let z=1n;
    for (let i=1; i<=k; i++) z=z*(n+1n-BigInt(i))/BigInt(i);
    return z;
  };
  const assert = ok => {if (!ok) throw new Error("invalid exposure coefficient");};
  const same = (num,den,text) => {
    const [a,b=1n]=text.split("/").map(BigInt);
    assert(a*den===b*num);
  };
  const rates = {};
  for (const [tag,entry] of Object.entries(trial.exposure)) {
    const [a,b,c]=entry.classes.map(BigInt);
    const n=a+b+c;
    const denom=comb(n,64)<<64n;
    const v=Array(65).fill(0n);
    for (let j=0;j<=64;j++) {
      let marked=0n;
      for (let h=0;h<=j;h++)
        marked+=(comb(b,h)*comb(c,j-h))<<BigInt(64-h);
      const moment=marked*comb(n-BigInt(j),64-j);
      for (let k=0;k<=j;k++)
        v[k]+=((j-k)%2===0?1n:-1n)*moment*comb(BigInt(j),k);
    }
    let cumulative=0n, first=0n,second=0n;
    const quantiles=[];
    for (const [k,x] of v.entries()) {
      assert(x>=0n);
      const [l,u]=entry.profile_1e12[k].map(BigInt);
      assert(u-l>=0n && u-l<=1n && l*denom<=x*10n**12n && x*10n**12n<=u*denom);
      cumulative+=x;
      first+=BigInt(k)*x;
      second+=BigInt(k*k)*x;
      while (quantiles.length<3 && cumulative*40n>=denom*[1n,20n,39n][quantiles.length])
        quantiles.push(k);
    }
    assert(cumulative===denom && quantiles.every((x,i)=>x===entry.quantiles[i]));
    same(first,denom,entry.mean);
    same(first,64n*denom,entry.left);
    same(second*denom-first*first,denom*denom,entry.variance);
    same(b+1n+2n*c,2n*(n+1n),entry.full_left);
    same(4160n,2n*(n+1n),entry.exclusion_tv_bound);
    rates[tag]=quantiles;
  }
  return rates;
}

import {readFileSync} from "node:fs";
const source = JSON.parse(readFileSync(new URL("exposure.json",import.meta.url),"utf8"));
console.log(JSON.stringify(counts(source)));
