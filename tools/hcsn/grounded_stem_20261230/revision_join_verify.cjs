"use strict";
// Compare against returned fields of the pinned interpreter, including rejected substitutions.
const {need,eq,digest,zero}=require("./predictor_revision.cjs");
const A=require("./revision_join.cjs");
const X=require("./dogo_physical.json"),F=require("./lifetime_results.json");
const {run}=require("./revision_join_test.cjs");
function verify(real){
    const {vectors,result}=run();
    need(real.graph===A.GRAPH&&real.fixture===digest(vectors)&&real.trace===result.trace&&
         real.valid===result.valid&&real.invalid===result.invalid&&real.successful_steps===212*real.valid&&
         real.live_donor_changes===result.changedByLiveDonor,"independent transcript");
    for(let i=0;i<12;i++){
        const receipt=real.receipts[i],v=vectors.valid[320+i];
        need(eq(real.probes[i],[receipt.values,A.protect(receipt.values)])&&
             eq(receipt.values,A.point(v)),"probe "+i);
    }
    function make(s,id,prefix){
        return [{domain:s.domain,id,prefix:digest(prefix),state:digest(s),complete:true},
                {id,prefix,complete:true}];
    }
    const fresh=extra=>A.freeze("case",X.donor,extra,F.patch);
    const p=[0,0,2,2,0,1,4,4],s0=fresh(zero(96));
    const s=A.advance(s0,...make(s0,1,p));
    const a=make(s,2,[0,0,2]),b=make(s,3,p);
    const r=real.receipts;
    need(eq(A.read(s,...a,r[0]),real.probes[0][1]),"read");
    need(eq(A.read(s,...b,r[10]),real.probes[10][1]),"read late");
    let denied=0;
    for(const i of [2,3,4,11]){
        try{A.read(s,...(i===11?b:a),r[i])}catch(e){
            need(e.message==="result","wrong reason");
            denied++;continue;
        }
        throw Error("wrong result accepted");
    }
    const extra=zero(96);extra[18]=64512;
    const e=fresh(extra),c=make(e,4,[1,4]);
    const guarded=A.read(e,...c,r[7]);
    need(eq(guarded,[131,1])&&r[7].values[6]===0,"protected score");
    // Receipt #1 has the same result as #0 although its claimed age is 0, not 1.
    need(eq(A.read(s,...a,r[1]),A.read(s,...a,r[0])),"same bucket expected");
    let mismatch=false;
    try{A.proposal(s,a[0],{...a[1],supplied:vectors.valid[321]})}
    catch(err){need(err.message==="payload","age");mismatch=true}
    need(mismatch,"pre-execution evidence");
    return {separateTrace:real.trace,probes:12,denied,guarded,ageAmbiguity:true};
}
module.exports=verify;
if(require.main===module){
    const raw=require("node:fs").readFileSync(process.argv[2],"utf8");
    console.log(JSON.stringify(verify(JSON.parse(raw))));
}
