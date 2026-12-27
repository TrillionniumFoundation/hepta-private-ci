"use strict";
// Independent integer check of all soft margins and continuous upper bounds.
function parse(raw) {
    return JSON.parse(raw.replace(/-?\d+(?=\s*[,}\]])/g,x=>'"'+x+'"'),
        (_,v)=>typeof v==="string" && /^-?\d+$/.test(v)?BigInt(v):v);
}
const W=(1n<<24n)-1n, M=10n**12n, U=3125n<<36n;
const minimum=a=>a.reduce((x,y)=>x<y?x:y);
const maximum=a=>a.reduce((x,y)=>x>y?x:y);
const sum=a=>a.reduce((x,y)=>x+y,0n);
function check(ok) { if(!ok) throw Error("integer mismatch"); }
function verify(rows,reported) {
    let total=0,maxGap=0n,inconclusive=0;
    for(const [key,program] of Object.entries(reported)) {
        const [scope,price,feature]=key.split("/");
        const names=Object.keys(rows).filter(k=>scope==="all"||!k.includes("side")).sort();
        check(String(names)===String(program.hard.keys));
        const byte=price==="free"?0n:U/100000n;
        for(const mode of ["sample","average"]) {
            const item=program[mode], alpha=item.pressure;
            check(sum(alpha)===M && minimum(alpha)>=0n && names.length===alpha.length);
            let all=[],tangent=0n,extra=0n;
            const penalty=Array.from({length:8},()=>Array(4).fill(0n));
            const X=item.weights;
            check(X.length===8&&X.every(w=>w.length===4&&sum(w)===W&&minimum(w)>=0n));
            for(const [s,name] of names.entries()) {
                const r=rows[name], budget=r.joint+(price==="carry"?504n:0n)*r.panels;
                const limit=minimum(r.points.map((v,i)=>3125n*v+
                    (price==="matched"?0n:byte*(r.standalone[i]-budget))));
                const base=limit*W*W;
                let single=0n,blend=0n;
                for(let c=0;c<8;c++){
                    const g=r.grams[feature][c];
                    for(let i=0;i<4;i++) {
                        const mass=X[c][i];
                        single+=W*mass*g[i][i];
                        if(mode==="sample") penalty[c][i]+=alpha[s]*W*W*g[i][i];
                        for(let j=0;j<4;j++) {
                            blend+=mass*X[c][j]*g[i][j];
                            if(mode==="average") penalty[c][j]+=alpha[s]*2n*W*mass*g[i][j];
                        }
                    }
                }
                check(0n<=blend&&blend<=single&&item.dividends[s]===3125n*(single-blend));
                const loss=mode==="average"?blend:single;
                const gain=base-3125n*loss;
                check(gain===item.margins[s]);
                tangent+=alpha[s]*gain;
                extra+=alpha[s]*3125n*loss*(mode==="average"?2n:1n);
                all.push(gain);
            }
            const best=tangent+extra-3125n*sum(penalty.map(minimum));
            check(item.lower===minimum(all)&&item.upper===best);
            check(best>=M*item.lower);
            if(item.lower<=0n&&best>0n) inconclusive++;
            maxGap=maximum([maxGap,best-M*item.lower]);
            total++;
        }
    }
    check(total===144);
    return {total,inconclusive,largestGapNumerator:String(maxGap),denominator:String(U*W*W*M)};
}
if(typeof module!=="undefined" && require.main===module) {
    const read=name=>parse(require("node:fs").readFileSync(__dirname+"/"+name,"utf8"));
    console.log(JSON.stringify(verify(read("audit.json").rows,read("results.json").reports)));
}
