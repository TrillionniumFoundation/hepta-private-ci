/* Coded supervision, deterministic redundancy study. No confidentiality claim.
 * Each source reads its own annotated examples; each peer only needs its coded
 * row targets, agreed input features and common baseline. All roles simulated.
 */
"use strict";
function codedExperiment(D) {
    const need=(ok,s)=>{if(!ok) throw Error(s);};
    const letters="ABCDEFGHIJKLM#", K=letters.length, p=257, ids=[1,2,3,4,5,6,7];
    const reduce=a=>((a%p)+p)%p;
    const inv=a=>{ for(let j=1;j<p;j++) if(reduce(j*a)===1) return j; throw Error("no inverse"); };
    const indices=n=>Array.from({length:n},(_,j)=>j);
    const nchoose=(v,k)=>k===0?[[]]:v.flatMap((x,i)=>nchoose(v.slice(i+1),k-1).map(a=>[x,...a]));
    const triples=nchoose(ids,3), groups=nchoose(ids,5);
    const contexts=["edit:A","edit:B","edit:C","edit:E","edit:F","edit:G","edit:I","edit:J",
        "edit:K","edit:L","edit:#",...Array.from("ABCDEFGHIJKL#",a=>"copy:"+a)];
    const address=(mode,x,k)=>mode+":"+(x[k]||"#");
    const sources=[["ABC","BCD"],["EFG","FGH"],["IJKL","JKLM"]];
    const copies=["ABCDE","BCDEF","CDEFG","EFGHI","GHIJK","HIJKL"];
    const held=["LJIF","LKJ","AEI","ILG","ABCABC","KEJA","FCBG","CCAF","EEJI","GIII","ABK","FJAK"];
    const word2=(mode,x,target)=>({mode,x,target});
    const charShift=x=>Array.from(x,c=>letters[letters.indexOf(c)+1]).join("");
    const corpus=[...sources.map(([x,y])=>word2("edit",x,y)),...copies.map(x=>word2("copy",x,x)),
        ...held.map(x=>word2("edit",x,charShift(x)))];
    // Public, deterministic nonconstant coefficients, not secret randomness.
    function sourceFrames(pair,sourceId) {
        const [x,y]=pair;
        need(x.length===y.length&&new Set(x).size===x.length,"fixture shard schema");
        let state=1234567+sourceId*6151;
        const coefficient=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state%p;};
        const coefficients=contexts.map(c=>Array.from(letters,token=>{
            const k=c.startsWith("edit:")?x.indexOf(c.slice(5)):-1;
            const constant=k>=0&&y[k]===token&&x[k]!==token?2:0;
            return [constant,coefficient(),coefficient()];
        }));
        return ids.map(a=>coefficients.map(row=>row.map(([v,b,c])=>reduce(v+b*a+c*a*a))));
    }
    need(new Set(sources.flatMap(([x])=>[...x])).size===10,"disjoint source support");
    const deliveries=sources.map(sourceFrames);
    function features(a,key) {
        let s=0x7f4a7c15^Math.imul(a,0x9e3779b9);
        for(const c of key) s=Math.imul(s^c.charCodeAt(0),16777619);
        return indices(48).map(()=>{s^=s<<13;s^=s>>>17;s^=s<<5;return BigInt((s>>>0)%31)-15n;});
    }
    function fitPeer(a,frames) {
        const X=contexts.map(c=>features(a,c));
        const target=indices(K).map(i=>contexts.map((_,j)=>BigInt(reduce(frames.reduce((v,F)=>v+F[j][i],0)))));
        const r=D.solve(indices(48).map(k=>X.map(x=>x[k])),target);
        need(r.rank===contexts.length,"peer rank");
        return r;
    }
    const peers=ids.map(a=>fitPeer(a,deliveries.map(frame=>frame[a-1])));
    function observe(a,c) {
        const z=D.evaluate(peers[a-1].model,features(a,c));
        return z.num.map(u=>{
            need(u%z.den===0n,"nonintegral reply");
            const v=u/z.den; need(0n<=v&&v<257n,"out of range");
            return Number(v);
        });
    }
    function basis(x,at) {
        return x.map(i=>x.reduce((v,k)=>k===i?v:reduce(v*(at-k)*inv(i-k)),1));
    }
    const combiner=new Map();
    for(const sub of triples) {
        combiner.set(sub.join(","),[0,...ids].map(at=>basis(sub,at)));
    }
    function combine(replies,sub,at) {
        const b=combiner.get(sub.join(","))[at];
        return indices(K).map(i=>reduce(sub.reduce((v,a,j)=>v+b[j]*replies[a][i],0)));
    }
    const same=(x,y)=>x.every((v,i)=>v===y[i]);
    const decoders=groups.map(group=>({group,ts:nchoose(group,3)}));
    function recover(replies,profile) {
        need(new Set(profile.group).size===5,"distinct peers required");
        for(const sub of profile.ts) {
            let ok=3;
            for(const a of profile.group) if(!sub.includes(a)&&same(replies[a],combine(replies,sub,a))) ok++;
            if(ok>=4) return combine(replies,sub,0);
        }
        throw Error("not enough consistent rows");
    }
    const checks={all_triples:0,all_error_locations:0,protected_scores:0,
        dynamic_steps:0,edit_exact:0,copy_exact:0,held_exact:0,wrong_single_peer:0};
    const cache=new Map();
    function allReplies(c) {
        if(!cache.has(c)) cache.set(c,[null,...ids.map(a=>observe(a,c))]);
        return cache.get(c);
    }
    function corrupt(responses,bad,z) {
        const copy=responses.slice();
        copy[bad]=copy[bad].map((v,i)=>reduce(v+1+((i+z+bad)%255)));
        return copy;
    }
    const firstRef=new Map();
    for(const task of corpus) {
        let out="", stopped=false;
        for(let k=0;k<=task.x.length;k++) {
            const c=address(task.mode,task.x,out.length), target=task.target[k]||"#";
            const base=Array.from(letters,t=>Number(t===c.slice(5)));
            const expected=base.map((v,i)=>target===letters[i]&&v!==1?2:0);
            const replies=allReplies(c);
            if(!firstRef.has(c)) {
                firstRef.set(c,expected);
                for(const a of ids) if(!same(replies[a],expected)) checks.wrong_single_peer++;
                for(const sub of triples) {
                    need(same(combine(replies,sub,0),expected),"three distinct participants");
                    checks.all_triples++;
                }
                for(const profile of decoders) for(const bad of profile.group) {
                    const g=recover(corrupt(replies,bad,k),profile);
                    need(same(g,expected),"two erasures + one erroneous peer");
                    checks.all_error_locations++;
                }
            } else need(same(firstRef.get(c),expected),"conflicting supervision");
            const profile=decoders[checks.dynamic_steps%decoders.length];
            const bad=profile.group[(checks.dynamic_steps*3)%5];
            const decoded=recover(corrupt(replies,bad,checks.dynamic_steps),profile);
            const logits=base.map((v,i)=>v+(decoded[i]>128?decoded[i]-257:decoded[i]));
            if(task.mode==="copy") {
                need(same(logits,base),"copy regression");
                checks.protected_scores+=K;
            }
            const w=logits.indexOf(Math.max(...logits));
            need(logits.every((v,i)=>i===w||logits[w]-v>=1),"greedy margin");
            checks.dynamic_steps++;
            if(letters[w]==="#"){stopped=true;break;}
            out+=letters[w];
        }
        need(stopped&&out===task.target,"end to end");
        checks[task.mode==="copy"?"copy_exact":sources.some(([x])=>task.x===x)?"edit_exact":"held_exact"]++;
    }
    need(cache.size===24&&checks.wrong_single_peer===168,"coded outputs differ from plain targets");
    // Exact ambiguity with only four replies and one error. Two quadratics agree
    // on peers 1 and 2. Either can explain the received vector with one error.
    const q1=a=>0, q2=a=>reduce((a-1)*(a-2));
    const received=[0,0,q1(3),q2(4)];
    need([q1,q2].every(f=>received.filter((v,j)=>v!==f(j+1)).length===1)&&q1(0)!==q2(0),"threshold");
    return {schema:"pft.coded-string-synthesis.v1",passed:true,field:p,degree:2,source_shards:3,
        peers:7,feature_dimensions:48,active_context_classes:cache.size,readout_classes:K,
        local_ranks:peers.map(r=>r.rank),verified_integer_terms:peers.reduce((s,r)=>s+r.verifiedTerms,0),
        checks,threshold_counterexample:{received,possible_constants:[q1(0),q2(0)]},
        logical_source_symbols:sources.length*ids.length*contexts.length*K,
        logical_query_reply_symbols:checks.dynamic_steps*5*K,
        physical_network_calls:0,teacher_internal_reads:0,backward_steps:0,pretrained_models:0,
        scope:"Deterministic local simulation. No claim of privacy, real networking or LM quality. Counts exclude diagnostic sweeps from logical traffic."};
}
if(typeof module!=="undefined"&&module.exports) module.exports=()=>codedExperiment(require("./direct.cjs"));
