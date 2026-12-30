'use strict'
function check(x) { if(!x) throw new Error('failed state experiment') }
const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y)
const h=(a,b)=>a.reduce((d,x,i)=>d+Number(x!==b[i]),0)
const pairs=[[0,1],[0,2],[1,2]]
function distances(rows) {
  return pairs.map(([i,j])=>h(rows[i].tone,rows[j].tone)+h(rows[i].touch,rows[j].touch))
}
function better(a,b) {
  for(let i=0;i<a.length;i++) if (a[i]!==b[i]) return a[i]>b[i]
  return false
}
function baseline(cells) {
  const chars=cells.filter(c=>/^[^A-Za-z0-9 ]$/.test(c.label) && c.label!=='?' &&
                         c.label.charCodeAt(0)<127)
  const question=cells.find(x=>x.label==='?'), options=[]
  for(const x of chars) for(const y of chars) if(x!==y) {
    const r=[question,x,y],d=distances(r)
    const gaps=pairs.flatMap(([i,j])=>r[i].tone.map((v,k)=>Math.abs(v-r[j].tone[k])))
    const spacing=[Math.min(...gaps),Math.min(...d),gaps.reduce((a,b)=>a+b)]
    options.push({text:r.map(c=>c.label).join(''),d,min:Math.min(...d),spacing})
  }
  let single=[-1],repeat,dual=[-1],joint,spaced=[-1],pitch
  for (const x of options) {
    if(better(x.spacing,spaced)) {spaced=x.spacing;pitch=x.text}
    const score=[x.min,x.d[0]+x.d[1]+x.d[2]]
    if(better(score,single)) {single=score;repeat=x.text}
    for (const y of options) {
      const a=x.d[0]+y.d[0],b=x.d[1]+y.d[1],c=x.d[2]+y.d[2]
      const q=[Math.min(a,b,c),Math.min(x.min,y.min),a+b+c]
      if(better(q,dual)) {dual=q;joint=x.text+y.text}
    }
  }
  return {options:options.length,repeat:repeat+repeat,joint,pitch:pitch+pitch}
}

// Fixed for all programs. Missing sensory coordinates contribute zero. Ink
// and SVG across both slots contribute at most one joint mismatch.
function classify(xs,refs) {
  const costs=[]
  let d=Infinity
  for(let i=0;i<3;i++) {
    let g=0,loss=0
    for(let k=0;k<2;k++) {
      const x=xs[k]
      if(!x) continue
      const y=refs[3*k+i]
      for(const f of ['ink','svg']) if(x[f]!=null && x[f]!==y[f]) g=1
      for(const f of ['a','t']) for(let j=0;j<x[f].length;j++)
        if(x[f][j]!=null && x[f][j]!==y[f][j]) loss++
    }
    costs.push(loss+g)
  }
  for(const [i,j] of pairs) {
    let g=0,l=0
    for(let k=0;k<2;k++) {
      const x=xs[k]
      if(!x) continue
      const y=refs[3*k+i],z=refs[3*k+j]
      for(const f of ['ink','svg']) if(x[f]!=null && y[f]!==z[f]) g=1
      for(const f of ['a','t']) for(let q=0;q<x[f].length;q++)
        if(x[f][q]!=null && y[f][q]!==z[f][q]) l++
    }
    d=Math.min(d,g+l)
  }
  const m=Math.min(...costs)
  const hard=costs.indexOf(m)===costs.lastIndexOf(m) ? costs.indexOf(m) : 3
  return [hard,2*m<d ? hard : 3]
}

function subsets(n,k) {
  const result=[]
  function rec(start,a) {
    if(a.length===k) { result.push(a); return }
    for(let i=start;i<n;i++) rec(i+1,[...a,i])
  }
  rec(0,[])
  return result
}
function flip(t,indices) {
  const out=t.slice()
  for(const j of indices) {
    const p=16+38*j
    out.fill(t[p+19]===180 ? 0 : 180,p+11,p+27)
  }
  return out
}
function random(seed) {
  let a=seed
  return ()=>{ a=(Math.imul(a,1664525)+1013904223)>>>0;return a/4294967296 }
}
function distorted(slot,rng,warp,noise,jitter) {
  const pcm=new Int16Array(2880),touch=new Uint8Array(360)
  const offset=Math.round((rng()-.5)*240)
  for(let k=0;k<pcm.length;k++) {
    const t=(k-1440)*(1+warp)+1440-offset, a=Math.floor(t), w=t-a
    const v=(slot.pcm[a]||0)*(1-w)+(slot.pcm[a+1]||0)*w
    const x=.6*v+noise*(2*rng()-1)
    pcm[k]=Math.round(Math.max(-4200,Math.min(4200,x)))
  }
  for(let i=0;i<8;i++) {
    const p=16+38*i,w=slot.touch[p+19]===180?27:11
    const length=Math.max(0,Math.min(38,w+Math.round(jitter*(2*rng()-1))))
    touch.fill(180,p,p+length)
  }
  return {pcm,touch}
}
// Delete the final pen stroke on both geometry views after transduction.
function omitStroke(s) {
  const ink=s.ink.slice()
  let j=17
  while(j>=0 && ink[6*j+5]!==1) j--
  check(j>=0)
  for(let i=j;i<18;i++) ink.fill(0,6*i+2,6*i+6)
  const svg=s.svg.replace(/M[0-9L,]+"/,'"' )
  check(svg!==s.svg)
  return {ink,svg}
}
function trial(control,M) {
  const slots=control.map(c=>M.samples(M.media([c])))
  const refs=slots.map(M.read)
  const table={}
  function add(label,i,x,y) {
    if(!table[label]) table[label]={
      n:0,nearest:[0,0,0],bounded:[0,0,0],falseProposal:[0,0],
      missedProposal:[0,0]}
    const row=table[label]
    row.n++
    const guess=classify([x,y],refs)
    for(let v=0;v<2;v++) {
      const p=guess[v],r=v===0?row.nearest:row.bounded
      r[p===3?2:p===i?0:1]++
      if(i!==0 && p===0) row.falseProposal[v]++
      if(i===0 && p!==0) row.missedProposal[v]++
    }
  }
  const sections=[]
  for(let j=0;j<2;j++) {
    const r=refs.slice(j*3,j*3+3)
    sections.push(pairs.map(([a,b])=>[h(r[a].a,r[b].a),h(r[a].t,r[b].t)]))
  }
  const joined=pairs.map((_,i)=>sections[0][i].map((x,j)=>x+sections[1][i][j]))
  const rng=random(361733), stress=random(7156573)
  for(let i=0;i<3;i++) {
    const s=slots[i], t=slots[i+3]
    add('clean',i,refs[i],refs[i+3])
    add('blank',i,null,null)
    add('strokeLost',i,M.read({...s,...omitStroke(s)}),M.read({...t,...omitStroke(t)}))
    for(let j=0;j<3;j++) if (j!==i) {
      const a=slots[j],b=slots[j+3]
      add('shapeReplayed',i,M.read({...s,ink:a.ink,svg:a.svg}),M.read({...t,ink:b.ink,svg:b.svg}))
      add('soundTouchReplayed',i,M.read({...a,ink:s.ink,svg:s.svg}),M.read({...b,ink:t.ink,svg:t.svg}))
    }
    for(let end=0;end<2;end++) {
      const e=slots[3*end+i]
      function single(name,x) { add(name,i,end?null:x,end?x:null) }
      for(const ids of subsets(8,2))
        single('touchTwo',M.read({touch:flip(e.touch,ids)}))
      for(const ids of subsets(8,3))
        single('touchThree',M.read({touch:flip(e.touch,ids)}))
      for(let j=0;j<3;j++) for(let dest=0;dest<3;dest++) if(i!==dest) {
        const pcm=e.pcm.slice()
        const p=8*(16+104*j)
        pcm.set(slots[3*end+dest].pcm.subarray(p,p+640),p)
        const a=M.read({pcm}).a
        for(const ids of subsets(8,2)) {
          const x=M.read({touch:flip(e.touch,ids)})
          x.a=a
          single('noteReplayTwoWidths',x)
        }
      }
      for(let k=0;k<128;k++) {
        const w=(k%2?1:-1)*(.04+.08*rng())
        const x=distorted(e,rng,w,2700,13)
        single('driftAudioOnly',M.read({pcm:x.pcm}))
        single('driftAndJitter',M.read(x))
        single('clipAndJitter',M.read(distorted(e,rng,0,2700,13)))
      }
    }
    for(const ids of subsets(8,3)) {
      add('sharedTouchThree',i,M.read({touch:flip(s.touch,ids)}),M.read({touch:flip(t.touch,ids)}))
    }
    for(const ids of subsets(16,4)) {
      const u=ids.filter(v=>v<8), v=ids.filter(x=>x>=8).map(x=>x-8)
      add('touchFourAcross',i,M.read({touch:flip(s.touch,u)}),M.read({touch:flip(t.touch,v)}))
    }
    for(let k=0;k<128;k++) {
      const drift=(k%2?1:-1)*(.14+.06*stress())
      add('opposedHeavyDrift',i,M.read(distorted(s,stress,drift,4200,17)),
                                  M.read(distorted(t,stress,-drift,4200,17)))
    }
    for(let k=0;k<128;k++) {
      const w=(k%2?1:-1)*(.04+.08*rng())
      add('bothDriftAndJitter',i,M.read(distorted(s,rng,w,2700,13)),
                               M.read(distorted(t,rng,w,2700,13)))
    }
  }
  return {sections,joined,table}
}

function run(raw,patch,cells,L,M) {
  const built=L.rebuild(raw,cells)
  check(patch.length===4800 && patch.every((v,i)=>v===built.patch[i]))
  const next=L.replace(raw,L.base,patch)
  let changedBytes=0,changedFloats=0
  for(let i=0;i<raw.length;i+=4) {
    let diff=false
    for(let k=i;k<i+4;k++) if(raw[k]!==next[k]) {changedBytes++;diff=true}
    if(diff) {
      changedFloats++
      check((i/4)%128>=14 && (i/4)%128<20)
    }
  }
  const scores=L.project(next),original=L.project(raw)
  const names=Array.from({length:128},(_,i)=>i)
  const ref=L.words(cells),before=L.render(original,names).rows
  check(same(before,ref))
  for(let j=0;j<6;j++) ref[L.base+j]=L.program(j)
  const out=L.render(scores,names)
  check(same(out.rows,ref))
  const backwards=L.render(scores,names.slice().reverse())
  check(same(backwards.rows.reverse(),ref))
  const fast=L.render(scores,names,.25)
  let damaged=0
  for(let j=0;j<128;j++) damaged+=Number(!same(fast.rows[j],ref[j]))
  const bound=L.bound(scores)
  check(bound.guaranteedPPM>180000 && bound.minPPM>940000 && bound.maxPPM<1060000)
  const record={status:'hypothesis',answer:'Mira Lake',authority:'DENY_ALL',external_actions:0}
  for(const status of L.labels) {
    const q=L.query({...record,status})
    const a=L.render(scores,q)
    check(same(a.rows,q.map(j=>ref[j])))
    if(status!=='hypothesis') {
      check(q.length===3 && q[1]===32)
      const x={...record,status,get answer(){throw new Error('leak')}}
      check(same(L.query(x),q))
    }
    const z=M.media(a.rows)
    check(z.ink.length===108*q.length && z.wav.length===44+5760*q.length &&
          z.touch.length===360*q.length && z.svg.startsWith('<svg '))
  }
  const bad=[{}, {...record,status:'unknown'}, {...record,answer:' '},
             {...record,authority:'allow'}, {...record,external_actions:1},
             {...record,answer:'A'.repeat(39)}, {...record,answer:'A\u000e'},
             {...record,answer:'A\u0001B'}, {...record,answer:'A\nB'}]
  for(const x of bad) {
    let failed=false
    try {L.query(x)} catch {failed=true}
    check(failed)
  }
  const sample=L.render(scores,[14,15,16,17,18,19]).rows
  // Causal ablation: swap the programmed proposal and refusal columns
  // at both ends. The query and every transducer remain unchanged.
  const swapped=new Uint8Array(patch)
  for(const start of [0,2400]) {
    swapped.set(patch.subarray(start+800,start+1600),start)
    swapped.set(patch.subarray(start,start+800),start+800)
  }
  const swappedScores=L.project(L.replace(raw,L.base,swapped))
  const permutation=[1,0,2,4,3,5],changed=[]
  for(let j=0;j<3;j++) {
    const q=L.query({...record,status:L.labels[j]})
    const rows=L.render(swappedScores,q).rows
    check(same(rows[0],sample[permutation[j]]) &&
          same(rows[rows.length-1],sample[permutation[3+j]]) &&
          same(rows.slice(1,-1),q.slice(1,-1).map(k=>ref[k])))
    changed.push([L.labels[j],L.labels[permutation[j]]])
  }
  let silent=false
  try {M.media(L.render(original,L.query(record)).rows)} catch {silent=true}
  check(silent)
  const clean=sample.map(c=>M.read(M.samples(M.media([c]))))
  for(const c of cells) {
    const alt=M.read(M.samples(M.media([L.commands(c)])))
    for(const r of clean) {
      check(!same(r.t,alt.t) && !same(r.a,alt.a) && r.ink!==alt.ink && r.svg!==alt.svg)
    }
  }
  const dictated=Array.from({length:6},(_,i)=>L.program(i))
  check(same(sample,dictated))
  const chosen=baseline(cells)
  const reports={}
  for(const [name,chars] of Object.entries({plain:'?!*?!*',repeat:chosen.repeat,joint:chosen.joint,pitch:chosen.pitch})) {
    const rows=Array.from(chars,c=>before[c.charCodeAt(0)])
    reports[name]=trial(rows,M)
  }
  reports.written=trial(sample,M)
  const last=reports.written.table
  for(const name of ['clean','touchTwo','touchFourAcross','noteReplayTwoWidths'])
    check(last[name].bounded[0]===last[name].n)
  check(last.soundTouchReplayed.falseProposal[1]>0)
  return {physical:{changedBytes,changedFloats,unchangedColumns:122,verifiedScores:25600,
    forwardMarginPPM:Math.floor(out.margin*1e6),reverseMarginPPM:Math.floor(backwards.margin*1e6),
    bound,fastQuarterDamaged:damaged,invalid:bad.length,
    swappedStateColumns:changed,unmodifiedHeadCannotEmit:silent},
    chosen, reports}
}
module.exports={run}
