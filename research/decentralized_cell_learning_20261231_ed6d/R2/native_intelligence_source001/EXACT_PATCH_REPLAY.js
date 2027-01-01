function applyExact(base, patch) {
 const next = new Map(base), reports=[];
 const sections=patch.split(/(?=^diff --git )/m).filter(x=>x.trim());
 for(const section of sections) {
  const lines=section.split("\n"); if(lines.at(-1)==="")lines.pop();
  const header=/^diff --git a\/(.*?) b\/(.*)$/.exec(lines[0]);
  if(!header||header[1]!==header[2])throw Error("Unsupported patch identity");
  const path=header[2], exists=next.has(path), old=exists?next.get(path):"";
  if(!old.endsWith("\n")&&old!=="")throw Error("Missing original final newline");
  const original=old===""?[]:old.slice(0,-1).split("\n"), out=[];
  let cursor=0,hunks=0;
  for(let i=1;i<lines.length;){
   const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(lines[i]);
   if(!m){i++;continue;}
   const os=Number(m[1]),oc=m[2]===undefined?1:Number(m[2]), ns=Number(m[3]),nc=m[4]===undefined?1:Number(m[4]);
   const begin=os===0?0:os-1;
   if(begin<cursor||begin>original.length)throw Error("Hunk source range");
   out.push(...original.slice(cursor,begin));cursor=begin;
   if(out.length!==(ns===0?0:ns-1))throw Error("Hunk destination range");
   let oldSeen=0,newSeen=0;i++;hunks++;
   while(i<lines.length&&!lines[i].startsWith("@@")) {
    const line=lines[i], kind=line[0],value=line.slice(1);
    if(kind===" "||kind==="-"){if(original[cursor]!==value)throw Error("Exact preimage mismatch "+path+":"+cursor);cursor++;oldSeen++;}
    if(kind===" "||kind==="+"){out.push(value);newSeen++;}
    if(![" ","-","+"].includes(kind))throw Error("Unsupported hunk line");
    i++;
   }
   if(oldSeen!==oc||newSeen!==nc)throw Error("Hunk size mismatch");
  }
  out.push(...original.slice(cursor));const content=out.length?out.join("\n")+"\n":"";next.set(path,content);reports.push({path,hunks,new_file:!exists});
 }
 return {next,reports};
}
