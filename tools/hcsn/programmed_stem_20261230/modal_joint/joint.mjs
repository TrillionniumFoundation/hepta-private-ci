import {openDigits} from '../modal_digits/digits.mjs'

const stamp={authority:'DENY_ALL',external_actions:0}
const fail=(reason,fields={})=>({...stamp,...fields,status:'unknown',digit:null,reason})
const special=d=>d===6 || d===9
const rotated=s=>s.map(line=>line.map(([x,y])=>[-x,-y]))
const inverse=s=>rotated(s).reverse().map(path=>path.reverse())

function valid(input,n) {
  if(!Array.isArray(input) || input.length===0 || input.length>8*n) return false
  let count=0
  for(const line of input) {
    if(!Array.isArray(line) || !line.length || (count+=line.length)>4096*n) return false
    for(const p of line) {
      if(!Array.isArray(p)||p.length!==2) return false
      for(const x of p) if(!Number.isFinite(x) || Math.abs(x)>1e7) return false
    }
  }
  return true
}
function box(stroke) {
  let l=Infinity,t=Infinity,r=-Infinity,b=-Infinity
  for(const [x,y] of stroke) {
    l=Math.min(l,x);t=Math.min(t,y);r=Math.max(r,x);b=Math.max(b,y)
  }
  return {l,t,r,b,h:b-t}
}

// Locate an enclosed region by flooding the background on a padded grid.
// A 9 has the loop above the midline and a 6 below it. Missing evidence
// alone never picks a digit.
function hole(strokes,radius) {
  const {l,t,h}=box(strokes.flat())
  if(h<=1e-6) return null
  const scale=40/h,w=80,height=54
  const grid=new Uint8Array(w*height)
  const r=radius*40
  for(const s of strokes) {
    let a,b
    for(const [x,y] of s) {
      const px=7+scale*(x-l),py=7+scale*(y-t)
      if(a===undefined) {a=px;b=py}
      const vx=px-a,vy=py-b,n=Math.max(1e-16,vx*vx+vy*vy)
      for(let i=Math.floor(Math.min(b,py)-r);i<=Math.ceil(Math.max(b,py)+r);i++)
        for(let j=Math.floor(Math.min(a,px)-r);j<=Math.ceil(Math.max(a,px)+r);j++) {
          const u=Math.max(0,Math.min(1,((j-a)*vx+(i-b)*vy)/n))
          if((j-a-u*vx)**2+(i-b-u*vy)**2<=r*r) grid[i*w+j]=1
        }
      a=px;b=py
    }
  }
  const stack=new Uint16Array(grid.length)
  let position=null
  for(let k=0;k<grid.length;k++) if(!grid[k]) {
    let seen=0,last=1,total=0
    grid[k]=1;stack[0]=k
    while(seen<last) {
      const j=stack[seen++]
      total+=Math.floor(j/w)
      for(const d of [-w,w,-1,1]) {
        const p=j+d
        if(p<0 || p>=grid.length || grid[p]) continue
        if((d===1 && p%w===0) || (d===-1 && j%w===0)) continue
        stack[last++]=p
        grid[p]=1
      }
    }
    if(k>0 && seen>=8) {
      if(position!==null) return null
      position=(total/seen-7)/40
    }
  }
  if(position===null) return null
  return position<.4 ? 9 : position>.6 ? 6 : null
}

export async function openJoint() {
  const model=await openDigits()
  function read(input,{orientation='upright',image,requireImage=false}={}) {
    if(!valid(input,1) || !['upright','inverted','unknown'].includes(orientation))
      return fail('invalid')
    if(orientation==='unknown') return fail('orientation')
    const strokes=orientation==='inverted'?rotated(input):input
    const p=model.read(strokes)
    if(p.reason==='invalid'||p.reason==='shape') return p
    const involved=special(p.pen)||special(p.optic)
    let q=p,extra={}
    if(involved) {
      const rev=model.read(inverse(strokes))
      const a=hole(strokes,.04),b=hole(strokes,.075)
      const loop=(a!==null && b!==null && a!==b) ? null : (a??b)
      extra={loop,turnedPen:rev.pen,turnedOptic:rev.optic,turnedDigit:rev.digit}
      if(special(p.digit) && loop!==null && loop!==p.digit)
        q=fail('loopConflict',p)
      if(p.digit===null) {
        const options=[]
        for(const d of [6,9]) {
          if(p.pen!==d && p.optic!==d) continue
          const alt=15-d
          // Both turned channels must pass the original thresholds.
          if(loop===d && rev.digit===alt) options.push(d)
        }
        if(options.length===1) q={...p,status:'hypothesis',digit:options[0],reason:'complement'}
      }
    }
    q={...q,...extra}
    if(image==null) return requireImage?fail('missingImage',q):q
    let independent
    try { independent=model.optic8(image) } catch { return fail('invalidImage',q) }
    q.imageDigit=independent.digit
    if(q.digit===null) return q
    if(independent.score<.55 || independent.margin<.002) return fail('weakImage',q)
    if(independent.digit!==q.digit) return fail('imageConflict',q)
    return q
  }
  function line(strokes,{orientation='upright',expectedCount,images,requireImage=false}={}) {
    const stop=(reason,parts=[])=>({...stamp,status:'unknown',text:null,reason,parts})
    if(!valid(strokes,8) || !['upright','inverted','unknown'].includes(orientation))
      return stop('invalid')
    if(orientation==='unknown') return stop('orientation')
    if(orientation==='inverted') strokes=rotated(strokes)
    const boxes=strokes.map((path,i)=>({...box(path),path,i})).sort((a,b)=>a.l-b.l)
    const h=box(strokes.flat()).h
    const groups=[]
    for(const s of boxes) {
      const previous=groups[groups.length-1]
      if(!previous || s.l>previous.right+.03*h) groups.push({right:s.r,strokes:[s]})
      else {previous.right=Math.max(previous.right,s.r);previous.strokes.push(s)}
    }
    if(groups.length>8 || (expectedCount!==undefined && expectedCount!==groups.length))
      return stop('count')
    if(images!==undefined && (!Array.isArray(images)||images.length!==groups.length))
      return stop('imageCount')
    const parts=groups.map((g,i)=>{
      const drawing=g.strokes.sort((a,b)=>a.i-b.i).map(x=>x.path)
      if(box(drawing.flat()).h<h*.55) return fail('misaligned')
      return read(drawing,{image:images?.[i],requireImage:requireImage||images!==undefined})
    })
    if(parts.some(p=>p.digit===null)) return stop('part',parts)
    return {...stamp,status:'hypothesis',text:parts.map(p=>p.digit).join(''),reason:'match',parts}
  }
  return Object.freeze({read,line})
}
