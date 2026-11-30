// Profile the output head at every existing candidate sender.
const fs = require("node:fs"), path = require("node:path"), crypto = require("node:crypto");
const {prepare, receiver, random} = require("../bit_channel/study.cjs");
const {headSolve, risk, proposal, tables, probabilities} = require("./fit.cjs");
const manifest = require("./sources.json");
const gun = {TRAIN:{sha:"60ac1f3be7edcac7d2e1db21cfb0690eb755ee6b"},TEST:{sha:"e869bac2105820c5f63fab238fe40ce6c8f9da8f"}};

function load(folder,name,part) {
  const blob=fs.readFileSync(path.join(folder,name+"_"+part+".ts"));
  const id=crypto.createHash("sha1").update("blob "+blob.length+"\0").update(blob).digest("hex");
  if(id!==(name==="GunPoint"?gun:manifest[name])[part].sha)throw Error("input mismatch");
  return blob.toString("utf8");
}


// Evaluate the replacement head identity at fixed sender, using an independent
// squared-difference calculation. All data used here are training inputs.
function gainIdentity(train, w, f, oldH, newH) {
  const k=oldH[0].length;
  const dev=f.map(row=>Array.from({length:k},(_,c)=>row.reduce((tot,v,j)=>tot+v*(oldH[j][c]-newH[j][c]),0)));
  const norm=dev.map(row=>row.reduce((tot,v)=>tot+v*v,0));
  let value=0,reg=0;
  for(const s of train){
    const {prob}=probabilities(s.x,w);
    value+=prob.reduce((total,p,i)=>total+p*norm[i],0)/train.length;
  }
  for(let j=1;j<oldH.length;j++)for(let c=0;c<k;c++)reg+=.001*(oldH[j][c]-newH[j][c])**2;
  return value+reg;
}
function trace(train,k,seed) {
  const f=receiver("physical"), d=train[0].x[0].length, rng=random(seed);
  let w=Float64Array.from({length:d+1},()=>(rng()-.5)*.7/Math.sqrt(d));
  let h=headSolve(train,w,f,k); const records=[];
  for(let sweep=0;sweep<24;sweep++) {
    const lut=tables(f,h,k), parent=risk(train,w,f,h,k).obj;
    let bestFixed=0,bestProfile=0;
    const pairs=[{fixed:parent,profile:parent,index:0}],cand=[w];
    let maxIdentityError=0;
    for(const eta of [1,4]){
      const target=proposal(train,w,lut,eta);
      for(const fraction of [1,.5,.25]){
        const next=w.map((v,i)=>v+fraction*(target[i]-v));
        const H=headSolve(train,next,f,k);
        const fixed=risk(train,next,f,h,k).obj, profile=risk(train,next,f,H,k).obj;
        const id=pairs.length;
        maxIdentityError=Math.max(maxIdentityError,Math.abs(fixed-profile-gainIdentity(train,next,f,h,H)));
        pairs.push({fixed,profile,index:id});cand.push(next);
        if(fixed<pairs[bestFixed].fixed)bestFixed=id;
        if(profile<pairs[bestProfile].profile)bestProfile=id;
      }
    }
    if(maxIdentityError>1e-9)throw Error("head adjustment identity failed");
    const extra=pairs[bestFixed].profile-pairs[bestProfile].profile;
    if(extra< -1e-12)throw Error("negative local opportunity");
    records.push({sweep:sweep+1, fixed_choice:bestFixed,profile_choice:bestProfile,
                  extra_train_gain:extra,largest_identity_error:maxIdentityError,
                  largest_head_adjustment:Math.max(...pairs.map(v=>v.fixed-v.profile))});
    w=cand[bestFixed];h=headSolve(train,w,f,k);
  }
  return records;
}
const [folder]=process.argv.slice(2); const all=[];
for(const name of [...Object.keys(manifest),"GunPoint"]){
  const {train,labels}=prepare(load(folder,name,"TRAIN"),load(folder,name,"TEST"));
  for(const seed of [17,41,73])all.push({dataset:name,seed,rows:trace(train,labels.length,seed)});
}
console.log(JSON.stringify(all));
