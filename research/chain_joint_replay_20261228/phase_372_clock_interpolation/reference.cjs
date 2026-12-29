const fs=require('node:fs')
const extract=(s,k)=>Array.from(s.matchAll(/^BATCH_CLOCK (\S+) (.*)$/gm),m=>JSON.parse(m[2].replace(/\d+/g,s=>'"'+s+'"')).map((r,i)=>[k,m[1],i,r])).flat()
const clock=(data,c)=>{
let rows=data.map(([key,t,i,v])=>[BigInt(v[c]),BigInt(v[6-c]),BigInt(v[3]),key+'.'+t+'.'+i])
let best=[0n,1n,null,null,null],upper=0n
for(let j=0;j<rows.length;j++){
 let [a,b,w,l]=rows[j]
 if(b<a||j&&a<=rows[j-1][1])throw Error('ordered')
 for(let i=0;i<j;i++){
  let [u,v,z,m]=rows[i],e=w-z
  if(e<=0)throw Error("wall")
  for(let [n,d,r]of [[e-(b-u),b-u,'upper'],[a-v-e,a-v,'lower']])if(n*best[1]>d*best[0])best=[n,d,m,l,r]
 }
}
let [n,d,m,l,r]=best
if(n>=d)throw Error("out of domain")
let x=0n,y=0n,area=[]
for(let j=0;j<rows.length;j++){
 let [a,b,w]=rows[j],dw=j?w-rows[j-1][2]:0n,lo=a*(d+n),hi=b*(d-n)
 x=j&&x+dw*d>lo?x+dw*d:lo
 y=j&&y+dw*d<hi?y+dw*d:hi
 if(x*(d-n)>y*(d+n))throw Error("infeasible interval")
 area.push([x.toString(),y.toString()])
}
return {clock:['boot','raw','mono'][c],rows:data.length,n:n.toString(),d:d.toString(),ppm:1e6*Number(n)/Number(d),pair:[m,l],side:r,span:(rows.at(-1)[2]-rows[0][2]).toString(),intervals:area}
}
const d=['334','366'].flatMap(n=>extract(JSON.parse(fs.readFileSync(n+'.json','utf8')).output,n))
const q=[d.slice(0,64),d.slice(64),d].map(rows=>[0,1,2].map(c=>clock(rows,c)))
process.stdout.write(JSON.stringify(q))
