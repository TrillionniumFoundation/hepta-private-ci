"use strict";
function checkRouter(R,A){
    const need=(ok,msg)=>{if(!ok)throw Error(msg);};
    const buf=new DataView(new ArrayBuffer(4));
    function word(x){buf.setFloat32(0,x,true);return buf.getUint32(0,true);}
    const indices=n=>Array.from({length:n},(_,j)=>j);
    const u=2**-23;
    let state=0xbbe10549;
    const feature=()=>{
        state^=state<<13;state^=state>>>17;state^=state<<5;
        return ((state>>>0)%2047-1023)/512;
    };
    const blocks=indices(2).map(()=>indices(49).map(()=>indices(256).map(()=>word(feature()))));
    const result=R.fit(blocks);
    need(result.rank===49&&result.review.ok,"dense panel");
    const all=result.models.flatMap(m=>m.words);
    const routes=[];
    let worst=0n;
    for(let j=0;j<49;j++) {
        const h=blocks.flatMap(H=>H[j]);
        const direct=all.reduce((s,w,k)=>s+A.integerOfF32(w)*A.integerOfF32(h[k]),0n);
        const decision=R.decide(...result.models.map((m,i)=>R.partial(m,blocks[i][j])));
        need(decision.raw===direct&&decision.route===(j<13?"edited":"original"),"full-row join");
        const err=direct-(j<13?A.DUAL_UNIT:0n);
        if(err>worst)worst=err;
        if(-err>worst)worst=-err;
        routes.push(decision.route);
    }
    for(const [n,d,x] of [[1n,1n<<150n,0],[3n,1n<<150n,2],[(1n<<24n)+1n,1n<<24n,word(1)],
        [-(1n<<24n)-3n,1n<<24n,word(-1-2*u)],[1n,3n,word(1/3)]]){
        need(R.quantize(n,d)===x,"round rational");
    }
    function two(edit,protect) {
        return indices(2).map(i=>indices(49).map(j=>indices(256).map(k=>word(k===0?(j<13?edit:protect)[i]:0))));
    }
    const rankTwo=R.fit(two([1,2],[-1,3]));
    need(rankTwo.rank===2&&rankTwo.review.ok,"dependent compatible panel");
    const failures=[];
    function refused(tag,match,f){
        try {f();}catch(e){if(e instanceof RangeError&&e.message.includes(match)){failures.push({tag,reason:e.message});return;}throw e;}
        throw Error("unexpected acceptance: "+tag);
    }
    refused("contradictory prefixes","incompatible",()=>R.fit(two([1,1],[1,1])));
    refused("unrepresentable gate","overflow",()=>R.fit(two([1,2**-149],[1,0])));
    refused("repeated owner","bad scores",()=>R.decide({owner:0,n:0n},{owner:0,n:0n}));
    refused("out-of-range local","bad scores",()=>R.decide({owner:0,n:1n<<570n},{owner:1,n:0n}));
    // After the initial checks, add one analytic ill-conditioning case.
    // For t=3*2^-23 the normalized weights are ((1+t),-1)/t^2.
    // Changing the gain before storage permits an exactly representable direction.
    const t=3*u, near=two([1+t,1+2*t],[1,1+t]);
    const coeff=R.coefficients(near.map((H,i)=>R.gram(i,H)));
    const byGain=g=>{
        const scaled={v:coeff.v.map(x=>x*g),den:coeff.den};
        const local=near.map((H,i)=>R.local(i,H,scaled));
        const r=R.verify(local,near);
        return {gain:Number(g),ok:r.ok,min_edit:Number(r.editMin)/2**298,
            max_protected:Number(r.protectMax)/2**298,words:local.map(m=>m.words[0])};
    };
    const gainCases=[byGain(1n),byGain(9n)];
    need(!gainCases[0].ok&&gainCases[0].min_edit<0&&gainCases[0].max_protected<0&&
         gainCases[1].ok&&gainCases[1].min_edit===9&&gainCases[1].max_protected===0,"gain change");
    refused("finite but separation lost","failed exact separation",()=>R.fit(near));
    const fallback=[blocks,near,two([1,2**-149],[1,0])].map(B=>{
        const rat=R.rationalFit(B);
        return {rank:rat.rank,owner_bits:rat.models.map(m=>{
            const counts=[...m.num,m.den].map(v=>1+(v<0n?-v:v).toString(2).length);
            return {max_bits:Math.max(...counts),byte_sum:counts.reduce((s,b)=>s+Math.ceil(b/8),0)};
        }),exact_verified_scores:49};
    });
    refused("rational conflict","incompatible",()=>R.rationalFit(two([1,1],[1,1])));
    const zeroed=result.models.map(m=>({owner:m.owner,words:m.words.map(()=>0)}));
    need(!R.verify(zeroed,blocks).ok,"silent zero gate");
    return {schema:"pft.gate-check.v1",passed:true,scope:"Deterministic generated features, not Pythia activations. Two logical owners, no physical messages.",
        seed:"0xbbe10549",rank:result.rank,compatible_deficient_rank:rankTwo.rank,rows:49,dim:512,
        active:routes.filter(x=>x==="edited").length,protected:routes.filter(x=>x==="original").length,
        stored_bytes:4*all.length,score_terms:49*512,owner_gram_entries:49*50/2,
        min_edit:Number(result.review.editMin)/2**298,max_protected:Number(result.review.protectMax)/2**298,
        max_abs_error:Number(worst)/2**298,max_abs_error_numerator:String(worst),denominator_exponent:298,
        fallback,gainCases,failures,zeroed_gate_accepted:false,model_loads:0,neural_forward_calls:0,backward_calls:0};
}
if(typeof module!=="undefined"&&module.exports)module.exports=()=>checkRouter(require("./router.cjs"),require("./exact_head.cjs"));
