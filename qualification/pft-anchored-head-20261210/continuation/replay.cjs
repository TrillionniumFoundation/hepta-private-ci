"use strict";
const {V,orders,phases,need,mean,sum,unique,by,samples,key,add,counts,summarize,prob,score,grid,fit}=require("./token_fit.cjs");
const {sha256,parseTokens,utf8}=require("./arrays.cjs");
const hashes={"cal":{"xsum":"f27cc3a3b79886004f03ec8ae3ea62f092b171ab8d80e9a9f52ccd6c9172eef7","rsum":"32fb8802815d080d2bc9e5089c872da878f41b28f329bbf3ce15dfaecfbea8c2","ok":true},"easyB":{"xsum":"c6308cf5dde39e771c73d53935c8a4411dcad9df47863e1f0a1af32bd3aa6db9","rsum":"a1f1ca899c88d9304a0c58e306cfe3874635a3669a4b9b72a19fc666eb7db29c","ok":true},"easyC":{"xsum":"bd59b69630b1233c8d3fc611ab2deaf914fc0ed552a30bf9fc521e6c93145ee8","rsum":"306034310596d5e3e69c427c9e75deb8bb5108dfa030b502a49f596c38718e61","ok":true},"hardB":{"xsum":"8290b583bcbc5d2603a2cdeada39b59df8a5b42bad2d5a91116f80e4da791275","rsum":"9972ecebf1731ac7cb61171b6d1e870af8b98dcb10e873bddcfafba632047874","ok":true},"hardC":{"xsum":"b2b3343d2b8c5cf35c61fc94958d456bea45aabab26907283d4e89661feb0957","rsum":"65289c9204e48b2897bf89a650d54c139d91bfe79641bcc5d59dfd99ebf35dd9","ok":true}};
function evaluate(data,meta,fitResult) {
 const dataset=Object.fromEntries(phases.map(k=>[k,samples(data[k],meta[k])]));
 const all=Object.values(dataset).flat();
 need(all.length===6672&&unique(all.map(r=>r.x.join(","))).length===6672,"contexts");
 need(unique(all.map(r=>r.source)).length===278,"files");
 const {cal,easyB,easyC,hardB,hardC}=dataset;
 const hard=hardB.concat(hardC),easy=easyB.concat(easyC);
 const trainP=unique(cal.map(r=>r.project));
 need(hard.every(r=>!trainP.includes(r.project))&&unique(hard.map(r=>r.project)).length===6,"held project");
 const m=counts(cal);
 const models=Object.fromEntries(Object.entries(fitResult.winners).map(([k,v])=>[k,v.cfg]));
 function point(r,model=m) {
   const z=summarize(model,r.x,r.y);
   const scores=Object.fromEntries(Object.entries(models).map(([name,c])=>[name,score(z,c)]));
   need(z.stats.at(-1)[0]===0,"exact match unexpected");
   return {...r,...scores,full16:scores.unigram,seen:z.stats[0][2]>0,copy:z.copy>0,hasPair:z.stats[1][2]>0};
 }
 const names=Object.keys(models).concat("full16");
 function stats(rows) {
    const nll=Object.fromEntries(names.map(k=>[k,mean(rows.map(r=>r[k]))]));
    return {tokens:rows.length,nll,dUni:nll.primary-nll.unigram,dBi:nll.primary-nll.bigram,
        seen:rows.filter(r=>r.seen).length,copied:rows.filter(r=>r.copy).length,seenPair:rows.filter(r=>r.hasPair).length};
 }
 function report(rows) {
    const out=rows.map(r=>point(r)),per=by(out,r=>r.project);
    const project=Object.fromEntries([...per.entries()].map(([k,v])=>[k,stats(v)]));
    const proj=Object.values(project);
    const projectMean=Object.fromEntries(names.map(k=>[k,mean(proj.map(r=>r.nll[k]))]));
    const code=stats(out.filter(r=>r.domain==="code")),doc=stats(out.filter(r=>r.domain==="doc"));
    const fileDoc=Array.from(by(out.filter(r=>r.domain==="doc"),r=>r.source).values()).map(stats);
    return {all:stats(out),projectMean,project,code,doc,
        docsWorseThanUni:fileDoc.filter(x=>x.dUni>0).length,docsWorseThanBi:fileDoc.filter(x=>x.dBi>0).length,
        worstDocDUni:Math.max(...fileDoc.map(r=>r.dUni)),worstDocDBi:Math.max(...fileDoc.map(r=>r.dBi)),
        projectBetterUni:proj.filter(x=>x.dUni<0).length,projectBetterBi:proj.filter(x=>x.dBi<0).length};
 }
 const panels={easyB:report(easyB),easyC:report(easyC),hardB:report(hardB),hardC:report(hardC),easy:report(easy),hard:report(hard)};
 const h=panels.hard;
 const pass=h.projectMean.primary<h.projectMean.bigram&&h.projectMean.primary<h.projectMean.unigram&&h.projectBetterUni===6;
 const validation=easy.concat(hard);
 const exercise=require("./peers.cjs").exercise;
 const deployment=exercise(cal,validation,m,models.primary,[0,1]);
 const allOrders=exercise(cal,validation,m,models.primary,orders);
 const lost=trainP.map(project=>{
   const g=counts(cal.filter(r=>r.project!==project));
   const per=Array.from(by(hard,r=>r.project).values()).map(block=>stats(block.map(r=>point(r,g))).nll);
   const nll=Object.fromEntries(names.map(k=>[k,mean(per.map(x=>x[k]))]));
   return {project,nll,relativeToFull:nll.primary-h.projectMean.primary};
 });
 function protectedScore(input,tau){
    const cfg={...models.primary,rho:-Math.expm1(-tau)};
    let max=0;
    const x=input.map(row=>{
      const b=summarize(m,row.x,row.y),nll=score(b,cfg),base=score(b,models.bigram);
      max=Math.max(max,nll-base);
      return {...row,nll,delta:nll-base};
    });
    const per=Array.from(by(x,t=>t.project).values()).map(g=>mean(g.map(t=>t.nll)));
    const docs=Array.from(by(x.filter(r=>r.domain==="doc"),r=>r.source).values()).map(g=>mean(g.map(z=>z.delta)));
    need(max<=tau+1e-12,"budget");
    return {tau,rho:cfg.rho,projectMean:mean(per),projectMeanDelta:mean(per)-h.projectMean.bigram,
       worstTokenDelta:max,docsWorse:docs.filter(d=>d>0).length,worstDocumentDelta:Math.max(...docs)};
 }
 const posthoc=[.001,.005,.01,.025,.05,.1].map(t=>protectedScore(hard,t));
 const comparison=require("./ce.cjs")(m,models.bigram);
 return {panels,pass,deployment,allOrders,lost,comparison,posthoc};
}

function run(metaJson,read,lock){
  need(sha256(utf8(metaJson))==="bf647260cf0501624fa0e14b57ecf59f791f1d8b2d1fb3dd2b3ed1ea0942e13a","metadata");
  const meta=JSON.parse(metaJson),data={};
  let model=null;
  for(const k of phases){
    const bytes=read(k),z=hashes[k];
    need(z.xsum===sha256(bytes),"archive");
    const p=parseTokens(bytes);
    need(sha256(p.data)===z.rsum,"int32");
    data[k]=p.rows;
    if(k==="cal"){
      model=fit(samples(data.cal,meta.cal));
      need(JSON.stringify(lock.winners)===JSON.stringify(model.winners),"selection mismatch");
    }
  }
  return evaluate(data,meta,model);
}
module.exports={run,evaluate};
if(require.main===module){
  const fs=require("fs"),root=process.argv[2]+"/";
  console.log(JSON.stringify(run(fs.readFileSync(root+"metadata.json","utf8"),
       k=>Uint8Array.from(fs.readFileSync(root+k+"_tokens.npz")),require("./fit_locked.json")),null,2));
}
