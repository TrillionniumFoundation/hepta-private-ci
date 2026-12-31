'use strict';
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const fields=['full','unique'];
function sparse(t){return t.flatMap((row,i)=>row[0]?[[i,...row]]:[])}
function dense(z){
    const t=Array.from({length:64},()=>[0,0,0]);
    let last=-1;
    for(const [i,n,x,y] of z){
        a([i,n,x,y].every(Number.isSafeInteger)&&i>last&&i<64&&n&&n>=x&&x>=y&&y>=0);
        last=i;t[i]=[n,x,y];
    }
    return t;
}
function map(d,method){
    return {...d,documents:d.documents.map(v=>({...v,full:method(v.full),unique:method(v.unique)})),
        train:d.train.map(w=>({...w,full:method(w.full)}))};
}
function read(){
    const b=require('./doc2_sparse.json'),d=map(b,dense),receipt=require('./doc2_receipt.json');
    a.deepEqual(map(d,sparse),b);
    const body=JSON.stringify(d)+'\n';
    a.equal(crypto.createHash('sha256').update(body).digest('hex'),receipt.digest);
    a.equal(Buffer.byteLength(body),receipt.length);
    a.equal(d.documents.length,273);a.equal(d.documents.filter(x=>x.seen).length,237);
    return d;
}
module.exports=read;
if(require.main===module){
   const mode=process.argv[2];
   if(mode==='encode')console.log(JSON.stringify(map(JSON.parse(fs.readFileSync(0)),sparse)));
   else if(mode==='check'){
      const {run}=require('./doc2_score.cjs'),d=read();
      const r=run(d,true);
      const baseline=structuredClone(d);
      for(const v of baseline.documents)for(const f of fields)for(const row of v[f])row[1]=row[2]=0;
      const y=run(baseline,true);
      a.deepEqual(r.predictions,y.predictions);a.deepEqual(r.trace,y.trace);
      delete r.predictions;
      a.deepEqual(r,require('./doc2_scores.json'));
      console.log(JSON.stringify({primary:r.partitions.primary.full,unseen:r.partitions.unseen.full,passes:r.joint}));
   }else console.log(JSON.stringify(read()));
}
