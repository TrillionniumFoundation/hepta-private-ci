// All coordinates here are x right, y down. Nothing crosses a pen-up.
function shorten(strokes,ratio) {
  if(ratio===1)return strokes
  function len(p,q){return Math.hypot(...p.map((v,j)=>v-q[j]))}
  const out=[]
  let left=ratio*strokes.reduce((s,g)=>s+g.slice(1).reduce((t,p,j)=>t+len(p,g[j]),0),0)
  for(const g of strokes){
    const h=[g[0]]
    out.push(h)
    for(let j=1;j<g.length;j++){
      const p=g[j-1],q=g[j],d=len(p,q)
      if(d>=left){
        if(d>0)h.push(p.map((v,k)=>v+(q[k]-v)*left/d))
        return out
      }
      left-=d
      h.push(q)
    }
  }
  return out
}
function segments(strokes) {
  const points=strokes.flat(),xx=points.map(p=>p[0]),yy=points.map(p=>p[1])
  const x0=Math.min(...xx),y0=Math.min(...yy),w=Math.max(...xx)-x0,h=Math.max(...yy)-y0
  const z=Math.max(w,h,1e-6)
  const edges=[]
  for(const g of strokes){
    for(let i=1;i<g.length;i++){
      const [a,b]=g[i-1],dx=(g[i][0]-a)/z,dy=(g[i][1]-b)/z
      const dd=dx*dx+dy*dy
      if(dd>0)edges.push([(a-x0-w/2)/z+.5,(b-y0-h/2)/z+.5,dx,dy,dd])
    }
  }
  return edges
}
function imprint(edges){
  // Pixel uncertainty equals the width of one antialiasing ramp.
  const out=new Uint8Array(240)
  for(let y=0;y<16;y++)for(let x=0;x<15;x++){
    let dd=Infinity
    for(let j=0;j<edges.length;j++){
      const e=edges[j],dx=x-7+12*(.5-e[0]),dy=y-7.5+12*(.5-e[1])
      const t=clip((dx*e[2]+dy*e[3])/(12*e[4]))*12
      dd=Math.min(dd,(dx-t*e[2])**2+(dy-t*e[3])**2)
    }
    out[15*y+x]=Math.round(6*clip(1.32-Math.sqrt(dd)))
  }
  return out
}
function direction(edges) {
  // Length-weighted tangent histogram on a 5 x 5 lattice with 8 circular bins.
  const a=new Float64Array(200)
  for(const [x,y,u,v,dd] of edges){
    const len=Math.sqrt(dd),steps=Math.ceil(40*len)
    const angle=(Math.atan2(v,u)*4/Math.PI+8)%8
    for(let j=0;j<steps;j++){
      const t=(j+.5)/steps,b=4*clip(x+t*u),c=4*clip(y+t*v)
      for(let ix=Math.floor(b);ix<=Math.min(4,Math.floor(b)+1);ix++)
        for(let iy=Math.floor(c);iy<=Math.min(4,Math.floor(c)+1);iy++)
          for(let k=Math.floor(angle);k<=Math.floor(angle)+1;k++)
            a[(5*iy+ix)*8+(k%8)]+=len/steps*(1-Math.abs(ix-b))*(1-Math.abs(iy-c))*(1-Math.abs(k-angle))
    }
  }
  const norm=Math.max(1e-9,Math.hypot(...a))
  return Array.from(a,v=>v/norm)
}
function scoreMap(reader,image,plain=false){
  const m=plane(image,reader.c)
  if(!m)return {kernels:Array(198).fill(0),scores:Array(10).fill(0),attr:Array(9).fill(0)}
  const x=paired(m,reader.c),v=plain?unit(x):recurrent(x)
  const attr=attributes(m,reader.c).map(v=>v/3),scores=Array(10).fill(-Infinity)
  const kernels=reader.bank.map(item=>{
    const w=plain?item.raw:item.full
    let dot=0
    for(let j=0;j<w.length;j++)dot+=w[j]*v[j]
    const d=dot/(Q*Q)
    scores[item.id]=Math.max(scores[item.id],d)
    return Math.exp(8*(d-1))
  })
  for(let k=0;k<10;k++)for(let i=0;i<9;i++)scores[k]+=attr[i]*reader.c.bias[i*10+k]/Q
  return {kernels,scores,attr}
}
function feature(reader,strokes,both=false){
  const edges=segments(strokes),image=imprint(edges)
  const f=scoreMap(reader,image)
  const traits=[1,...f.attr],flow=direction(edges)
  if(!both)return [1,...f.attr,...f.kernels,...flow]
  const p=scoreMap(reader,image,true)
  return [...f.scores,...p.scores,...traits,...f.kernels,...p.kernels,...flow,...image]
}
function order(scores,low,gap){
  const indices=seq(10,i=>i).sort((i,j)=>scores[j]-scores[i])
  const digit=indices[0],value=scores[digit],margin=value-scores[indices[1]]
  return {digit:digit<10&&value>=low&&margin>=gap?digit:-1,value,margin}
}
function edited(reader,weights,strokes){
  const f=Float32Array.from(feature(reader,strokes))
  need(f.length*11===weights.length)
  const scores=Array(11).fill(0)
  for(let i=0;i<f.length;i++)for(let k=0;k<11;k++)scores[k]+=f[i]*weights[11*i+k]/4096
  return {scores,...order(scores,.45,.25)}
}
