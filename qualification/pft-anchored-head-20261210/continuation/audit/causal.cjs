"use strict";
// Finite, fixed-panel argument for arbitrary permutations. No exchangeability assumption.
const {prepare,distance}=require("./negatives.cjs");
const seq=n=>Array.from({length:n},(_,i)=>i);
const abs=x=>x<0n?-x:x;
const cmp=(a,b)=>a<b?-1:a>b?1:0;
function verify(p,head){
 const {H,indices,pass,shift,radius,R2,truth,tail}=p;
 const ids=indices.filter(i=>i>=16&&pass[i]&&shift[i]<=radius);
 const clusters=[seq(16).map(i=>16+i),seq(16).map(i=>32+i)];
 const rest=ids.filter(i=>i>=48),edges=[];
 if(!clusters.flat().every(i=>ids.includes(i)&&tail[i]))throw Error("targets");
 for(const i of rest)for(const j of rest)if(i<j&&distance(H[i],H[j])<=4*R2)edges.push([i,j]);
 if(edges.length!==1)throw Error("sparse negatives");
 clusters.push(edges[0]);
 const support=clusters.map(g=>{
   const internal=g.flatMap(i=>g.filter(j=>j!==i).map(j=>distance(H[i],H[j])));
   const min=Math.min(...internal),max=Math.max(...internal);
   const across=ids.filter(i=>!g.includes(i)).map(i=>Math.min(...g.map(j=>distance(H[i],H[j]))));
   const lower=Math.min(...across)-max*(1-1/Math.min(3,g.length))/2;
   return {size:g.length,min,max,lower,within:min>R2/25&&max<=4*R2,disjoint:lower>4*R2};
 });
 if(!support.every(r=>r.within&&r.disjoint))throw Error("geometry "+JSON.stringify(support));
 const W=seq(16).map(i=>head.weights.slice(512*i,512*i+512).map(BigInt));
 const L=12288n,Q=1n<<24n;
 function check(block){
    const X=block.map(i=>Array.from(H[i],v=>BigInt(v*2**32)));
    const records=[];
    for(let i=0;i<16;i++){
       const y=head.labels.indexOf(truth[block[i]]);
       if(y<0)throw Error("label");
       for(let j=0;j<16;j++)if(j!==y){
          const d=W[y].map((x,k)=>x-W[j][k]);
          const score=X.map(row=>row.reduce((s,x,k)=>s+(X[i][k]-x)*d[k],0n)).sort(cmp);
          const l1=d.reduce((s,x)=>s+abs(x),0n);
          const bound=(score[0]+score[1]+score[2])/L-l1-1n-2n*Q;
          if(bound<=0n)throw Error("margin");
          records.push({i,j,bound});
       }
    }
    records.sort((a,b)=>cmp(a.bound,b.bound));
    return {comparisons:records.length,membersTimesCenters:16*560,minimum:String(records[0].bound),
            q24Units:Number(records[0].bound)/Number(Q),witness:[records[0].i,records[0].j]};
 }
 const pairs=clusters.map(block=>{
   let taken=0,bad=0,tested=0;
   for(const i of block)for(const j of block)if(i!==j){
      const m=Array.from(H[i],(x,k)=>(x+H[j][k])/2);
      const a=p.start(H[i],m),b=p.alt(H[i],m);tested++;
      if(a.id>=0&&a.id===b.id&&a.majority&&b.majority){taken++;if(i>=48||a.id!==truth[i])bad++;}
   }
   if(bad>0)throw Error("pair");
   return {tested,taken,bad};
 });
 return {threshold2:4*R2,eligible:ids.length,negative:rest.length,edges,support,
    forAnyTriple:clusters.slice(0,2).map(check),pairs,
    completeMin:28+pairs.slice(0,2).filter(z=>z.taken===z.tested).length,
    completeMax:28+pairs.slice(0,2).filter(z=>z.taken>0).length,
    uniformExpected:28+pairs.slice(0,2).reduce((s,t)=>s+t.taken/t.tested,0)};
}
module.exports=verify;
if(require.main===module){
 const data=require("./read.cjs").load(process.argv[2]);
 console.log(JSON.stringify(verify(prepare(data),data.fixtures[1]),null,2));
}
