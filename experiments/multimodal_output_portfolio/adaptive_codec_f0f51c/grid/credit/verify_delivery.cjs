"use strict";

// Check the published path counts without reading private prompts or media.
const {check}=require("../evaluation/price_support.cjs");

function verify(plans,scores,log) {
  const result={};
  const sum=(k,t)=>{result[k]=(result[k]||0)+t;};
  const total=a=>a.reduce((s,t)=>s+t,0);
  const n=total(plans.counts);
  const ids=new Set();
  const names=[];
  for (const [i,seed] of [17,71,131].entries()) {
    const slot=seed+"HS";
    for (const label of ["B","S","T","W","S2","T2","W2"])
      names.push([slot+"_"+label,"fixed",plans.market,"market",label,i]);
    for (const size of ["2","3","4"]) for (const mode of ["D","S"])
      names.push([slot+"_W",size+mode,plans.heads[slot][size][mode],size,mode,i]);
  }
  check(names.length===39 && Object.keys(log.paths).length===39,"coverage");
  for (const [name,task,plan,group,mode,i] of names) {
    const entry=log.paths[name+"_"+task];
    const a=entry.accounting;
    check(entry.task===task && entry.slot===name && !ids.has(entry.binding) &&
          entry.source===log.intake && entry.initial_mode==="fresh" &&
          entry.previous_outputs===0 && entry.largest_error===0,"identity");
    ids.add(entry.binding);
    const hist=plan.histograms[entry.draw];
    const used=hist[0].map((_,j)=>total(hist.map(r=>r[j])));
    let held=0,paid=0,failed=0,attempts=0,requests=0;
    const selected=[0,0,0,0];
    for (const [r,s,m,c] of entry.paths) {
      check(Number.isSafeInteger(c) && c>0 && (s===0||s===1) && used[r]>=c,"record");
      used[r]-=c;
      const market=task==="fixed";
      if (market) check([0,1].includes(r) && (r || !s) && m===15,"full");
      else if (r<11) check([0,4,5].includes(r) && m===r && s===0,"direct");
      else check([18,30].includes(r) && (s ? m===1 || (r===30 && m===4) : m===0),"paid");
      const buy=Number(market?r===1:r>=11);
      const edits=[1,2,4,8].map(b=>Number((m&b)!==0));
      requests+=c;
      attempts+=c*buy;
      failed+=c*(buy-s);
      paid+=c*(buy+(market?0:total(edits)));
      held+=c*(market?buy:buy?2:total(edits));
      edits.forEach((x,j)=>{selected[j]+=x*c;});
    }
    check(!used.some(Boolean) && n===requests && entry.selected.join()===selected.join() &&
          entry.files===4*n && entry.cold_reused===n && a.account===n && a.outputs===n &&
          a.orders===n+attempts && a.readings===attempts && a.paid===paid && a.held===held &&
          paid<=held && held<=plan.budget && entry.failed===failed &&
          entry.ingress===9600*(attempts-failed) && entry.successful===attempts-failed,"account");
    check(entry.words===(group==="market"?0:attempts-failed) &&
          total(Object.values(entry.reference_head))===entry.words &&
          total(Object.values(entry.choices))===selected[0],"HIA");
    const J=scores.comparisons[group].methods[mode].J_seeds[i];
    check(entry.expected_J===J && entry.difference===entry.measured_J-J,"reference risk");
    for (const key of ["account","outputs","orders","readings","paid","held"]) sum(key,a[key]);
    for (const key of ["files","cold_reused","failed","words","ingress"]) sum(key,entry[key]);
    for (const label of ["certified","range_miss","undecided"]) {
      sum("output_"+label,entry.choices[label]);
      sum("reference_"+label,entry.reference_head[label]);
    }
    sum("bytes",total(entry.bytes));
    sum("paths",1);
  }
  for (const [key,count] of Object.entries(result)) check(log.summary[key]===count,key);
  return result;
}

if (typeof module!=="undefined") {
  module.exports={verify};
  if (require.main===module) {
    const fs=require("node:fs"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(__dirname+"/"+k+"_v1.json");
    const hash=k=>crypto.createHash("sha256").update(read(k)).digest("hex");
    const data=k=>JSON.parse(read(k));
    const scores=data("scores"),log=data("delivery");
    check(hash("policies")===scores.policy && hash("scores")===log.scores,"inputs");
    console.log(JSON.stringify(verify(data("policies"),scores,log),null,2));
  }
}
