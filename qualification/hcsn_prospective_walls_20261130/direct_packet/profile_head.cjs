// Profile the output head at every existing candidate sender.
const fs = require("node:fs"), path = require("node:path"), crypto = require("node:crypto");
const {prepare, receiver, random} = require("../bit_channel/study.cjs");
const {headSolve, risk, proposal, tables} = require("./fit.cjs");
const manifest = require("./sources.json");
const gun = {TRAIN:{sha:"60ac1f3be7edcac7d2e1db21cfb0690eb755ee6b"},TEST:{sha:"e869bac2105820c5f63fab238fe40ce6c8f9da8f"}};

function load(folder,name,part) {
  const blob=fs.readFileSync(path.join(folder,name+"_"+part+".ts"));
  const id=crypto.createHash("sha1").update("blob "+blob.length+"\0").update(blob).digest("hex");
  if(id!==(name==="GunPoint"?gun:manifest[name])[part].sha)throw Error("input mismatch");
  return blob.toString("utf8");
}

function run(train, test, k, seed, profile) {
  const f=receiver("physical"), d=train[0].x[0].length, rng=random(seed);
  let w=Float64Array.from({length:d+1},()=>(rng()-.5)*.7/Math.sqrt(d));
  const start=w.slice(); let fits=0;
  function fit(w) { fits++; return headSolve(train,w,f,k); }
  let h=fit(w), loss=risk(train,w,f,h,k).obj;
  const curve=[loss], selected=[];
  for(let sweep=0;sweep<24;++sweep) {
    const lut=tables(f,h,k);
    let best=w,bestHead=h,bestLoss=loss,chosen=[0,0];
    for(const eta of [1,4]) {
      const target=proposal(train,w,lut,eta);
      for(const mix of [1,.5,.25]) {
        const candidate=w.map((val,i)=>val+mix*(target[i]-val));
        const nextHead=profile?fit(candidate):h;
        const score=risk(train,candidate,f,nextHead,k).obj;
        if(score<bestLoss) {best=candidate;bestHead=nextHead;bestLoss=score;chosen=[eta,mix];}
      }
    }
    w=best; h=profile?bestHead:fit(w);
    const next=risk(train,w,f,h,k).obj;
    if(next>loss+1e-10)throw Error("lost monotonicity");
    loss=next; curve.push(loss);selected.push(chosen);
  }
  const summary=({obj,mse,nll,accuracy})=>({obj,mse,nll,accuracy});
  return {seed,profile,head_solves:fits,sender_move:Math.hypot(...w.map((v,i)=>v-start[i])),
          train:summary(risk(train,w,f,h,k)),held:summary(risk(test,w,f,h,k)),curve,selected};
}

const [folder,name,method,seed]=process.argv.slice(2);
if(!["profile","oldhead"].includes(method))throw Error("unrecognized method");
const {train,test,labels} = prepare(load(folder,name,"TRAIN"),load(folder,name,"TEST"));
const clock=process.hrtime.bigint();
const out=run(train,test,labels.length,Number(seed),method==="profile");
out.dataset=name;out.fit_score_seconds=Number(process.hrtime.bigint()-clock)*1e-9;
console.log(JSON.stringify(out));
