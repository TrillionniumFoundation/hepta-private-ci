function applyUnified(base, patch, reverse=false) {
  const need=(ok,why)=>{if(!ok)throw new Error(why)};
  need(base.endsWith("\n")&&patch.endsWith("\n"),"terminal LF");
  const input=base.slice(0,-1).split("\n"), lines=patch.slice(0,-1).split("\n"), out=[];
  need(lines[0].startsWith("--- ")&&lines[1].startsWith("+++ "),"two file headers");
  let i=2,pos=0,hunks=0,added=0,removed=0;
  while(i<lines.length) {
    const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(lines[i++]);
    need(!!m,"hunk header");
    const os=Number(m[reverse?3:1]),oc=Number(m[reverse?4:2]??1);
    const ns=Number(m[reverse?1:3]),nc=Number(m[reverse?2:4]??1);
    const start=oc===0?os:os-1;
    need(start>=pos&&start<=input.length,"old hunk range");
    out.push(...input.slice(pos,start));pos=start;
    need(out.length===(nc===0?ns:ns-1),"new hunk offset");
    let oldCount=0,newCount=0;
    while(i<lines.length&&!lines[i].startsWith("@@ ")) {
      const line=lines[i++];let op=line[0];const body=line.slice(1);
      need(op===" "||op==="+"||op==="-","ordinary LF text patch");
      if(reverse)op=op==="+"?"-":op==="-"?"+":op;
      if(op===" "||op==="-"){need(input[pos]===body,"exact preimage line");pos++;oldCount++;}
      if(op===" "||op==="+"){out.push(body);newCount++;}
      if(op==="+")added++;if(op==="-")removed++;
    }
    need(oldCount===oc&&newCount===nc,"hunk lengths");hunks++;
  }
  out.push(...input.slice(pos));return {text:out.join("\n")+"\n",hunks,added,removed};
}