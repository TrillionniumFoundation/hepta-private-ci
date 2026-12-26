"use strict";

const {check}=require("../evaluation/price_support.cjs");
const {audit}=require("../revision/tangent.cjs");

function verify(book,plans,prefix) {
  const counts=plans.counts;
  check(JSON.stringify(counts)===JSON.stringify(prefix.counts) &&
        plans.prices===prefix.selection && counts[0]+counts[1]===counts[2]+counts[3],"cohort");
  const total=counts.reduce((x,y)=>x+y,0);
  const slots=["17HS","71HS","131HS"];
  check(plans.assignment===751111 && plans.failure===751113 &&
        book.binding.bootstrap===751109 && book.binding.draw===plans.assignment &&
        book.binding.failure===plans.failure &&
        JSON.stringify(book.models)===JSON.stringify(plans.models),"release");
  const fixed=plans.market;
  check(counts.join()===fixed.counts.join(),"groups");
  check(fixed.tickets.length===1 && fixed.tickets[0]===2**32 &&
        fixed.histograms.length===1 && fixed.histograms[0].length===4 &&
        fixed.budget*2===total &&
        fixed.histograms[0].every((r,b)=>r.length===9 &&
          r.every((x,j)=>x===(j===Number(b>1)?counts[b]:0))),"fixed schedule");
  check(Object.keys(book.fitted).length===3 && Object.keys(plans.heads).length===3,"arms");
  const proofs={};
  for (const name of slots) {
    const data=book.fitted[name];
    const available=book.reviews[name].rows;
    for (const family of ["S","T","W"]) {
      const chosen=["B",...[1,2,3].map(k=>family+k)].filter(k=>available[k].eligible)
        .reduce((x,y)=>available[y].score.J>available[x].score.J?y:x);
      for (const [mode,k] of [["B","B"],[family,chosen],
                             [family+"2",available[family+"2"].eligible?family+"2":"B"]]) {
        const record=plans.models[name][mode];
        check(k===record.alias && record.model===available[k].model,"developer choice");
      }
    }
    const choices=plans.heads[name];
    check(Object.keys(choices).sort().join()==="2,3,4","budgets");
    for (const [k,set] of Object.entries(choices)) {
      check(Object.keys(set).sort().join()==="D,S","menu");
      for (const [mode,record] of Object.entries(set)) {
        check(record.scope===(mode==="S"?"static":"full") &&
              JSON.stringify(record.counts)===JSON.stringify(counts) &&
              record.budget*2===total*Number(k),"contract");
        const prices={signals:data.signals,table:data[mode==="D"?"D":"E"]};
        const proof=audit(record,prices,mode);
        check(BigInt(proof.gap[1])<=1000n && BigInt(proof.upper[1])<=BigInt(record.limits[1]),"gap");
        proofs[name+"/"+k+"/"+mode]=proof;
      }
    }
  }
  return proofs;
}

if (typeof module!=="undefined") {
  module.exports={verify};
  if (require.main===module) {
    const fs=require("node:fs"),crypto=require("node:crypto");
    const read=name=>fs.readFileSync(__dirname+"/"+name+"_v1.json");
    const sha=name=>crypto.createHash("sha256").update(read(name)).digest("hex");
    const plans=JSON.parse(read("policies"));
    check(sha("selection")===plans.prices && sha("prefix")===plans.prefix,"price lock");
    const proofs=verify(JSON.parse(read("selection")),plans,JSON.parse(read("prefix")));
    console.log(JSON.stringify(proofs,null,2));
  }
}
