'use strict'
// Exact reconstruction from exchange/projection.json, including the reference approximation.
function check(ok, why = "inconsistent reference") { if (!ok) throw Error(why) }
const sum = xs => xs.reduce((s, x) => s + x, 0n)
const abs = x => x < 0n ? -x : x
const ceil = (x, y) => (x + y - 1n) / y
const max = xs => xs.reduce((a, b) => a > b ? a : b)
const min = xs => xs.reduce((a, b) => a < b ? a : b)
const row = (n, fn) => Array.from({length:n}, (_, i) => fn(i))
const zeros = n => Array(n).fill(0n)
const cmp = (x,y) => x < y ? -1 : x === y ? 0 : 1
const Q = 1n << 48n
const MASS = (1728n * Q) ** 48n
const TV = 48n * 3n * 33n // times 1 / Q for the two-board TV allowance
const DEN = 10n ** 18n
const NAMES = ["hidden", "one", "independent", "sizes"]

function letters(proj, baseline) {
  check(proj.mass === 6144 && proj.atoms.length === 132)
  const total = 132n * (256n * 6144n) ** 32n
  return row(288, id => {
    const z = id % 96, size = 1 + Math.floor(id / 96)
    const moves = proj.atoms.map((teacher, j) => teacher.map((v,k) => [
      (j + 1 + (k === 4 ? 6 : k)) % 132, Number(k === 4), BigInt((256-z)*v[0]+z*v[size])
    ]).filter(v => v[2] > 0n))
    let current = [Array(132).fill(1n)]
    for (let j = 0; j < 32; j++) {
      const next = row(j+2, () => zeros(132))
      for (let who = 0; who < 132; who++) {
        for (const [to, gain, p] of moves[who]) {
          for (let i = 0; i <= j; i++) next[i+gain][to] += current[i][who] * p
        }
      }
      current = next
    }
    const hist = current.map(sum)
    const d = BigInt(hist.filter(x => x > 0n).length)
    const scales = hist.map(x => x * (Q - d))
    const weights = scales.map(x => x === 0n ? 0n : x / total + 1n)
    const sorted = row(hist.length, i => i).filter(j => hist[j]).sort(
      (i,j) => cmp(scales[j] % total, scales[i] % total) || i-j)
    const rem = Number(Q - sum(weights))
    check(rem >= 0 && rem < Number(d))
    for (let k = 0; k < rem; k++) weights[sorted[k]]++
    check(sum(weights) === Q && sum(hist) === total)
    check(sum(weights.map((x,j) => abs(x*total - hist[j]*Q))) <= 3n*d*total)
    if (id < 96) check(weights.every((x,j) => x === BigInt(baseline.weights[id][j])))
    return [weights[0], weights[1], sum(weights.slice(2,6)), sum(weights.slice(6))]
  })
}

function shape(n) {
  const factorial = [1n]
  for (let i=1; i<=n; i++) factorial.push(factorial[i-1]*BigInt(i))
  const counts=[], ways=[]
  for (let k=0; k<=n; k++) for (let j=0; j<=k; j++) for (let i=0; i<=j; i++) {
    counts.push([i,j,k])
    ways.push(factorial[n]/(factorial[i]*factorial[j-i]*factorial[k-j]*factorial[n-k]))
  }
  return {n, counts, ways, terms:zeros(counts.length)}
}
function mixture({n, counts, ways, terms}, weights, coefficient) {
  const [a,b,c,d] = weights.map(w => {
    const powers=[1n]
    for (let j=0; j<n; j++) powers.push(powers[j]*w)
    return powers
  })
  for (let t=0; t<counts.length; t++) {
    const [i,j,k] = counts[t]
    terms[t] += (a[i]*b[j-i]) * (c[k-j]*d[n-k]) * ways[t] * coefficient
  }
}
function convolve(x, y) {
  const z=shape(x.n+y.n)
  for (let i=0; i<x.terms.length; i++) {
    const [a,b,c]=x.counts[i], w=x.terms[i]
    if (!w) continue
    for (let j=0; j<y.terms.length; j++) {
      const ids=y.counts[j], r=b+ids[1], s=c+ids[2]
      const rank=a+ids[0]+r*(r+1)/2+s*(s+1)*(s+2)/6
      z.terms[rank]+=w*y.terms[j]
    }
  }
  return z
}
function masses(weights) {
  const pieces=row(3, () => shape(16)), o=shape(48), i=shape(48), s=shape(48)
  const independent=zeros(4), sizes=zeros(4)
  for (let z=0; z<96; z++) {
    const bin=z<8 ? 0 : z<32 ? 1 : 2
    const weight=[72n,24n,9n][bin]
    mixture(pieces[bin], weights[z], 1n)
    mixture(o, weights[z], weight)
    for (let t=0; t<4; t++) {
      independent[t]+=weight*weights[z][t]
      sizes[t]+=weight/3n*(weights[z][t]+weights[z+96][t]+weights[z+192][t])
    }
  }
  mixture(i, independent, 1n)
  mixture(s, sizes, 1n)
  const h=convolve(convolve(pieces[0],pieces[1]),pieces[2])
  const all=[h.terms.map(x => x*(1728n**48n/12288n)),o.terms.map(x => x*1728n**47n),i.terms,s.terms]
  check(all.every(a => a.length===20825 && sum(a)===MASS && min(a)>0n))
  return all
}
function jumpGrid([h,o,i,s], selected) {
  const worst=i.map((x,k) => x>s[k] ? x : s[k])
  const order=row(o.length,x=>x).sort((x,y)=>cmp(o[y]*worst[x],o[x]*worst[y]) || x-y)
  const record=selected.candidates.find(x=>x.power===selected.selected)
  const threshold=MASS>>BigInt(record.power)
  let a=0n,b=0n,t=0
  while (a+i[order[t]]<=threshold && b+s[order[t]]<=threshold) {
    a+=i[order[t]]
    b+=s[order[t++]]
  }
  check(t===record.count)
  // Every adjacent pair is separated by its rational arithmetic midpoint.
  const boundaries=row(2140,j=>{
    const y=BigInt(Math.abs(j-1070))
    let p=129n**y, q=128n**y
    if (j<1070) [p,q]=[q,p]
    return [p*257n,q*256n]
  })
  const steps=h.map((mass,k)=>{
    let l=0,r=2140
    while (l<r) {
      const j=(l+r)>>1
      const [u,v]=boundaries[j]
      if (mass*v>i[k]*u) l=j+1
      else r=j
    }
    return l-1070
  })
  let edited=0
  for (const id of order.slice(0,t)) {
    if (steps[id]!==1070) edited++
    steps[id]=1070
  }
  check(edited===record.modified)
  return steps
}
function classify(laws, steps, meta) {
  const total=laws.map(xs=>{
    const out=zeros(2141)
    for(let j=0; j<steps.length; j++) out[1070+steps[j]]+=xs[j]
    return out
  })
  const mixed=row(2141,i=>sum(total.map(xs=>xs[i])))
  const interior=sum(mixed.slice(1,2140))
  const cuts=meta.cuts.map(x=>1070+x)
  check(cuts.length===7 && cuts[0]===0 && cuts[6]===2139)
  for (let j=1; j<6; j++) {
    const below=sum(mixed.slice(1,cuts[j]))
    check(6n*below<BigInt(j)*interior && BigInt(j)*interior<=6n*(below+mixed[cuts[j]]))
  }
  return total.map(xs=>row(8,j=>sum(xs.slice(j ? cuts[j-1]+1 : 0,j===7 ? 2141 : cuts[j]+1))))
}
function reproduce(src) {
  const source=letters(src.projection,src.baseline)
  const laws=masses(source), steps=jumpGrid(laws,src.duo)
  const bins=classify(laws,steps,src.separate)
  check(bins.every(xs=>sum(xs)===MASS))
  return bins
}

function classes(bins, labels) {
  const rows=labels.map(name=>{
    const [a,b]=name.split("_").map(n=>bins[NAMES.indexOf(n)])
    return a.flatMap(x=>b.map(y=>x*y))
  })
  check(rows.length===12 && rows.every(x=>x.length===64 && sum(x)===MASS*MASS))
  return rows
}
function model(rows, signedScores, p, q, share) {
  check(p>q && q>0n && (share===75 || share===95))
  const lo=min(signedScores), hi=max(signedScores)
  const pows=signedScores.map(x=>p**BigInt(x-lo)*q**BigInt(hi-x))
  const den=p**BigInt(-lo)*q**BigInt(hi)
  const extent=TV*(max(pows)-min(pows))
  const padded=rows.map(xs=>sum(xs.map((x,i)=>x*pows[i]))*Q+MASS*MASS*extent)
  const values=padded.map(y=>ceil(y*DEN,MASS*MASS*den*Q))
  const a=max(values.slice(4)), b=max(values.slice(0,4))
  const mix=a*BigInt(100-share)+b*BigInt(share)
  return {a,b,values,p,q,mix,den,pows,lo,hi}
}
const BASE = 1n<<240n
function times(x,y) { return [x[0]*y[0]/BASE,ceil(x[1]*y[1],BASE)] }
function power(p,q,n) {
  if(n<0) return power(q,p,-n)
  let x=[p*BASE/q,ceil(p*BASE,q)], v=[BASE,BASE]
  for (;n>0;n=Math.floor(n/2)) {
    if (n%2) v=times(v,x)
    x=times(x,x)
  }
  return v
}
const ONE=1n<<42n
function floorDiv(x,y) {return x>=0n ? x/y : -ceil(-x,y)}
function threshold(model, coefficient, n, side) {
  const {p,q,mix}=model
  const multiplier=side===75 ? 1024n : 20n
  const u=times(power(mix,100n*DEN,n), power(coefficient,ONE,1))
  const candidate=Math.ceil((Math.log(Number(multiplier)*Number(coefficient)/Number(ONE))+
    n*Math.log(Number(mix)/1e20))/Math.log1p(Number(p-q)/Number(q)))
  const x=times(u,power(p,q,-candidate))
  check(x[1]*multiplier<=BASE && x[0]*multiplier*p>BASE*q)
  return [side===75 ? candidate : 1-candidate, u]
}
function point(n, parameters, factors) {
  const [a,b]=parameters
  const [c,x]=threshold(a,factors[0],n,75)
  const [d,y]=threshold(b,factors[1],n,95)
  const [l,r]=[times(x,power(a.p,a.q,-c)),times(y,power(b.p,b.q,c-1))]
  check(l[1]*1024n<=BASE && (c<=d ? r[1]*20n<=BASE : r[0]*20n>BASE))
  const cost=x=>Number(min([1000000000000n,ceil(x[1]*1000000000000n,BASE)]))
  return {n,c,d,alpha:cost(l),beta:cost(r),passed:c<=d}
}
function earliest(parameters,factors) {
  check(parameters.every(v=>v.mix<100n*DEN))
  let lo=0,hi=4096
  while (lo+1<hi) {
    const mid=(lo+hi)>>1
    if (point(mid,parameters,factors).passed) hi=mid
    else lo=mid
  }
  const rows=[point(lo,parameters,factors),point(hi,parameters,factors)]
  check(!rows[0].passed && rows[1].passed)
  return rows
}
function regression(src,rows){
  const scores=src.polish.chosen.model.score
  const pair=[model(rows,scores,1025n,1024n,75),model(rows,scores.map(x=>-x),1025n,1024n,95)]
  const ref=src.fit.settings
  const report={}
  for (let j=0; j<2; j++){
    const v=pair[j]
    check(v.a===BigInt(ref[j].upper[0]) && v.b===BigInt(ref[j].upper[1]),"wrong expectation")
    check((v.b>v.a)===(j===0))
    const [num,den]=ref[j].cap.split("/").map(BigInt)
    check(num*100n*DEN===den*v.mix)
  }
  for (const [k,spec] of Object.entries(src.fit.results)) {
    const result=earliest(pair,spec.bounds.map(x=>BigInt(x.consistent)))
    check(result[1].n===spec.decision.first)
    for (const z of result) {
      const old=spec.decision.rows[z.n]
      if(old) check([z.c,z.alpha,z.beta,z.passed].every((x,i)=>x===old[i]))
    }
    report[k]=result
  }
  return report
}


// Any pair of positive exponents for this score vector, using pure product certificates.
function exclude(rows,scores,sign,share,j,k,p,q,T) {
  const N=1611, F=16n
  const X=scores.map(x=>x*sign)
  const P=rows[j].map((x,i)=>BigInt(100-share)*x+BigInt(share)*rows[k][i])
  check(j>=4 && k<4 && sum(P)===100n*MASS*MASS)
  const hi=max(X), lo=min(X), common=p**BigInt(-lo)*q**BigInt(hi)
  const mass=P.map((x,i)=>x*p**BigInt(X[i]-lo)*q**BigInt(hi-X[i]))
  const z=sum(mass)
  const numerator=sum(mass.map((x,i)=>x*BigInt(X[i])))
  const scale=BigInt(N)*F
  const low=floorDiv(numerator*scale,z), high=low+1n
  const Z=power(z,sum(P)*common,N)
  // Check (T * Z^N)^16 > (p/q)^(ceil(16*N*mu)).
  const L=power(T*Z[0],BASE,Number(F)), R=power(p,q,Number(high))
  check(L[0]>R[1])
  const top=sum(P.filter((x,i)=>X[i]===hi))
  check(top*(1n<<100n)>sum(P) && hi>=450 && high<3n*scale && T<=1024n)
  return {sign,share,j,k,p:String(p),q:String(q),T:Number(T),N,low:Number(low),high:Number(high),
    scale:Number(scale),ratioLower:String((L[0]*10n**12n)/R[1])}
}
function prove(rows,scores) {
  const a=exclude(rows,scores,1,75,6,0,92563n,92463n,1024n)
  const b=exclude(rows,scores,-1,95,5,2,5045n,5041n,20n)
  check(a.low+b.low>16)
  const pair=[model(rows,scores,926n,925n,75),model(rows,scores.map(x=>-x),1261n,1260n,95)]
  check(pair[0].b>pair[0].a && pair[1].b<pair[1].a)
  const result=earliest(pair,[ONE,ONE])
  check(result[1].n===1612)
  return {witness:[a,b],upper:pair.map(x=>[String(x.a),String(x.b)]),result}
}


// State values and row weights use 26 fractional bits. Every dot product is
// an exact integer in binary64, including the round-up bias before division.
const GRID=2**26
const G=BigInt(GRID)
function kernel(rows, signedScores, m) {
  const {a,b,pows,den}=m
  const offsets=Array.from(new Set(signedScores)).sort((x,y)=>x-y)
  const group=signedScores.map(x=>offsets.indexOf(x))
  const coeff=[]
  const shift=[]
  for(let i=0;i<rows.length;i++) {
    const sums=zeros(offsets.length)
    for (let k=0;k<64;k++) sums[group[k]]+=rows[i][k]*pows[k]
    const divisor=MASS*MASS*den*(i<4?b:a)
    const upper=sums.map(w=>ceil(G*w*DEN,divisor))
    check(sum(upper)<=G+64n && min(upper)>=0n)
    coeff.push(Float64Array.from(upper,Number))
  }
  const bias=[b,a].map(t=>Number(ceil(TV*G*DEN*max(pows),Q*den*t)))
  check(max(bias)<1024 && GRID*(GRID+64+1024+1)<2**53)
  return {coeff,shift:Int32Array.from(offsets),bias}
}
function caps(rows,signedScores,m,depths) {
  const {p,q,a,b,lo,hi}=m, span=hi-lo
  const {coeff,shift,bias}=kernel(rows,signedScores,m)
  const rate=Number(ceil(G*DEN*q**BigInt(-lo),min([a,b])*p**BigInt(-lo)))
  check(0<rate && rate<GRID && p<1000000n)
  const decay=new Float64Array(span)
  const P=Number(p), Qr=Number(q)
  let term=GRID
  for(let j=0;j<span;j++) {
    term=Math.floor((term*Qr+P-1)/P)
    decay[j]=term
  }
  let old=new Float64Array([GRID]), edge=GRID
  const out={}
  function report(k) {
    let index=0
    for(let j=1;j<old.length;j++) if(old[j]>old[index]) index=j
    const right=Math.floor((edge*Qr+P-1)/P)
    return {peak:old[index],arg:index-k*hi,edge:right,cap:Math.max(right,old[index]),states:old.length}
  }
  out[0]=report(0)
  for(let k=1;k<=max(depths);k++){
    const extended=new Float64Array(old.length+2*span)
    extended.set(old,span)
    for(let i=0;i<span;i++) extended[span+old.length+i]=Math.floor((edge*decay[i]+GRID-1)/GRID)
    const next=new Float64Array(k*span+1)
    for(let i=0;i<12;i++){
      const weights=coeff[i], delta=GRID*bias[i<4?0:1]+GRID-1
      for(let j=0;j<next.length;j++){
        let value=delta
        for(let t=0;t<shift.length;t++) value+=weights[t]*extended[j-lo+shift[t]]
        const v=Math.floor(value/GRID)
        if(v>next[j]) next[j]=Math.min(v,GRID)
      }
    }
    old=next
    edge=Math.floor((rate*edge+GRID-1)/GRID)
    if(depths.includes(k)) out[k]=report(k)
  }
  return {rate,bias,caps:out}
}
function suffix(rows,scores,u,v,depths) {
  const signed=[scores,scores.map(x=>-x)]
  const pair=signed.map((x,i)=>{
    const q=BigInt([u,v][i])
    return model(rows,x,q+1n,q,[75,95][i])
  })
  check(pair[0].b>pair[0].a && pair[1].b<pair[1].a)
  const adjusted=signed.map((x,i)=>caps(rows,x,pair[i],depths))
  const report={}
  for(const depth of depths) {
    const factors=adjusted.map(x=>BigInt(x.caps[depth].cap)*(ONE/G))
    report[depth]=earliest(pair,factors)
  }
  return {u,v,weights:pair.map(x=>[String(x.a),String(x.b)]),grid:GRID,adjusted,report}
}

// Run with Node.js in this directory. All inputs are committed synthetic laws.
const fs = require("node:fs"), path = require("node:path")
function loadJson(name) {
  const source=fs.readFileSync(path.join(__dirname,"../student_teacher_"+name+".json"),"utf8")
  // Preserve integer probability numerators beyond the exact range of binary64.
  const parsed=source.replace(/([ \n])(\d{16,})(?=[,\n])/g,'$1"$2"')
  return JSON.parse(parsed)
}
const src={
  projection:loadJson("exchange/projection"), baseline:loadJson("alphabet/base"),
  ratio:loadJson("ratio/fit"), duo:loadJson("duo/selection"), separate:loadJson("separate/fit"),
  polish:loadJson("round/polish"), fit:loadJson("suffixbound/fit")
}


function run(){
  const bins=reproduce(src)
  const rows=classes(bins,src.ratio.labels)
  const scores=src.polish.chosen.model.score
  const prior=regression(src,rows)
  const optimum=prove(rows,scores)
  const adjusted=suffix(rows,scores,925,1260,[0,1,2,4,8,16,32])
  check(JSON.stringify(optimum.result)===JSON.stringify(adjusted.report[0]))
  return {bins:bins.map(xs=>xs.map(String)),prior,optimum,adjusted}
}
if(require.main===module) process.stdout.write(JSON.stringify(run(),null,2)+"\n")
module.exports={classes,model,point,prove,suffix,regression,earliest,src}
