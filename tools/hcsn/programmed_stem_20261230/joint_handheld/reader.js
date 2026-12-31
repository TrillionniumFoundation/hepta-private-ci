// Compact signed optical field, interpreted directly in the browser.
const Q=2**24, clip=x=>Math.max(0,Math.min(1,x))
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const round=x=>Math.abs(x%1)===.5 ? 2*Math.round(x/2):Math.round(x)
function need(v){if(!v)throw new Error('invalid field')}
function shape(u){
  need(u.length===745&&String.fromCharCode(...u.slice(0,4))==='JC01')
  const [h,w,scale,rows,cols,n,hi,lo,steps,pixels,minH,minW]=u.slice(4,16)
  const view=new DataView(u.buffer,u.byteOffset,u.byteLength)
  const t=seq(37,i=>view.getInt16(16+2*i,true)/1000)
  const [half,pad,edge,cut,gap]=t
  const lines=[]
  let cursor=90
  for(let digit=0;digit<10;digit++){
    const count=u[cursor++]
    for(let k=0;k<count;k++){
      const groups=[[]],m=u[cursor++]
      for(let i=0;i<m;i++){
        const v=u[cursor++]
        if(v===100)groups.push([])
        else groups.at(-1).push([Math.floor(v/10),v%10])
      }
      lines.push({digit,groups})
    }
  }
  need(cursor===475&&lines.length===33)
  const bias=seq(90,i=>{
    const j=cursor+i*3
    return (u[j]|u[j+1]<<8|u[j+2]<<16)<<8>>8
  })
  return {h,w,scale,rows,cols,n,hi,lo,steps,pixels,minH,minW,half,pad,edge,cut,gap,
    spread:t.slice(5,7),slant:t.slice(7,10),aspect:t.slice(10,20),tests:t.slice(20),lines,bias}
}
function crop(a,c){
  let y0=a.length,x0=a[0].length,y1=-1,x1=-1,count=0
  for(let y=0;y<a.length;y++)for(let x=0;x<a[0].length;x++)if(a[y][x]>c.edge){
    count++;y0=Math.min(y0,y);y1=Math.max(y1,y);x0=Math.min(x0,x);x1=Math.max(x1,x)
  }
  return count<4?null:a.slice(y0,y1+1).map(r=>r.slice(x0,x1+1))
}
function plane(image,c){
  need(image.length===c.rows*c.cols&&image.every(k=>Number.isInteger(k)&&k>=0&&k<=6))
  const low=Math.min(...image),span=Math.max(...image)-low
  if(span<2)return null
  const rim=[]
  let a=seq(c.rows,y=>seq(c.cols,x=>{
    const v=(image[y*c.cols+x]-low)/span
    if(!x||!y||x===c.cols-1||y===c.rows-1)rim.push(v)
    return v
  }))
  rim.sort((u,v)=>u-v)
  if((rim[rim.length/2-1]+rim[rim.length/2])/2>c.half)a=a.map(r=>r.map(v=>1-v))
  return crop(a,c)
}
function resize(a,h,w){
  function resample(r,m){
    const step=r.length/m,s=Math.max(1,step)
    return seq(m,i=>{
      const p=(i+.5)*step
      let sum=0,total=0
      for(let j=Math.max(0,Math.floor(p-s));j<Math.min(r.length,Math.ceil(p+s));j++){
        const k=Math.max(0,1-Math.abs((j+.5-p)/s))
        sum+=k*Math.fround(r[j]);total+=k
      }
      return Math.fround(sum/total)
    })
  }
  const b=a.map(r=>resample(r,w))
  const cols=seq(w,j=>resample(b.map(r=>r[j]),h))
  return seq(h,i=>cols.map(col=>col[i]))
}
function raster(c,line,width,tilt){
  const {digit,groups}=line
  const segments=[]
  for(const g of groups){
    const v=g.map(([x,y])=>[x*c.aspect[digit]/9+tilt*(y/9-c.half),y/9])
    for(let i=1;i<v.length;i++){
      const [x,y]=v[i-1],dx=v[i][0]-x,dy=v[i][1]-y
      segments.push([x,y,dx,dy,dx*dx+dy*dy])
    }
  }
  const a=seq(c.h,i=>seq(c.w,j=>{
    const x=(j+c.half)/c.scale-c.pad,y=(i+c.half)/c.scale-c.pad
    let d=Infinity
    for(let k=0;k<segments.length;k++){
      const q=segments[k],u=x-q[0],v=y-q[1]
      const t=clip((u*q[2]+v*q[3])/q[4])
      d=Math.min(d,(u-t*q[2])**2+(v-t*q[3])**2)
    }
    return clip(c.half+(width-Math.sqrt(d))*c.scale)
  }))
  return resize(crop(a,c),c.rows,c.cols)
}
function paired(m,c){
  const w=Math.max(c.lo,Math.min(c.hi,round(c.hi*m[0].length/m.length)))
  const z=resize(m,c.n,w),off=(c.n-w)>>1
  const a=seq(8,i=>seq(8,j=>round((z[i][j-off]||0)*c.steps)/c.steps))
  return a.map((r,i)=>r.concat(a.map(t=>t[i]))).flat()
}
function unit(x){
  let norm=0
  for(const t of x)norm+=t*t
  norm=Math.max(Math.sqrt(norm),1e-9)
  return Int32Array.from(x,t=>round(Math.fround(t/norm)*Q))
}
function modes(){
  const a=Math.PI/6,h=2*Math.PI*a/Math.log1p(8/(Math.cos(a)*.01))
  const n=Math.ceil(Math.log(16*h/(.01*Math.PI*-Math.expm1(-h)))/h)-1
  const k=new Float64Array(8)
  let total=0
  for(let i=-n;i<=n;i++){
    const e=Math.exp(-Math.abs(i*h)),w=2*h/Math.PI*e/(1+e*e)
    const gain=-Math.expm1(-2*Math.exp(2*i*h))
    total+=w
    for(let j=0,v=w*gain;j<8;j++,v*=1-gain)k[j]+=v
  }
  return k.map(v=>v/total)
}
const lag=modes(),decay=Math.exp(-1.5)
function recurrent(x){
  const a=new Float64Array(384)
  for(let j=0;j<16;j++){
    for(const sign of [1,-1]){
      let b=.375,ready=1
      for(let i=0;i<8;i++){
        const y=.825-.6*sign*x[16*i+j],r=Math.exp(-y),d=-Math.expm1(-y)
        const call=d*d*(469/2474*(2+r)+2944/11133*(3+2*r+r*r))+640/3711*(y*r**4-d)
        const put=(1+3*y)*Math.exp(-3*y),hit=(.625+.5*y)*r*r,rate=.5+hit,eq=.5/rate
        const steady=(3*clip(call)+9*put+4*eq*hit)/16,z=2*Math.abs(rate-.75)
        const g=.375*hit*Math.exp(-2*Math.min(.75,rate))*(z?-Math.expm1(-z)/z:1)
        b+=(1-decay)*(steady-b)+g*(ready-eq)
        ready+=-Math.expm1(-2*rate)*(eq-ready)
        const p=48*i+j
        a[p]+=4*sign*(b-.375);a[p+16]+=2*sign*(.75-ready)
      }
    }
    for(let i=7;i>=0;i--){
      const p=48*i+j
      for(let t=0;t<=i;t++)a[p+32]+=.75*lag[t]*a[p-48*t]
      if(i)a[p]-=decay*a[p-48]
    }
  }
  return unit(a)
}
function holes(m,limit,c){
  const h=m.length,w=m[0].length,v=m.flat().map(x=>x>limit)
  const out=[]
  for(let k=0;k<v.length;k++)if(!v[k]){
    const todo=[k]
    v[k]=true
    let sum=0,n=0,interior=true
    while(todo.length){
      const t=todo.pop(),x=t%w,y=Math.floor(t/w)
      if(!x||!y||x===w-1||y===h-1)interior=false
      sum+=y+.5;n++
      for(const j of [x?t-1:-1,x<w-1?t+1:-1,t-w,t+w]){
        if(j>=0&&j<v.length&&!v[j]){v[j]=true;todo.push(j)}
      }
    }
    if(interior&&n>=c.pixels)out.push([n/(h*w),sum/n/h])
  }
  return out
}
function attributes(m,c){
  const h=m.length,w=m[0].length
  const [lo,mid,hi,large,top,base,up,down,start,end,asym,lower,edge,side,stop,bar,tail]=c.tests
  const a=Array(9).fill(0)
  for(const cut of [lo,mid,hi]){
    const g=holes(m,cut,c)
    if(g.length>1)a[0]++
    else if(!g.length)a[4]++
    else{
      const [[area,loc]]=g
      if(area>=large&&top<loc&&loc<base)a[1]++
      else if(loc<up)a[2]++
      else if(loc>down)a[3]++
    }
  }
  if(h>=c.minH&&w>=c.minW){
    const avg=r=>r.reduce((s,t)=>s+t,0)/r.length
    const delta=b=>avg(b.map(r=>avg(r.slice(0,w>>1))-avg(r.slice((w+1)>>1))))
    const tilt=delta(m.slice(round(h*start),round(h*end))),low=m.slice(round(h*lower))
    a[5]=3*(tilt>asym);a[6]=3*(tilt<-asym);a[7]=3*(-delta(low)>edge)
    a[8]=3*(Math.max(...m.slice(round(h*side),round(h*stop)).map(avg))>bar&&avg(low.map(avg))<tail)
  }
  return a
}
function openReader(bytes){
  const c=shape(bytes),bank=[]
  for(const line of c.lines)for(const width of c.spread)for(const tilt of c.slant){
    const x=paired(raster(c,line,width,tilt),c)
    bank.push({id:line.digit,full:recurrent(x),raw:unit(x)})
  }
  function read(input,arm='full'){
    const m=plane(input,c)
    if(!m)return {digit:-1,score:0,margin:0}
    const x=paired(m,c),v=arm==='plain'?unit(x):recurrent(x)
    const attr=attributes(m,c),scores=Array(10).fill(-Infinity)
    for(const item of bank){
      const w=arm==='plain'?item.raw:item.full
      let sum=0
      for(let i=0;i<v.length;i++)sum+=v[i]*w[i]
      const k=arm==='rotate'?(item.id+1)%10:item.id
      scores[k]=Math.max(scores[k],sum/(Q*Q))
    }
    for(let j=0;j<10;j++)if(arm!=='alone'){
      for(let i=0;i<9;i++)scores[j]+=attr[i]*c.bias[i*10+j]/(3*Q)
    }
    const rank=seq(10,i=>i).sort((i,j)=>scores[j]-scores[i])
    const score=scores[rank[0]],margin=score-scores[rank[1]]
    return {digit:score>=c.cut&&margin>=c.gap?rank[0]:-1,score,margin}
  }
  return {read,bank,c}
}
function forecast(bytes,x,gp){
  need(Number.isInteger(x)&&x>=0&&x<10&&bytes.length===1062)
  function get(pos,width){
    let value=0
    for(let j=0;j<width;j++)value+=((bytes[(pos+j)>>3]>>((pos+j)%8))&1)<<j
    return value
  }
  const days=seq(5,i=>gp?x*2**get(37*i+25,6):x*get(37*i,1)+2*get(37*i+1,6))
  const base=37*4
  const total=gp?x*(2**(get(base+31,6)+1)-1):x*get(base+7,7)+2*get(base+14,11)
  need(days.reduce((s,k)=>s+k,0)===total)
  return {days,total}
}
