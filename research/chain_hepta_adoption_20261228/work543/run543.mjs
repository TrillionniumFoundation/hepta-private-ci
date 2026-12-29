import {readFileSync} from "node:fs"
import {join} from "node:path"
import {createHash} from "node:crypto"
import {review,controls} from "../work540/review540.mjs"

function compare(q) {
    function need(b,msg) {if(!b) throw Error(msg)}
    const sum=xs=>xs.reduce((a,b)=>a+b,0)
    const mean=xs=>sum(xs)/xs.length
    const range=n=>Array.from({length:n},(_,i)=>i)
    const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
    const data=r=>r.window_horizon_mse
    const train=q.training
    const selected=k=>train.filter(t=>t.kind===k).map(t=>data(t.selected_checkpoint.validation))
    const test=k=>[2993,2995].map(s=>data(q.test[k+"_"+s]))
    need(q.qualification_passed && train.length===4 && train.every(t=>t.checkpoints[0].step===0),"qualification")
    for(const type of ["mlp","hcsn"])
        need(eq(train.filter(t=>t.kind===type).map(t=>t.seed),[2993,2995]),"seed order")
    const cp=train.map(t=>data(t.checkpoints[0].validation))
    need(cp.length===4 && cp.every(v=>eq(v,cp[0])),"zero checkpoint")
    function panel(n,copy,small,large) {
        need([copy,...small,...large].every(m=>m.length===n*17 && m.every(r=>r.length===4 &&
            r.every(x=>Number.isFinite(x)&&x>=0&&x<=1))),"shape")
        return range(n*17).map(i=>({
            capture:Math.floor(i/17),motion:i%17?copy[i-1][0]:null,
            c:mean(copy[i]),m:mean(small.map(s=>mean(s[i]))),h:mean(large.map(s=>mean(s[i]))),
            bySeed:small.map(s=>mean(s[i]))
        }))
    }
    const val=panel(7,cp[0],selected("mlp"),selected("hcsn"))
    const hold=panel(6,data(q.test.copy_last),test("mlp"),test("hcsn"))
    const motions=rows=>rows.filter(r=>r.motion!==null).map(r=>r.motion).sort((a,b)=>a-b)
    const x=motions(val),y=motions(hold)
    need(x.length===112 && y.length===96,"motion coverage")
    const mac=762880,heavy=2193408
    function evaluate(rows,bound) {
        const use=r=>r.motion!==null && bound!==null && r.motion<=bound
        const chosen=rows.filter(use)
        const drift=rs=>sum(rs.filter(use).map(r=>r.c-r.m))/sum(rs.map(r=>r.m))
        const captures=range(rows.length/17).map(i=>drift(rows.filter(r=>r.capture===i)))
        const seed=range(2).map(i=>sum(chosen.map(r=>r.c-r.bySeed[i]))/sum(rows.map(r=>r.bySeed[i])))
        return {skip:chosen.length,denseMAC:(rows.length-chosen.length)*mac,relative:drift(rows),
                worstCapture:Math.max(...captures),worstSeed:Math.max(...seed)}
    }
    // Calibrate only against validation. All threshold values are from observed validation inputs.
    const budget=[0,0.005,0.01,0.02,0.05]
    const rules=[null,...new Set(x)].map(t=>({t,v:evaluate(val,t)}))
    const policies=budget.map(limit=>{
        const best=rules.filter(p=>p.v.relative<=limit && p.v.worstCapture<=limit && p.v.worstSeed<=limit).at(-1)
        return {limit,...best,test:evaluate(hold,best.t)}
    })
    const low=x[27]
    // Ex-post bounds. Each window uses exactly one of Copy, MLP, HCSN.
    const reference=sum(hold.map(r=>r.m))
    function frontier(rows) {
        const n=rows.length,w=n+1
        let a=new Float64Array(w*w).fill(Infinity)
        a[0]=0
        for(let i=0;i<n;i++) {
            const b=new Float64Array(w*w).fill(Infinity),r=rows[i]
            for(let c=0;c<=i;c++) for(let h=0;c+h<=i;h++) {
                const index=c*w+h,v=a[index]
                b[index]=Math.min(b[index],v+r.m)
                b[index+w]=Math.min(b[index+w],v+r.c)
                b[index+1]=Math.min(b[index+1],v+r.h)
            }
            a=b
        }
        return a
    }
    const n=hold.length,w=n+1,dp=frontier(hold)
    // An independent complete enumeration on the first eight windows.
    const sub=hold.slice(0,8),small=frontier(sub),check=new Float64Array(81).fill(Infinity)
    function visit(i,c,h,s) {
        if(i===8) {check[c*9+h]=Math.min(check[c*9+h],s);return}
        visit(i+1,c+1,h,s+sub[i].c)
        visit(i+1,c,h+1,s+sub[i].h)
        visit(i+1,c,h,s+sub[i].m)
    }
    visit(0,0,0,0)
    need(check.every((v,i)=>v===small[i]),"exhaustive agreement")
    let ds=hold.map(r=>r.c-r.m).sort((a,b)=>a-b)
    for(let i=0;i<=n;i++)need(Math.abs(dp[i*w]-reference-sum(ds.slice(0,i)))<1e-13,"two-arm projection")
    const oracle=budget.map(limit=>{
        let best=null,copyOnly=0
        for(let c=0;c<=n;c++) for(let h=0;c+h<=n;h++) {
            const loss=dp[c*w+h],cost=(n-c-h)*mac+h*heavy
            if(loss<=reference*(1+limit)) {
                if(h===0)copyOnly=Math.max(copyOnly,c)
                if(best===null||cost<best.cost||(cost===best.cost&&loss<best.loss))
                    best={copy:c,hcsn:h,mlp:n-c-h,cost,loss}
            }
        }
        need(best!==null,"feasibility")
        return {limit,maxCopyWithMLPOnly:copyOnly,...best,fractionSaved:1-best.cost/(mac*n),
                relative:best.loss/reference-1}
    })
    return {scope:"retrospective, mean of paired MSE, no deployment or latency claim",
        validationMotions:x.length,testMotions:y.length,minTest:y[0],lowerQuartile:low,
        baselineMAC:mac*n,baselineMSE:reference/n,minCopyPenalty:ds[0],maxCopyPenalty:ds.at(-1),
        lowMotion:{v:evaluate(val,low),test:evaluate(hold,low)},policies,oracle,enumerated:3**8,
        terminalPairs:(n+1)*(n+2)/2}
}

const root=join(process.argv[2],"research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/")
const pins=JSON.parse(readFileSync(new URL("../work540/sources540.json",import.meta.url)))
const read=name=>{
    const b=readFileSync(join(root,name))
    const [id,length]=pins[name]
    const git=createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")
    if (b.length!==length || id!==git) throw new Error("Git object "+name)
    return b.toString("utf8")
}
review(read)
controls(read)
const out=compare(JSON.parse(read("results/QUALIFICATION.json")))
console.log(JSON.stringify(out,null,2))
