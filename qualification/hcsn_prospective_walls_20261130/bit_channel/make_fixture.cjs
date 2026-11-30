const fs = require("node:fs"), path = require("node:path"), crypto = require("node:crypto");
const {prepare,receiver} = require("./study.cjs");
function read(part,expected) {
  const b=fs.readFileSync(path.join(process.argv[2],"BasicMotions_"+part+".ts"));
  if(crypto.createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")!==expected) throw Error("input hash");
  return b.toString("utf8");
}
const s=prepare(read("TRAIN","49452c6e6309742dc0609896136aa3e727428533"),read("TEST","f44be88c557bb914c3d30098ac809795a269c41d"));
const payload={train:s.train.map(a=>a.x), test:s.test.map(a=>a.x), y:s.train.map(a=>a.y), truth:s.test.map(a=>a.y),
  receivers:Object.fromEntries(["physical","plain","noFeedback"].map(k=>[k,receiver(k)]))};
const code=fs.readFileSync(path.join(__dirname,"gpu.py"),"utf8");
const contents=JSON.stringify(payload,(_,v)=>typeof v==="number"?Number(v.toPrecision(12)):v);
fs.writeFileSync(process.argv[3],code+"\nmain(json.loads(r'''"+contents+"'''))\n");
