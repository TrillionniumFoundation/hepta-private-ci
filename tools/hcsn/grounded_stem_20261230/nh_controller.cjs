"use strict";
// This controller receives exactly one physical table and an unlabelled task file.
const fs=require("node:fs"), crypto=require("node:crypto");
const {compile,decode,answer}=require("./na_model.cjs");
const {strict:eq}=require("node:assert");
const {digest}=require("./gsm_edit.cjs");
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
function predict(q,w){
  const c=decode(w);
  const perms=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];
  const outcomes=q.map(t=>{
    const obj=compile(t);
    const y=answer(obj,c);
    eq.ok(y===0||y===1);
    for(const p of perms)
      eq.equal(answer({...obj,boxes:p.map(j=>obj.boxes[j])},c),y);
    return y;
  });
  return {inference:sha(JSON.stringify(outcomes)),panel:digest(q),
          n:q.length,permutations:q.length*6,role:c.roles,mode:c.mode,
          separate:c.separate,uniform:c.uniform};
}
if(require.main===module){
  const q=JSON.parse(fs.readFileSync(process.argv[2],"utf8"));
  const w=JSON.parse(fs.readFileSync(0,"utf8"));
  process.stdout.write(JSON.stringify(predict(q,w))+"\n");
}
module.exports={predict};
