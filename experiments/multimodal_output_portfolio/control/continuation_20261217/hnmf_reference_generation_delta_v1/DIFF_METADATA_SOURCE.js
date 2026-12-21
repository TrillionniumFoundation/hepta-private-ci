function unifiedDiff(path, before, after) {
  if (!before.endsWith("\n") || !after.endsWith("\n")) throw Error("newline contract");
  const a=before.slice(0,-1).split("\n"), b=after.slice(0,-1).split("\n");
  const n=a.length,m=b.length,w=m+1,dp=new Uint16Array((n+1)*w);
  for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)dp[i*w+j]=a[i]===b[j]?1+dp[(i+1)*w+j+1]:Math.max(dp[(i+1)*w+j],dp[i*w+j+1]);
  const ops=[];let i=0,j=0;
  while(i<n||j<m){if(i<n&&j<m&&a[i]===b[j]){ops.push([" ",a[i]]);i++;j++;}else if(i<n&&(j===m||dp[(i+1)*w+j]>=dp[i*w+j+1]))ops.push(["-",a[i++]]);else ops.push(["+",b[j++]]);}
  const groups=[];for(let k=0;k<ops.length;k++)if(ops[k][0]!==" "){const lo=Math.max(0,k-3),hi=Math.min(ops.length,k+4);if(groups.length&&lo<=groups[groups.length-1][1])groups[groups.length-1][1]=hi;else groups.push([lo,hi]);}
  const oldPrefix=[0],newPrefix=[0];for(const [op]of ops){oldPrefix.push(oldPrefix.at(-1)+(op!=="+"?1:0));newPrefix.push(newPrefix.at(-1)+(op!=="-"?1:0));}
  const out=["diff --git a/"+path+" b/"+path,"--- a/"+path,"+++ b/"+path];
  for(const [lo,hi]of groups){out.push("@@ -"+(oldPrefix[lo]+1)+","+(oldPrefix[hi]-oldPrefix[lo])+" +"+(newPrefix[lo]+1)+","+(newPrefix[hi]-newPrefix[lo])+" @@");for(let k=lo;k<hi;k++)out.push(ops[k][0]+ops[k][1]);}
  return out.join("\n")+"\n";
}
function addedDiff(path, content) {
 if(!content.endsWith("\n"))throw Error("newline contract");
 const rows=content.slice(0,-1).split("\n");
 return ["diff --git a/"+path+" b/"+path,"new file mode 100644","--- /dev/null","+++ b/"+path,"@@ -0,0 +1,"+rows.length+" @@",...rows.map(x=>"+"+x)].join("\n")+"\n";
}
