import {readFileSync} from "node:fs"

function verify(read) {
  const out=read("ratio_invert")
  const U=100000000n, P=1000000000000n
  if (out.log_unit!==Number(U)||out.scale!==Number(P)) throw Error("unit")
  // Compare integer endpoints directly with the 16th order Taylor polynomial.
  // exp(x) - poly16 <= 2 * x^17 / 17! for 0 <= x < 1.
  function bound(m,n,k,D) {
    const a=BigInt(m)-BigInt(k)*U, b=BigInt(n)*U
    if (!(a>=0n && a<b)) throw Error("range")
    let p=1n,q=1n
    for (let i=16n;i>0n;i--) {
      const s=i*b
      p=s*q+a*p
      q*=s
    }
    const w=BigInt(D)*P
    const left=w*(p-q)/q
    if ((left+1n)*q*17n*b<=w*((p-q)*17n*b+2n*a**17n)) throw Error("ambiguous")
    return Number(left)
  }
  let checked=0
  for (const [k,trial,source] of [[6,"plain","pairlog_result"],[11,"matched","strong_receipt"],
                                 [12,"eighth","one_eighth_receipt"]]) {
    const last=read(source).prefixes.at(-1)
    if (last.pairs!==out[trial].pairs || !last.passed || k!==out[trial].k) throw Error("endpoint")
    for (const law of ["independent","learned"]) for (const group of ["iid","ood","pooled"]) {
      const z=last.cert[law].groups[group].log_lower
      const [m,c,r]=[5,8,group==="iid"?11:25].map((d,i)=>bound(z[i],last.pairs,k,d))
      const j=m+Math.floor(c/100)+Math.floor(r/4)
      const v=out[trial].groups[group+"/"+law].floors
      if ([m,r,c,j].some((x,i)=>x!==v[i])) throw Error("effect")
      checked+=4
    }
  }
  return {independent_floors:checked}
}

process.stdout.write(JSON.stringify(verify(k=>JSON.parse(readFileSync(new URL(k+".json",import.meta.url),"utf8"))))+"\n")
