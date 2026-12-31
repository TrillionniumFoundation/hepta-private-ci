// A release before the last third of ink. This is not a device pointercancel.
import {traces,expect,open,peek,ready,tap,write} from './touch.mjs'
import {fresh} from './controls.mjs'

function prefix(paths){
  const length=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1])
  let left=paths.flatMap(g=>g.slice(1).map((p,i)=>length(p,g[i]))).reduce((s,v)=>s+v,0)*2/3
  const out=[]
  for(const g of paths){
    const h=[g[0]]
    out.push(h)
    for(let i=1;i<g.length;i++){
      const p=g[i-1],q=g[i],d=length(p,q)
      if(d>=left){
        if(d)h.push(p.map((v,j)=>v+(q[j]-v)*left/d))
        return out
      }
      left-=d
      h.push(q)
    }
  }
  return out
}
const c=await open()
try{
  await ready(c,320,568)
  const rows=[]
  for(const [set,group] of [...traces,fresh].entries()){
    for(const [i,paths] of group.entries()){
      await write(c,prefix(paths))
      await tap(c,'action')
      const s=await peek(c)
      expect(s.mode==='review'||s.mode==='retry','decision')
      const digit=s.mode==='review'?Number(s.days[0]):-1
      if(digit>=0)expect(Number(s.sum)===5*digit+20,'sum')
      await tap(c,'clear')
      const after=await peek(c)
      expect(!after.ink&&after.mode==='empty'&&!after.enabled&&after.sum==='—','not cleared')
      rows.push([set,i,digit])
    }
  }
  console.log(JSON.stringify({rows,
    right:rows.filter(([s,x,d])=>x===d).length,
    rejected:rows.filter(([s,x,d])=>d<0).length,
    wrong:rows.filter(([s,x,d])=>d>=0&&x!==d).length,
    cleared:rows.length,events:await c.evaluate('checkEvents')},null,1))
}finally{await c.close()}
