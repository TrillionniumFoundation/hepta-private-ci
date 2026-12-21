function textDiff(before,after,path){
 const split=s=>{const a=s.split("\n");if(a[a.length-1]==="")a.pop();return a;};
 const a=split(before),b=split(after),n=a.length,m=b.length,w=m+1;
 const dp=new Uint32Array((n+1)*w);
 for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)dp[i*w+j]=a[i]===b[j]?1+dp[(i+1)*w+j+1]:Math.max(dp[(i+1)*w+j],dp[i*w+j+1]);
 const ops=[];let i=0,j=0;
 while(i<n||j<m){if(i<n&&j<m&&a[i]===b[j]){ops.push({tag:" ",text:a[i],old:i+1,next:j+1});i++;j++;}else if(i<n&&(j===m||dp[(i+1)*w+j]>=dp[i*w+j+1])){ops.push({tag:"-",text:a[i],old:i+1,next:j+1});i++;}else{ops.push({tag:"+",text:b[j],old:i+1,next:j+1});j++;}}
 const spans=[];for(let k=0;k<ops.length;k++)if(ops[k].tag!==" "){const lo=Math.max(0,k-3),hi=Math.min(ops.length,k+4);if(spans.length&&lo<=spans[spans.length-1][1])spans[spans.length-1][1]=Math.max(hi,spans[spans.length-1][1]);else spans.push([lo,hi]);}
 const hunks=spans.map(([lo,hi],idx)=>{const part=ops.slice(lo,hi),ca=part.filter(x=>x.tag!=="+").length,cb=part.filter(x=>x.tag!=="-").length;return{id:idx+1,old_start:part[0].old,old_count:ca,new_start:part[0].next,new_count:cb,text:"@@ -"+part[0].old+","+ca+" +"+part[0].next+","+cb+" @@\n"+part.map(x=>x.tag+x.text).join("\n")+"\n"};});
 return{path,old_lines:n,new_lines:m,removed:ops.filter(x=>x.tag==="-").length,added:ops.filter(x=>x.tag==="+").length,all_non_whitespace_equal:before.replace(/\s+/g,"")===after.replace(/\s+/g,""),hunks,patch:"--- a/"+path+"\n+++ b/"+path+"\n"+hunks.map(x=>x.text).join("")};
}
