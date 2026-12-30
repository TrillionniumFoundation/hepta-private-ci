'use strict'
// Domains are subsets of {proposal, rejection, withdrawal}. A lost domain
// retains all three possibilities, a contradiction retains none.
function check(x) { if(!x) throw new Error('invalid marker data') }
const domain=(fn)=>Number(fn(0))+2*Number(fn(1))+4*Number(fn(2))
const singleton=m=>m===1 || m===2 || m===4
const state=m=>m===1 ? 0 : m===2 ? 1 : m===4 ? 2 : 3

function frontend(protocol) {
  const r=protocol.rules,n=r.fft,h=r.window
  check(n===256 && h===160)
  const rev=Uint8Array.from({length:n},(_,j)=>{
    let g=0
    for(let k=0;k<8;k++) g=2*g+((j>>k)&1)
    return g
  })
  const cs=Float64Array.from({length:n},(_,i)=>Math.cos(-2*Math.PI*i/n))
  const sn=Float64Array.from({length:n},(_,i)=>Math.sin(-2*Math.PI*i/n))
  const taper=Float64Array.from({length:h},(_,i)=>.5-.5*Math.cos(2*Math.PI*i/(h-1)))
  const re=new Float64Array(n),im=new Float64Array(n)
  function peak(x,off) {
    re.fill(0);im.fill(0)
    let raw=0,power=0
    for(let i=0;i<h;i++) {
      const y=x[off+i],v=y*taper[i]
      raw+=y*y;power+=v*v;re[rev[i]]=v
    }
    if(raw<h*r.minRMS**2) return 0
    for(let m=1;m<n;m*=2) {
      const gap=n/(2*m)
      for(let a=0;a<n;a+=2*m) for(let k=0;k<m;k++){
        const i=a+k,j=i+m,l=k*gap
        const u=cs[l]*re[j]-sn[l]*im[j],v=sn[l]*re[j]+cs[l]*im[j]
        re[j]=re[i]-u;im[j]=im[i]-v
        re[i]+=u;im[i]+=v
      }
    }
    let s=0,best=0
    for(let k=8;k<=48;k++) {
      const p=re[k]*re[k]+im[k]*im[k]
      if(p>s) {s=p;best=k}
    }
    return 2*s>=r.coherence*h*power ? best*(8000/n) : 0
  }
  // A trial clock determines which windows can be inside each note.
  // No candidate symbol is used in choosing this table of alignments.
  const grid=[]
  for(let a=r.gridPercent[0];a<=r.gridPercent[1];a++) {
    const scale=a/100
    for(let b=r.gridShift[0];b<=r.gridShift[1];b+=r.gridShift[2]) {
      const spans=[[],[],[]]
      for(let k=0;k<2880/h;k++){
        const pos=((k+.5)*h-1440)*scale+1440-b
        for(let j=0;j<3;j++){
          const t=pos-(16+104*j)*8
          if(t>=r.centralSamples[0] && t<=r.centralSamples[1]) spans[j].push(k)
        }
      }
      grid.push({scale,spans})
    }
  }
  function sound(x,refs) {
    if(x==null) return 7
    check(x instanceof Int16Array && x.length===2880)
    const p=new Float64Array(2880/h)
    let count=0
    for(let i=0;i<p.length;i++) { p[i]=peak(x,h*i);count+=Number(p[i]>0) }
    if(count<r.minWindowsPerNote*r.requiredNotes) return 7
    return domain(i=>{
      const v=refs[i].a
      clock: for(let m=0;m<grid.length;m++) {
        const {scale,spans}=grid[m]
        let notes=0
        for(let j=0;j<3;j++) {
          const expected=(400+100*v[j])*scale
          let hits=0
          for(let k=0;k<spans[j].length;k++){
            const f=p[spans[j][k]]
            if(f===0) continue
            if(Math.abs(f-expected)>r.toleranceHz) continue clock
            hits++
          }
          if(hits>=r.minWindowsPerNote) notes++
        }
        if(notes>=r.requiredNotes) return true
      }
      return false
    })
  }
  function touch(x,refs) {
    if(x==null) return 7
    check(x instanceof Uint8Array && x.length===360)
    const w=Array.from({length:8},(_,i)=>{
      const p=16+38*i
      let n=0
      for(let k=0;k<38;k++) n+=Number(x[p+k]>90)
      return n
    })
    const discrete=w.every(t=>t===0 || t===11 || t===27)
    return domain(i=>{
      let changes=0
      for(let k=0;k<8;k++) {
        if(!w[k]) continue
        const goal=11+16*refs[i].t[k]
        if(discrete) changes+=Number(goal!==w[k])
        else if(Math.abs(goal-w[k])>r.softJitterMs) return false
      }
      return changes<=r.hardPulseChanges
    })
  }
  function shape(x,refs) {
    if(x.ink!=null) check(x.ink instanceof Uint8Array && x.ink.length===108)
    if(x.svg!=null) check(typeof x.svg==='string' && x.svg.length<=1024)
    const ink=x.ink==null ? null : x.ink.join(',')
    return domain(i=>(ink==null || refs[i].ink===ink) &&
                     (x.svg==null || refs[i].svg===x.svg))
  }
  function measure(slot,refs) {
    if(slot==null) return [7,7,7]
    check(typeof slot==='object' && !Array.isArray(slot) &&
          Object.keys(slot).every(k=>['pcm','touch','ink','svg'].includes(k)))
    return [sound(slot.pcm,refs),touch(slot.touch,refs),shape(slot,refs)]
  }
  return measure
}

function decide(front,back) {
  const joint=front.map((x,i)=>x&back[i])
  const common=joint[0]&joint[1]&joint[2]
  const votes=joint.filter(singleton).length
  const single=votes>=1 ? state(common) : 3
  const pair=votes>=2 ? state(common) : 3
  return {single,pair,protect:single===0 ? pair : single}
}

function compile(program,protocol,media) {
  const refs=program.map(row=>media.read(media.samples(media.media([row]))))
  check(refs.length===6)
  const scan=frontend(protocol)
  const measure=(x,k)=>scan(x,refs.slice(k*3,k*3+3))
  const classify=(f,b)=>decide(measure(f,0),measure(b,1))
  return {refs,measure,classify}
}
module.exports={compile,decide}
