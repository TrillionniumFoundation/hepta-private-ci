function lineOps(before, after) {
  const a=before===""?[]:before.slice(0,-1).split("\n");
  const b=after===""?[]:after.slice(0,-1).split("\n");
  if((before!==""&&!before.endsWith("\n"))||(after!==""&&!after.endsWith("\n"))) throw new Error("LF required");
  let prefix=0,suffix=0;
  while(prefix<a.length&&prefix<b.length&&a[prefix]===b[prefix])prefix++;
  while(suffix<a.length-prefix&&suffix<b.length-prefix&&a[a.length-1-suffix]===b[b.length-1-suffix])suffix++;
  const aa=a.slice(prefix,a.length-suffix),bb=b.slice(prefix,b.length-suffix);
  const dp=Array.from({length:aa.length+1},()=>new Uint32Array(bb.length+1));
  for(let i=aa.length-1;i>=0;i--)for(let j=bb.length-1;j>=0;j--)dp[i][j]=aa[i]===bb[j]?dp[i+1][j+1]+1:Math.max(dp[i+1][j],dp[i][j+1]);
  const ops=a.slice(0,prefix).map(t=>[" ",t]);let i=0,j=0;
  while(i<aa.length||j<bb.length){
    if(i<aa.length&&j<bb.length&&aa[i]===bb[j]){ops.push([" ",aa[i]]);i++;j++;}
    else if(i<aa.length&&(j===bb.length||dp[i+1][j]>=dp[i][j+1]))ops.push(["-",aa[i++]]);
    else ops.push(["+",bb[j++]]);
  }
  for(const t of a.slice(a.length-suffix))if(suffix)ops.push([" ",t]);
  return ops;
}
function makePatch(path,before,after,pre,post){
  const ops=lineOps(before,after),groups=[];
  for(let i=0;i<ops.length;i++)if(ops[i][0]!==" "){
    const lo=Math.max(0,i-3),hi=Math.min(ops.length,i+4),last=groups[groups.length-1];
    if(last&&lo<=last[1])last[1]=Math.max(last[1],hi);else groups.push([lo,hi]);
  }
  if(!groups.length)return "";
  const oldAt=[0],newAt=[0];for(const op of ops){oldAt.push(oldAt.at(-1)+(op[0]!=="+"?1:0));newAt.push(newAt.at(-1)+(op[0]!=="-"?1:0));}
  let text="diff --git a/"+path+" b/"+path+"\n";
  if(before==="")text+="new file mode 100644\n";
  text+="index "+(pre?pre.slice(0,7):"0000000")+".."+post.slice(0,7)+(before===""?"":" 100644")+"\n";
  text+="--- "+(before===""?"/dev/null":"a/"+path)+"\n+++ b/"+path+"\n";
  for(const [lo,hi]of groups){
    const oc=oldAt[hi]-oldAt[lo],nc=newAt[hi]-newAt[lo];
    text+="@@ -"+(oc?oldAt[lo]+1:oldAt[lo])+","+oc+" +"+(nc?newAt[lo]+1:newAt[lo])+","+nc+" @@\n";
    for(let k=lo;k<hi;k++)text+=ops[k][0]+ops[k][1]+"\n";
  }return text;
}
function applyPatch(before,patch,reverse=false){
  const source=before===""?[]:before.slice(0,-1).split("\n");
  const lines=patch.split("\n"),out=[];let pos=0,seen=0;
  for(let i=0;i<lines.length;i++){
    const m=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(lines[i]);if(!m)continue;
    seen++;const start=Number(m[reverse?3:1]),count=Number(m[reverse?4:2]),wanted=count?start-1:start;
    if(wanted<pos)throw new Error("overlap");out.push(...source.slice(pos,wanted));pos=wanted;
    let used=0,written=0;i++;
    while(i<lines.length&&!lines[i].startsWith("@@ ")&&!lines[i].startsWith("diff --git ")){
      const line=lines[i];if(line===""&&i===lines.length-1)break;
      const marker=reverse?(line[0]==="+"?"-":line[0]==="-"?"+":line[0]):line[0],body=line.slice(1);
      if(marker===" "||marker==="-"){if(source[pos]!==body)throw new Error("preimage line "+(pos+1));pos++;used++;}
      if(marker===" "||marker==="+"){out.push(body);written++;}
      if(marker!==" "&&marker!=="-"&&marker!=="+")throw new Error("bad marker");i++;
    }
    i--;if(used!==count||written!==Number(m[reverse?2:4]))throw new Error("hunk counts");
  }
  if(!seen)throw new Error("no hunks");out.push(...source.slice(pos));return out.length?out.join("\n")+"\n":"";
}