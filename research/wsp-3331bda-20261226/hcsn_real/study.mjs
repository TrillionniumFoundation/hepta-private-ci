import {readFileSync as read} from "node:fs";
import {createHash} from "node:crypto";
import {makeQvi} from "./core.mjs";
function study(q,get,names=["trained_raw","trained_anchored_folded"],modes=q.modes) {
  const d=q.data(get("development_inputs.bin"),1495);
  const reports={};
  for (const tag of names) {
    const rec=reports[tag]={};
    const anchor=tag==="trained_anchored_folded";
    const other=anchor?"trained_raw":"trained_anchored_folded";
    const raw=get(tag+".hcsnq"), backup=Uint8Array.from(raw);
    const w=q.decode(raw);
    const x=q.decode(get(other+".hcsnq"));
    const ref=q.reference(get(tag+".torch_logits.bin"),1495);
    const parent=q.body(w,d);
    const old=q.logits(w,parent.phi);
    const observed=q.score(old,d.y,ref);
    q.insist(observed.changes===0 && observed.correct===(anchor?1357:1135));
    q.insist(observed.max<(anchor?.0002:.00003) && observed.rms<(anchor?.00003:.000004));
    rec.torch=observed;
    rec.parent={...parent.metrics,...q.score(old,d.y,old)};
    const v=w.slice();
    v.set(x.subarray(76),76);
    try {
      raw.set(q.serialize(raw,v));
      const a=q.decode(raw);
      q.insist(a.every((value,i)=>Object.is(value,i<76?w[i]:x[i])));
      rec.cross=q.score(q.logits(a,parent.phi),d.y,old);
    } finally {
      raw.set(backup);
      q.insist(raw.every((x,i)=>x===backup[i]));
    }
    for (const mode of modes) {
      if(mode==="parent")continue;
      const alt=q.body(w,d,mode);
      rec[mode]={...alt.metrics,...q.score(q.logits(w,alt.phi),d.y,old)};
    }
    rec.restored=true;
  }
  return reports;
}

const dir=process.argv[2];
const pins={
  "trained_raw.hcsnq": "ddee3083fe7094614f5306995f1600e762675060",
  "trained_anchored_folded.hcsnq": "79275ff700fb488039d65be9ed1514486611df04",
  "trained_raw.torch_logits.bin": "cd3d411b11112d8461f980b308cb19887fd82aa1",
  "trained_anchored_folded.torch_logits.bin": "25ea478c28e4e03f4eb9953617d29c1398c431d6",
  "development_inputs.bin": "27baaaf87cda2505631d42faf71584f9e1807346"
};
function get(name) {
  const file=read(dir+"/"+name);
  const digest=createHash("sha1").update("blob "+file.length+"\0").update(file).digest("hex");
  if(digest!==pins[name])throw new Error("unbound input");
  return new Uint8Array(file);
}
console.log(JSON.stringify(study(makeQvi(),get)));
