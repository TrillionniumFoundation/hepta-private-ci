"use strict";
const {seq}=require("./geometry.cjs");
const absolute=x=>x<0n?-x:x;
const cmp=(a,b)=>a<b?-1:a>b?1:0;
function run(head,g,meta){
  const W=seq(16).map(i=>head.weights.slice(512*i,512*i+512).map(BigInt));
  const Q=1n<<24n;
  const cells=seq(4).map(k=>({bits:36+k,n:0,min:null}));
  let at=0;
  for(let t=0;t<3;t++){
    const X=meta.targets.map(r=>{
      const x=g.h[at];at+=r.length;
      return x.map(v=>BigInt(v*2**32));
    });
    function scoreRange(d,i,cols){
      const l1=d.slice(0,cols).reduce((s,v)=>s+absolute(v),0n);
      const values=X.map((x,j)=>j===i?null:x.slice(0,cols).reduce((s,v,k)=>s+(X[i][k]-v)*d[k],0n)).filter(v=>v!==null).sort(cmp);
      return seq(14).map(k=>{
        const m=k+3,den=4096n*BigInt(m);
        const lo=values.slice(0,m-1).reduce((s,x)=>s+x,0n),hi=values.slice(16-m).reduce((s,x)=>s+x,0n);
        return {lo:lo/den-l1-1n,abs:(absolute(lo)>absolute(hi)?absolute(lo):absolute(hi))/den+l1+1n};
      });
    }
    for(let i=0;i<16;i++){
      const y=head.labels.indexOf(meta.targets[i][0]);
      const lower=seq(16).filter(j=>j!==y).map(j=>scoreRange(W[y].map((v,k)=>v-W[j][k]),i,512));
      const upper=seq(15).map(j=>scoreRange(W[j+1].map((v,k)=>v-W[0][k]),i,256));
      for(let k=0;k<14;k++){
        const gap=lower.map(x=>x[k].lo).sort(cmp)[0],bound=upper.map(x=>x[k].abs).sort(cmp).at(-1);
        const bin=cells.find(x=>(bound+(1n<<BigInt(x.bits-1)))/(1n<<BigInt(x.bits))<=127n);
        if(!bin)throw Error("range");
        bin.n++;
        const slack=gap-2n*(1n<<BigInt(bin.bits))-2n*Q;
        if(slack<=0n)throw Error("margin");
        if(bin.min===null||slack<bin.min)bin.min=slack;
      }
    }
  }
  return cells.map(x=>({...x,min:String(x.min)}));
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 console.log(JSON.stringify(run(require("./hepta-parity/start.json"),g,f),null,2));
}
