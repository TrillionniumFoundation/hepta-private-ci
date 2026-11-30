// Post-result diagnosis of what one actual random packet can convey.
const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
const {prepare,receiver,random}=require("../bit_channel/study.cjs");
const {headSolve,risk,proposal,probabilities,tables}=require("./fit.cjs");
function fitDirect(train,k,seed) {
  const rng=random(seed), f=receiver("physical"), d=train[0].x[0].length;
  let w=Float64Array.from({length:d+1},()=>(rng()-.5)*.7/Math.sqrt(d)), h=headSolve(train,w,f,k);
  for(let t=0;t<24;t++) {
    const lut=tables(f,h,k);let best=w, score=risk(train,w,f,h,k).obj;
    for(const eta of [1,4]) {
      const proposalW=proposal(train,w,lut,eta);
      for(const fraction of [1,.5,.25]){
        const trial=w.map((a,j)=>a+fraction*(proposalW[j]-a));
        const cost=risk(train,trial,f,h,k).obj;
        if(cost<score){score=cost;best=trial;}
      }
    }
    w=best; h=headSolve(train,w,f,k);
  }
  return {w,h,f};
}
function law(data,w,k) {
  const p=Array.from({length:64},()=>new Float64Array(k));
  const py=new Float64Array(k), pz=new Float64Array(64);
  for(const s of data) {
    const {prob}=probabilities(s.x,w);
    py[s.y]+=1/data.length;
    for(let z=0;z<64;z++) p[z][s.y]+=prob[z]/data.length;
  }
  const decision=[], highest=Math.max(...py);
  let cap=0, mi=0;
  for(let z=0;z<64;z++) {
    pz[z]=p[z].reduce((a,b)=>a+b,0);
    const best=Math.max(...p[z]);
    cap+=best; decision[z]=p[z].indexOf(best);
    for(let y=0;y<k;y++) if(p[z][y]>0) mi+=p[z][y]*Math.log2(p[z][y]/(pz[z]*py[y]));
  }
  return {p,cap,mi,decision,majority:highest};
}
function main(){
  const data=process.argv[2], endpoints=require("./results.json");
  const manifest=require("./sources.json"), results=[];
  for(const [name,parts] of Object.entries(manifest)){
    const read=part=>{
      const b=fs.readFileSync(path.join(data,name+"_"+part+".ts"));
      if(crypto.createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")!==parts[part].sha) throw Error("input hash");
      return b.toString("utf8");
    };
    const {train,test,labels}=prepare(read("TRAIN"),read("TEST")), k=labels.length;
    for(const seed of [17,41,73]){
      const {w,h,f}=fitDirect(train,k,seed);
      const original=endpoints.find(r=>r.dataset===name && r.method==="direct" && r.seed===seed).held.accuracy;
      const replay=risk(test,w,f,h,k).accuracy;
      if(Math.abs(original-replay)>1e-10)throw Error("direct endpoint replay");
      const training=law(train,w,k), held=law(test,w,k);
      const trainedLookup=training.decision.reduce((s,cl,z)=>s+held.p[z][cl],0);
      if(replay>held.cap+1e-12 || trainedLookup>held.cap+1e-12)throw Error("packet ceiling");
      results.push({name,seed,classification_head:replay,train_lookup:trainedLookup,
                    held_empirical_oracle:held.cap,held_empirical_mutual_information_bits:held.mi,
                    held_majority:held.majority});
    }
  }
  console.log(JSON.stringify(results,null,2));
}
main();
