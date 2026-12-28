function applyPatch(before,patch,reverse=false){
 const a=before.split("\n");if(a.at(-1)==="")a.pop();const ls=patch.split("\n");if(ls.at(-1)==="")ls.pop();
 const out=[];let cursor=0,i=0,hunks=0;
 while(i<ls.length){
  const m=ls[i].match(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/);
  if(!m){i++;continue;}
  hunks++;const start=+(reverse?m[3]:m[1]),oldCount=+(m[reverse?4:2]??1),newCount=+(m[reverse?2:4]??1),at=oldCount===0?start:start-1;
  if(at<cursor)throw Error("overlapping patch");
  while(cursor<at)out.push(a[cursor++]);
  let oldN=0,newN=0;i++;
  while(i<ls.length&&!ls[i].startsWith("@@ ")&&!ls[i].startsWith("diff --git ")&&!ls[i].startsWith("--- ")){
   let c=ls[i][0],line=ls[i].slice(1);if(c==="\\"){i++;continue;}if(reverse)c=c==="+"?"-":c==="-"?"+":c;
   if(c===" "||c==="-"){if(a[cursor]!==line)throw Error("patch source mismatch "+cursor);cursor++;oldN++;}
   if(c===" "||c==="+"){out.push(line);newN++;}
   if(![" ","+","-"].includes(c))throw Error("bad patch line");i++;
  }
  if(oldN!==oldCount||newN!==newCount)throw Error("patch counts");
 }
 while(cursor<a.length)out.push(a[cursor++]);
 if(!hunks)throw Error("no hunks");return out.join("\n")+"\n";
}
