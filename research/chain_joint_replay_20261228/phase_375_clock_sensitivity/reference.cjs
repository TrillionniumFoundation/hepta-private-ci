const fs=require('node:fs')
const extract=(s,k)=>Array.from(s.matchAll(/^BATCH_CLOCK (\S+) (.*)$/gm),m=>JSON.parse(m[2].replace(/\d+/g,s=>'"'+s+'"')).map((r,i)=>[k,m[1],i,r])).flat()
const robust=(data,c=1)=>{
const rows=data.map(([g,t,i,v])=>[BigInt(v[c]),BigInt(v[6-c]),BigInt(v[3]),g+'.'+t+'.'+i])
const cross=(x,y)=>x[0]*y[1]-x[1]*y[0]
const str=z=>[z[0].toString(),z[1].toString(),...z.slice(2)]
let min=(n,d)=>{
 let lo=null,hi=null
 for(let j=0;j<rows.length;j++){
  let [a,b,w,l]=rows[j]
  for(let i=0;i<j;i++){
   let [u,v,z,m]=rows[i],e=w-z
   let left=[d*e-n,d*(b-u),m,l,e,b-u],right=[d*e+n,d*(a-v),m,l,e,a-v]
   if(!lo||cross(left,lo)>0n)lo=left
   if(!hi||cross(right,hi)<0n)hi=right
  }
 }
 return [lo,hi]
}
let n=0n,d=1n,steps=0,req=[],slope
for(;steps<100;steps++){
 let [a,b]=min(n,d)
 if(cross(a,b)<=0n){slope=str(a.slice(0,4));break}
 n=a[4]*b[5]-b[4]*a[5];d=a[5]+b[5]
 req=[a.slice(2,4),b.slice(2,4)]
}
if(!slope)throw Error('convergence')
function fixed(n,d){
 let best=[0n,1n]
 for(let j=0;j<rows.length;j++){
 let [a,b,w,l]=rows[j]
 for(let i=0;i<j;i++){
  let [u,v,z,m]=rows[i],e=w-z
  for(let entry of [[e*d-(b-u)*(d+n),2n*d,m,l,'high'],[(a-v)*(d-n)-e*d,2n*d,m,l,'low']])
  if(cross(entry,best)>0n)best=entry
 }}
 return str(best)
}
let train={"n":"18651","d":"1012905216"}
return {steps,names:req,affine:str([n,2n*d]),slope,unit:fixed(0n,1n),earlier:fixed(BigInt(train.n),BigInt(train.d)),train:[train.n,train.d]}
}
const [a,b,c]=['334','366','370'].map(n=>extract(JSON.parse(fs.readFileSync(n+'.json','utf8')).output,n))
process.stdout.write(JSON.stringify([a.concat(b),c,a.concat(b,c)].map(rows=>robust(rows))))