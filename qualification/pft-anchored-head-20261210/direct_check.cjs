/* A paired, deterministic test of direct supervision from strings.
 * This is an intentionally small symbolic student, NOT a pretrained LM run.
 * The shift rule is used only to construct held-out test labels.
 */
"use strict";
function experiment(D) {
    const need=(ok,why)=>{ if(!ok) throw Error(why); };
    const alphabet="ABCDEFGHIJKLM#", K=alphabet.length;
    const edit=[["ABC","BCD"],["EFG","FGH"],["IJKL","JKLM"]];
    const protect=["ABCDE","BCDEF","CDEFG","EFGHI","GHIJK","HIJKL"];
    const held=["LJIF","LKJ","AEI","ILG","ABCABC","KEJA","FCBG","CCAF","EEJI","GIII","ABK","FJAK"];
    const shift=x=>Array.from(x,c=>alphabet[alphabet.indexOf(c)+1]).join("");
    const tasks=edit.map(([x,y])=>({mode:"edit",x,y})).concat(protect.map(x=>({mode:"copy",x,y:x})));
    const ctx=(a,prefix)=>({mode:a.mode,x:a.x,prefix});
    const current=c=>c.x[c.prefix.length]||"#";
    const baseline=c=>Array.from(alphabet,t=>t===current(c)?1n:0n);
    const panel=[];
    for(const a of tasks) for(let j=0;j<=a.y.length;j++) {
        const c=ctx(a,a.y.slice(0,j)), y=a.y[j]||"#", old=baseline(c);
        const update=old.map((_,i)=>a.mode==="edit"&&alphabet[i]===y&&current(c)!==y?2n:0n);
        panel.push({c,update});
    }
    const T=Array.from(alphabet,(_,i)=>panel.map(z=>z.update[i]));
    need(panel.length===49 && panel.filter(z=>z.c.mode==="edit").length===13,"panel");
    // Five frozen feature maps; the output labels are not passed to this function.
    function features(c,i,kind) {
        const key=kind==="whole"?[c.mode,c.x,c.prefix]:[c.mode,current(c)];
        const string=JSON.stringify(key);
        let state=(0x6a09e667^Math.imul(i+1,0x9e3779b9))>>>0;
        for(let j=0;j<string.length;j++) state=Math.imul(state^string.charCodeAt(j),16777619)>>>0;
        state|=1;
        return Array.from({length:256},()=>{
            state^=state<<13;state^=state>>>17;state^=state<<5;
            return BigInt((state>>>0)%257)-128n;
        });
    }
    function score(c,model,i,kind) {
        const correction=D.evaluate(model,features(c,i,kind));
        return {num:baseline(c).map((x,j)=>x*correction.den+correction.num[j]),den:correction.den};
    }
    function choose(g) {
        let w=0;
        for(let j=1;j<K;j++) if(g.num[j]>g.num[w]) w=j;
        return w;
    }
    const subsets=[];
    for(let mask=1;mask<32;mask++) {
        const sub=Array.from({length:5},(_,i)=>i).filter(i=>mask&(1<<i));
        if(sub.length>=3) subsets.push(sub);
    }
    need(subsets.length===16,"subset count");
    const reports=[];
    for(const kind of ["whole","factor"]) {
        const owners=Array.from({length:5},(_,i)=>{
            const columns=panel.map(z=>features(z.c,i,kind));
            const X=Array.from({length:256},(_,k)=>columns.map(h=>h[k]));
            const r=D.solve(X,T);
            return r;
        });
        const counts={subset_prefix_checks:0,protected_coordinate_checks:0,
                      complete_panel_paths:0,heldout_exact:0,heldout_unterminated:0,
                      heldout_subset_disagreements:0};
        let schedule=0;
        function rollout(a,isPanel) {
            let prefix="";
            for(let step=0;step<=a.x.length+2;step++) {
                const c=ctx(a,prefix), b=baseline(c);
                const scores=owners.map((r,i)=>score(c,r.model,i,kind));
                const decisions=[];
                for(const sub of subsets) {
                    const g=D.mean(sub.map(i=>scores[i]));
                    const w=choose(g);
                    decisions.push(w);
                    if(isPanel) {
                        counts.subset_prefix_checks++;
                        const expected=a.y[step]||"#";
                        need(alphabet[w]===expected,"argmax");
                        for(let k=0;k<K;k++) {
                            if(k!==w) need(g.num[w]-g.num[k]>=g.den,"margin");
                            if(a.mode==="copy") {
                                need(g.num[k]===b[k]*g.den,"protected coordinate");
                                counts.protected_coordinate_checks++;
                            }
                        }
                    }
                }
                if(!isPanel&&new Set(decisions).size>1) counts.heldout_subset_disagreements++;
                const token=alphabet[decisions[schedule++ % subsets.length]];
                if(token==="#") return {prefix,stopped:true};
                prefix+=token;
            }
            return {prefix,stopped:false};
        }
        for(const a of tasks) {
            const out=rollout(a,true);
            need(out.stopped&&out.prefix===a.y,"complete string including EOS");
            counts.complete_panel_paths++;
        }
        const heldOutputs=[];
        for(const x of held) {
            const out=rollout({x,mode:"edit"},false);
            if(!out.stopped) counts.heldout_unterminated++;
            if(out.stopped&&out.prefix===shift(x)) counts.heldout_exact++;
            heldOutputs.push({x,expected:shift(x),...out});
        }
        const diagnostics=owners.map(r=>({rank:r.rank,elimination_cells:r.cells,
            verified_terms:r.verifiedTerms,den_bits:r.model.den.toString(2).length,
            max_num_bits:Math.max(...r.model.num.flat().map(x=>(x<0n?-x:x).toString(2).length))}));
        reports.push({kind,counts,diagnostics,heldOutputs});
    }
    const controls=[];
    function reject(label,f) {
        try {f();} catch(e) {
            if(e instanceof RangeError&&String(e.message).includes("incompatible")) {controls.push(label);return;}
            throw e;
        }
        throw Error("expected rejection: "+label);
    }
    reject("same hidden, incompatible endpoints",()=>D.solve([[1n,1n]],[[1n,2n]]));
    reject("all zero, nonzero edit",()=>D.solve([[0n]],[[1n]]));
    const witness=D.solve([[0n,1n,2n],[2n,1n,0n]],[[4n,5n,6n]]).model;
    witness.num[0][0]+=1n;
    reject("tampered rational coefficient",()=>D.verify([[0n,1n,2n],[2n,1n,0n]],[[4n,5n,6n]],witness));
    const l=[[1n,0n]],r=[[0n,1n]], t=[[1n,1n]];
    reject("left alone insufficient",()=>D.solve(l,t));
    reject("right alone insufficient",()=>D.solve(r,t));
    const joint=D.solve(l.concat(r),t);
    need(joint.rank===2,"joint solution");
    return {schema:"pft.direct-string-synthesis.v1",fixture_passed:true,controls,
        joint_rank:joint.rank,agents:5,legal_subsets:subsets.length,modes:reports,
        edit_strings:3,protected_strings:6,held_out_strings:12,teacher_internal_reads:0,
        backward_steps:0,physical_messages:0,pretrained_models:0,
        scope:"Single-process symbolic students. Exact arithmetic on integers. Held-out quality reported without a pass threshold."};
}
if(typeof module!=="undefined"&&module.exports) module.exports=()=>experiment(require("./direct.cjs"));
