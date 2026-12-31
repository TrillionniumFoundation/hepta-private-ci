// Deliberate local fault (7 + 5 -> 13) and a separate signed correction.
// Only this test constructs the faulty copy. Never loaded by the shipping reader.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {makeArithmetic,restoreArithmetic,restoreFastArithmetic,probeArithmetic} from "./arithmetic.js";
const digest=w=>createHash("sha256").update(w).digest("hex");
function transform(x){
  for(let d=1;d<128;d+=d)for(let j=0;j<128;j+=2*d)for(let k=j;k<j+d;k++){
    const a=x[k],b=x[k+d];
    x[k]=a+b;x[k+d]=a-b;
  }
  return x;
}
const source=7,slot=5,original=makeArithmetic().weights();
function edit(base,signedTarget){
  // Recover the scaled two-class response and the convolution spectrum from
  // a single basis pulse. Calibration contains no desired answers.
  const basis=new Float32Array(base.length);
  basis[source*128+slot]=1;
  const value=(s,q)=>probeArithmetic(basis,"add",s,q).scores[0];
  const a=value(source,slot),b=value(0,slot);
  const eigen=transform(Float64Array.from({length:128},(_,j)=>value(source,j^slot)/a));
  assert.ok(Math.min(...eigen)>0);
  const inv=transform(Float64Array.from(eigen,z=>1/(128*z)));
  const current=probeArithmetic(base,"add",source,slot).scores[0];
  const updated=base.slice(),journal=base.slice(0,1280);
  for(let s=0;s<10;s++){
    const u=(Number(s===source)-b/(a+9*b))/(a-b);
    for(let q=0;q<128;q++)updated[s*128+q]+=(signedTarget-current)*u*inv[q^slot];
  }
  return {updated,journal};
}
function differences(w,z){return w.reduce((n,x,i)=>n+Number(x!==z[i]),0)}
function audit(w){
  const effect=[];
  let offTarget=0,minimum=Infinity,maxUnused=0;
  for(const op of ["add","sub","mul"])for(let x=0;x<10;x++)for(let j=0;j<128;j++){
    const before=probeArithmetic(original,op,x,j),after=probeArithmetic(w,op,x,j);
    if(before.read===null){
      assert.equal(after.read,null);
      maxUnused=Math.max(maxUnused,...after.scores.map(Math.abs));
      continue;
    }
    if(after.read===null||before.read.digit!==after.read.digit||before.read.carry!==after.read.carry)
      effect.push({op,x,y:j%10,c:Math.trunc(j/10),before:before.read,after:after.read});
    if(after.read)minimum=Math.min(minimum,after.read.minMargin);
    before.scores.forEach((z,i)=>{
      if(!(op==="add"&&x===source&&j===slot&&i===0))
        offTarget=Math.max(offTarget,Math.abs(z-after.scores[i]));
    });
  }
  return {changed:effect,coefficients:differences(w,original),offTarget,minimum,maxUnused};
}
const bad=edit(original,1);
const fixed=edit(bad.updated,-1);
const error=audit(bad.updated),repair=audit(fixed.updated);
assert.equal(error.changed.length,1);
assert.equal(repair.changed.length,0);
const h=restoreFastArithmetic(bad.updated),full=restoreArithmetic(bad.updated);
const propagated={};
for(const op of ["add","sub","mul"]){
  let wrong=0,rejected=0,first=null;
  for(let i=0;i<100;i++)for(let j=0;j<100;j++){
    const text=[op,String(i),String(j)],result=h.run(...text);
    const key=String(op==="add"?i+j:op==="sub"?i-j:i*j);
    if(!result)rejected++;
    else if(result.answer!==key){
      wrong++;
      if(!first){
        first={inputs:text,expected:key,read:result.answer,margin:result.minMargin};
        assert.equal(full.run(...text).answer,first.read);
        assert.equal(restoreArithmetic(fixed.updated).run(...text).answer,key);
      }
    }
  }
  propagated[op]={n:10000,wrong,rejected,first};
}
assert.ok(propagated.mul.wrong>0&&propagated.sub.wrong===0);
const restored=bad.updated.slice();
restored.set(bad.journal);
assert.equal(digest(restored),digest(original));
console.log(JSON.stringify({error,repair,propagated,initial:digest(original),corrected:digest(fixed.updated),
  afterJournalUndo:digest(restored),journalBytes:bad.journal.byteLength},null,2));
