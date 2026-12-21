function unified(oldText,newText,path){
 if(!oldText.endsWith("\n")||!newText.endsWith("\n"))throw Error("LF inputs");
 const a=oldText.slice(0,-1).split("\n"),b=newText.slice(0,-1).split("\n");
 const m=a.length,n=b.length,D=Array.from({length:m+1},()=>new Uint32Array(n+1));
 for(let i=m-1;i>=0;i--)for(let j=n-1;j>=0;j--)D[i][j]=a[i]===b[j]?D[i+1][j+1]+1:Math.max(D[i+1][j],D[i][j+1]);
 const ops=[];let i=0,j=0;
 while(i<m||j<n){if(i<m&&j<n&&a[i]===b[j]){ops.push([" ",a[i]]);i++;j++;}
 else if(j<n&&(i===m||D[i][j+1]>=D[i+1][j])){ops.push(["+",b[j++]]);}
 else ops.push(["-",a[i++]]);}
 const ranges=[];
 for(let q=0;q<ops.length;q++)if(ops[q][0]!==" "){
  const l=Math.max(0,q-3),r=Math.min(ops.length,q+4);
  if(ranges.length&&l<=ranges[ranges.length-1][1])ranges[ranges.length-1][1]=r;else ranges.push([l,r]);
 }
 let text="diff --git a/"+path+" b/"+path+"\n--- a/"+path+"\n+++ b/"+path+"\n";
 let plus=0,minus=0;
 for(const [l,r]of ranges){
  let ao=1,bo=1,ac=0,bc=0;
  for(let q=0;q<l;q++){if(ops[q][0]!=="+")ao++;if(ops[q][0]!=="-")bo++;}
  for(let q=l;q<r;q++){if(ops[q][0]!=="+")ac++;if(ops[q][0]!=="-")bc++;if(ops[q][0]==="+")plus++;if(ops[q][0]==="-")minus++;}
  text+="@@ -"+ao+","+ac+" +"+bo+","+bc+" @@\n";
  for(let q=l;q<r;q++)text+=ops[q][0]+ops[q][1]+"\n";
 }
 return {text,hunks:ranges.length,added:plus,deleted:minus};
}
function applyOne(oldText,patch,reverse=false){
 const old=oldText.slice(0,-1).split("\n"),p=patch.split("\n"),out=[];let pos=0,k=3,hunks=0,added=0,deleted=0;
 while(k<p.length&&p[k]!==""){
  const h=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(p[k++]);if(!h)throw Error("hunk header");
  const oldStart=Number(h[reverse?3:1])-1,oldCount=Number(h[reverse?4:2]),newCount=Number(h[reverse?2:4]);
  if(oldStart<pos)throw Error("overlap");out.push(...old.slice(pos,oldStart));pos=oldStart;
  let a=0,b=0;
  while(k<p.length&&!p[k].startsWith("@@ ")&&p[k]!==""){
   const line=p[k++],sign=reverse?(line[0]==="+"?"-":line[0]==="-"?"+":line[0]):line[0],v=line.slice(1);
   if(![" ","+","-"].includes(sign))throw Error("line kind");
   if(sign!=="+"){if(old[pos++]!==v)throw Error("context mismatch");a++;}
   if(sign!=="-"){out.push(v);b++;}
   if(sign==="+")added++;if(sign==="-")deleted++;
  }
  if(a!==oldCount||b!==newCount)throw Error("hunk counts");hunks++;
 }
 out.push(...old.slice(pos));return {text:out.join("\n")+"\n",hunks,added,deleted};
}