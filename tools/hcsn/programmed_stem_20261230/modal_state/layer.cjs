'use strict'
// Author six complete motor columns in an existing 10 x 20 x 128 F32LE head.
// No change to the old addresses, transducers, or source dynamics.
const labels = ['hypothesis','rejected','withdrawn']
const glyphs = [
  '11d1dd1d11 455393a5a67778 7a7b',
  '41a1d4d9ad4d191441 44aa a44a',
  '511458 14b4d6dbbd3d'
]
const notes = ['037','703','370','741','174','417']
const widths = ['10101001','11010101','01001010','00101010','01011001','10110101']
const base = 14
const map = '青贝宁知松ÉáéøćėŠš'
const address = x => map.includes(x) ? map.indexOf(x)+1 : x.charCodeAt(0)
function check(x) { if (!x) throw new Error('invalid output state or head') }
function pop(x) { let n=0; for (;x;x>>>=1) n+=x&1; return n }
function number(v,b) { return Array.from(v).reduce((s,x,i)=>s+(Number(x)<<(b*i)),0) }

function program(i) {
  check(Number.isInteger(i) && i>=0 && i<6)
  const row=[]
  for (const path of glyphs[i%3].split(' ')) {
    for (let k=0;k<path.length;k+=2)
      row.push(512+(k?256:0)+parseInt(path.slice(k,k+2),16))
  }
  check(row.length<=18)
  while(row.length<18) row.push(0)
  return row.concat(512+number(notes[i],3),768+number(widths[i],1))
}

function commands(c) {
  return c.ink.concat(512+number(c.tone,3),768+number(c.touch,1))
}
function words(cells) {
  const a=Array.from({length:128},()=>Array(20).fill(0))
  for (const c of cells) a[address(c.label)]=commands(c)
  check(cells.length===108 && a.filter(row=>row[18]).length===108)
  return a
}

// Two-event HCSN boundary. Initial source drive 0 or .8, query drive zero.
function source(x) {
  let b=.5,a=.5
  for (const drive of [x,0]) {
    const y=.825-drive, r=Math.exp(-y), d=-Math.expm1(-y)
    const c=d*d*(469/2474*(2+r)+2944/11133*(3+2*r+r*r)) + 640/3711*(y*r**4-d)
    const p=(1+3*y)*Math.exp(-3*y), h=(.625+.5*y)*r*r
    const rate=.5+h, eq=.5/rate
    const steady=(3*Math.min(1,Math.max(c,0))+9*p+4*eq*h)/16
    const t=.35,z=Math.abs(rate-.75)*t
    const g=.1875*h*t*Math.exp(-Math.min(rate,.75)*t)*(-Math.expm1(-z))/z
    b += -Math.expm1(-.75*t)*(steady-b)+g*(a-eq)
    a += -Math.expm1(-rate*t)*(eq-a)
  }
  return 6*(b-.375)
}
const hit=source(.8), miss=source(0)
const off=(m,i,j)=>4*((m*20+i)*128+j)
function view(a) { return new DataView(a.buffer,a.byteOffset,a.byteLength) }
function compileColumn(row) {
  const out=new Uint8Array(800)
  for (let m=0;m<10;m++) {
    const signs=row.map(v=>2*((v>>m)&1)-1)
    const mean=signs.reduce((x,y)=>x+y)*miss/(hit+19*miss)
    for (let i=0;i<20;i++) {
      const value=Math.sqrt(38)*(signs[i]-mean)/(hit-miss)*(129/128)
      view(out).setFloat32(4*(m*20+i),value,true)
    }
  }
  return out
}
function replace(head,start,columns) {
  check(head.length===102400 && Number.isInteger(start) && start>=0 &&
        columns.length%800===0 && start+columns.length/800<=128)
  const out=new Uint8Array(head)
  for(let j=0;j<columns.length/800;j++) for(let k=0;k<200;k++)
    out.set(columns.subarray(j*800+4*k,j*800+4*k+4),4*(k*128+start+j))
  return out
}
function rebuild(raw,cells) {
  const rows=words(cells)
  const cols=new Uint8Array(102400)
  for(let j=0;j<128;j++) cols.set(compileColumn(rows[j]),800*j)
  const original=replace(new Uint8Array(102400),0,cols)
  check(original.every((x,i)=>x===raw[i]))
  const patch=new Uint8Array(4800)
  for(let i=0;i<6;i++) {
    check(rows[base+i].every(x=>x===0))
    patch.set(compileColumn(program(i)),800*i)
  }
  const next=replace(raw,base,patch)
  const restored=replace(next,base,cols.subarray(800*base,800*(base+6)))
  check(restored.every((x,i)=>x===raw[i]))
  return {patch,next}
}

// Compile projections for all 128 queries. No program or address table in
// the recurrence, given only the stored output tensor.
function project(raw) {
  check(raw.length===102400)
  const w=view(raw), scores=Array.from({length:128},()=>new Float64Array(200))
  const gains=Array.from({length:8},(_,i)=>1/(1+128**(2*i-1)))
  for (let m=0;m<10;m++) for (let j=0;j<128;j++) {
    const row=Array.from({length:20},(_,i)=>w.getFloat32(off(m,i,j),true))
    const offset=miss*row.reduce((x,y)=>x+y)
    for(let i=0;i<20;i++) row[i]=(offset+(hit-miss)*row[i])/Math.sqrt(38)
    for(let k=0;k<128;k++) {
      const gain=gains[pop(k^j)], output=scores[k]
      for (let i=0;i<20;i++) output[10*i+m]+=gain*row[i]
    }
  }
  return scores
}

const Q=2**24
function even(x) {
  const a=Math.floor(x)
  return x-a===.5 ? a+(a&1) : Math.round(x)
}
function modes(dt) {
  const strip=Math.PI/6
  const h=2*Math.PI*strip/Math.log1p(8/(Math.cos(strip)*.01))
  const cutoff=Math.log(16*h/(Math.PI*.01*-Math.expm1(-h)))
  const n=Math.ceil(cutoff/h)-1
  const grid=Array.from({length:2*n+1},(_,i)=>{
    const x=(i-n)*h, e=Math.exp(-Math.abs(x))
    return {t:even(-Math.expm1(-dt*Math.exp(2*x))*Q), w:2*h/Math.PI*e/(1+e*e)}
  })
  const sum=grid.reduce((s,x)=>s+x.w,0)
  for (const v of grid) v.w/=sum
  return grid
}
function lerp(a,b,t) {
  // All products and sums are integers no larger than 2^48.
  return Math.floor((a*(Q-t)+b*t)/Q)
}
function render(scores,query,dt=4) {
  const grid=modes(dt), q=new Uint32Array(grid.length*200)
  let margin=.5
  const rows=query.map(j=>{
    check(Number.isInteger(j) && j>=0 && j<128)
    const row=Array(20).fill(0)
    for(let i=0;i<200;i++) {
      const v=scores[j][i]
      check(.94<Math.abs(v) && Math.abs(v)<1.06)
      const b=even(Math.max(0,Math.min(1,(1+v)/2))*Q)
      let s=0
      for(let k=0;k<grid.length;k++) {
        const index=i*grid.length+k
        q[index]=lerp(q[index],b,grid[k].t)
        s+=q[index]/Q*grid[k].w
      }
      margin=Math.min(margin,Math.abs(s-.5))
      if (s>.5) row[Math.floor(i/10)] |= 1<<(i%10)
    }
    return row
  })
  return {rows,margin}
}

// Bound output separation for arbitrary preceding memory in [0,1].
function bound(scores,dt=4) {
  const grid=modes(dt)
  let min=Infinity,max=0
  for(const a of scores) for (const x of a) {
    min=Math.min(min,Math.abs(x))
    max=Math.max(max,Math.abs(x))
  }
  const lo=even((1-min)/2*Q),hi=even((1+min)/2*Q)
  const lower=grid.reduce((s,v)=>s+v.w*lerp(0,hi,v.t)/Q,0)
  const upper=grid.reduce((s,v)=>s+v.w*lerp(Q,lo,v.t)/Q,0)
  return {modes:grid.length,minPPM:Math.floor(min*1e6),maxPPM:Math.ceil(max*1e6),
          guaranteedPPM:Math.floor(Math.min(lower-.5,.5-upper)*1e6)}
}

function query(record) {
  check(record && record.authority==='DENY_ALL' && record.external_actions===0)
  const i=labels.indexOf(record.status)
  check(i>=0)
  // For refusal or withdrawal never fetch, encode or emit the answer.
  const s=i===0 ? record.answer : ' '
  check(typeof s==='string' && s.length>0 && s.length<=38 && (i!==0 || s.trim()===s))
  const body=Array.from(s,c=>{
    const j=address(c)
    check(map.includes(c) || (j>=32 && j<=126))
    return j
  })
  return [base+i,...body,base+3+i]
}

module.exports={labels,program,commands,base,replace,words,rebuild,project,render,bound,query}
