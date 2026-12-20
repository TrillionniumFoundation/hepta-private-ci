
function splitLines(text) {
    if (text !== "" && !text.endsWith("\n")) throw Error("only LF-terminated source supported");
    return text === "" ? [] : text.slice(0, -1).split("\n");
}
function unifiedTextPatch(path, before, after, preSha, postSha) {
    if (before === after) return {patch:"", added:0, removed:0, hunks:0};
    const a=splitLines(before), b=splitLines(after);
    let prefix=0;
    while(prefix<a.length && prefix<b.length && a[prefix]===b[prefix]) prefix++;
    let suffix=0;
    while(suffix<a.length-prefix && suffix<b.length-prefix && a[a.length-1-suffix]===b[b.length-1-suffix]) suffix++;
    const x=a.slice(prefix,a.length-suffix), y=b.slice(prefix,b.length-suffix);
    const cols=y.length+1;
    const dp=new Uint32Array((x.length+1)*cols);
    for(let i=x.length-1;i>=0;i--) for(let j=y.length-1;j>=0;j--)
        dp[i*cols+j]=x[i]===y[j] ? 1+dp[(i+1)*cols+j+1] : Math.max(dp[(i+1)*cols+j],dp[i*cols+j+1]);
    const ops=a.slice(0,prefix).map(line=>({kind:" ",line}));
    let i=0,j=0;
    while(i<x.length || j<y.length) {
        if(i<x.length && j<y.length && x[i]===y[j]) { ops.push({kind:" ",line:x[i++]}); j++; }
        else if(i<x.length && (j===y.length || dp[(i+1)*cols+j]>=dp[i*cols+j+1])) ops.push({kind:"-",line:x[i++]});
        else ops.push({kind:"+",line:y[j++]});
    }
    for(const line of a.slice(a.length-suffix)) ops.push({kind:" ",line});
    let oldBefore=0,newBefore=0;
    for(const op of ops) {
        op.oldBefore=oldBefore; op.newBefore=newBefore;
        if(op.kind!=="+") oldBefore++;
        if(op.kind!=="-") newBefore++;
    }
    const changes=ops.map((op,k)=>op.kind!==" "?k:-1).filter(k=>k>=0),ranges=[];
    for(const k of changes) {
        const lo=Math.max(0,k-3),hi=Math.min(ops.length,k+4),last=ranges[ranges.length-1];
        if(last && lo<=last[1]) last[1]=Math.max(last[1],hi);
        else ranges.push([lo,hi]);
    }
    let patch="diff --git a/"+path+" b/"+path+"\n";
    if(before==="") patch+="new file mode 100644\n";
    patch+="index "+(preSha||"0000000000000000000000000000000000000000")+".."+postSha+" 100644\n";
    patch+="--- "+(before===""?"/dev/null":"a/"+path)+"\n+++ b/"+path+"\n";
    for(const [lo,hi] of ranges) {
        const part=ops.slice(lo,hi),oldCount=part.filter(op=>op.kind!=="+").length,newCount=part.filter(op=>op.kind!=="-").length;
        patch+="@@ -"+(ops[lo].oldBefore+(oldCount>0?1:0))+","+oldCount+" +"+(ops[lo].newBefore+(newCount>0?1:0))+","+newCount+" @@\n";
        for(const op of part) patch+=op.kind+op.line+"\n";
    }
    return {patch,added:changes.filter(k=>ops[k].kind==="+").length,removed:changes.filter(k=>ops[k].kind==="-").length,hunks:ranges.length};
}
function replaySingleFile(before,patch,reverse=false) {
    const input=splitLines(before),lines=patch.split("\n"),output=[];
    let position=0,hunks=0,checks=0;
    for(let i=0;i<lines.length;i++) {
        const match=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(lines[i]);
        if(!match) continue;
        hunks++;
        const start=Number(match[reverse?3:1]),count=Number(match[reverse?4:2]),otherCount=Number(match[reverse?2:4]);
        const target=start-(count>0?1:0);
        if(target<position || target>input.length) throw Error("hunk range");
        output.push(...input.slice(position,target)); position=target;
        let consumed=0,produced=0;
        for(i++;i<lines.length && !lines[i].startsWith("@@ ");i++) {
            if(lines[i]==="" && i===lines.length-1) break;
            let kind=lines[i][0]; const value=lines[i].slice(1);
            if(![" ","+","-"].includes(kind)) throw Error("unexpected patch record");
            if(reverse && kind!==" ") kind=kind==="+"?"-":"+";
            if(kind!=="+") {
                if(input[position]!==value) throw Error("patch preimage mismatch at "+position);
                position++;consumed++;checks++;
            }
            if(kind!=="-") {output.push(value);produced++;}
        }
        i--;
        if(consumed!==count || produced!==otherCount) throw Error("hunk counts mismatch");
        checks+=2;
    }
    if(hunks===0 && before!=="") throw Error("no hunks");
    output.push(...input.slice(position));
    return {content:output.length?output.join("\n")+"\n":"",hunks,checks};
}
return {splitLines,unifiedTextPatch,replaySingleFile};
