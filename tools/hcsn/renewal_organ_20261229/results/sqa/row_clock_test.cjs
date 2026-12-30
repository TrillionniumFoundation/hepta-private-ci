'use strict'
const {pick,bounds,decoder,write,collide}=require('./row_clock.cjs')
const {createHash}=require('node:crypto')
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
const check=(x,m)=>{if(!x)throw Error(m)}
function replay(p,{d,x,v}){
 let out=[]
 for(const [low,high,word]of v){
  const noise=Array(2*d).fill(-1)
  function run(){
   let pair=[p.Q>>1,p.cold]
   for(let i=0;i<d;i++)pair=write(p,pair,(word>>i)&1,noise[2*i],noise[2*i+1])
   return pair[1]
  }
  check(run()===low&&low<=x&&high>=x,'low witness')
  let seen=null
  for(let j=0;j<=4*d;j++){
   if(j)noise[(j-1)>>1]++
   let a=run()
   if(a===x&&seen===null)seen=noise.slice()
  }
  check(run()===high&&seen!==null,'high witness')
  out.push({word,noise:seen})
 }
 check((v[0][2]>>(d-p.depth))!==(v[1][2]>>(d-p.depth)),'different memory')
 return {d,x,out}
}
function test(){
 let summary=[],collisions=[],bands=[]
 for(let i=1;i<18;i++){
  let lengths={},list=[]
  for(let z=-64;z<=64;z++){
   let p=bounds((1<<i)-1,z,8,1),c=collide(p,11)
   check(c,'missing collision '+[i,z]);let w=replay(p,c);list.push(w)
   lengths[c.d]=(lengths[c.d]||0)+1
   if(z===-18&&i===17)collisions.push(w)
  }
  summary.push({bits:i,lengths,digest:digest(list)})
 }
 for(let z=-64;z<=64;z++)bands.push(bounds(262143,z,8,1).margin)
 const p=pick(262143,8,1)
 check(p.margin===Math.max(...bands)&&p.margin>0,'choice')
 let h=decoder(p),addresses=0,tests=0,changes=0
 for(let [i,[a,b]]of p.rows.entries()){
  check(a<=b&&a>=p.L&&b<=p.H,'bounds')
  for(let x=a;x<=b;x++){
   check(h.decode(x)===i,'decode')
   addresses++
   for(let bit of [0,1])for(let e=-1;e<=1;e++)for(let f=-1;f<=1;f++){
    let y=write(p,[p.Q>>1,x],bit,e,f)[1],k=i>>1|bit<<7
    check(p.rows[k][0]<=y&&y<=p.rows[k][1]&&h.decode(y)===k,'closure')
    tests++;changes+=+(i!==k)
   }
  }
 }
 check(h.decode(p.cold)===0,'initial')
 const start=[p.Q>>1,p.cold]
 // Check exact reachability from a zero-history reset, without using the bounding intervals.
 let seen=new Set([p.cold]),queue=[p.cold],widths=[1],pos=0
 while(pos<queue.length){
  const end=queue.length
  for(;pos<end;pos++)for(let bit of [0,1])for(let e=-1;e<=1;e++)for(let f=-1;f<=1;f++){
   const x=write(p,[0,queue[pos]],bit,e,f)[1]
   if(!seen.has(x)){seen.add(x);queue.push(x)}
  }
  widths.push(queue.length-end)
 }
 check(queue.length===addresses&&p.rows.every(([a,b])=>{for(let x=a;x<=b;x++)if(!seen.has(x))return false;return true}),'reachable')
 const cases={start,summary,collisions,bands,widths,threshold:h.ceiling,addresses,tests,changes,
  selected:{Q:p.Q,z:p.z,depth:p.depth,r:p.r,mat:p.mat,cold:p.cold,L:p.L,H:p.H,gaps:p.gaps,rows:p.rows}}
 return cases
}
module.exports={test}
if(require.main===module)console.log(JSON.stringify(test(),null,1))
