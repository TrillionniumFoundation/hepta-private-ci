function applyPatch(patch,sourceMap,reverse){
 const lines=patch.endsWith("\n")?patch.slice(0,-1).split("\n"):patch.split("\n");
 let i=0,hunks=0,files=0;const result={...sourceMap};
 while(i<lines.length){
  if(!lines[i].startsWith("--- "))throw Error("patch header "+i);
  const old=lines[i++].slice(4),next=lines[i++].slice(4);
  const path=(old==="/dev/null"?next:old).replace(/^[ab]\//,"");
  const input=sourceMap[path]||"",src=input===""?[]:input.slice(0,-1).split("\n");
  let pos=0,out=[];files++;
  while(i<lines.length&&!lines[i].startsWith("--- ")){
   const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(lines[i++]);if(!m)throw Error("hunk");
   const os=Number(m[1]),oc=m[2]===undefined?1:Number(m[2]),ns=Number(m[3]),nc=m[4]===undefined?1:Number(m[4]);
   const start=reverse?(nc===0?ns:ns-1):(oc===0?os:os-1),expectedBefore=reverse?nc:oc,expectedAfter=reverse?oc:nc;
   if(start<pos)throw Error("overlap");out.push(...src.slice(pos,start));pos=start;let used=0,added=0;
   while(i<lines.length&&!lines[i].startsWith("@@ ")&&!lines[i].startsWith("--- ")){
    const line=lines[i++];let op=line[0],value=line.slice(1);if(reverse)op=op==="+"?"-":op==="-"?"+":op;
    if(op===" "||op==="-"){if(src[pos]!==value)throw Error("hunk content "+path+" "+pos);pos++;used++;}
    if(op===" "||op==="+"){out.push(value);added++;}
    if(![" ","+","-"].includes(op))throw Error("unsupported patch row");
   }
   if(used!==expectedBefore||added!==expectedAfter)throw Error("hunk length");hunks++;
  }
  out.push(...src.slice(pos));result[path]=out.length?out.join("\n")+"\n":"";
 }
 return {result,hunks,files};
}
