/* A bounded oracle suite for exact_head.cjs. Plain ECMAScript BigInt, no I/O.
 * In Node: node -e "console.log(JSON.stringify(require('./check.cjs')(),null,2))"
 * Inputs are arithmetic fixtures plus the separately identified saved aggregate.
 */
"use strict";
function check(A) {
    const demand=(s,m)=>{if(!s)throw Error(m);};
    const counts={oracle_cases:0, rounded_overflow_cases:0, midpoint_ties:0,
        rejected_invalid_inputs:0, exact_fixture_terms:0, partial_payload_bytes_simulated:0};
    const bits=(x)=>{const b=new DataView(new ArrayBuffer(4));b.setFloat32(0,x,true);return b.getUint32(0,true);};
    const number=(w)=>{const b=new DataView(new ArrayBuffer(4));b.setUint32(0,w,true);return b.getFloat32(0,true);};
    const unit=1n<<298n, halfQuantum=1n<<148n;
    // Independent reference decoder: read the IEEE value as binary64 via DataView.
    // Multiplication by 2^149 is exact for any finite binary32 and fits binary64.
    const ref=(w)=>BigInt(number(w)*2**149)<<149n;
    const mag=x=>x<0n?-x:x;
    const oracle=(raw)=>{
        const v=mag(raw), s=raw<0n?0x80000000:0;
        let lo=0, hi=0x7f7fffff;
        while(lo<hi){
            const mid=lo+Math.ceil((hi-lo)/2);
            if(ref(mid)<=v)lo=mid;else hi=mid-1;
        }
        const lower=ref(lo), upper=lo===0x7f7fffff ? (1n<<426n) : ref(lo+1);
        if(v-lower===upper-v) counts.midpoint_ties++;
        const up=(v-lower>upper-v)||(v-lower===upper-v && lo%2===1);
        if(up && lo===0x7f7fffff) return null;
        return s+lo+Number(up);
    };
    const compare=(x)=>{
        const expected=oracle(x);
        let actual=null, error=null;
        try {actual=A.nearestF32(x);} catch(e){error=e;}
        if(expected===null){
            demand(error && error.message==="rounding would overflow binary32","overflow refused");
            counts.rounded_overflow_cases++;
        } else demand(!error && expected===actual,"nearest oracle mismatch: "+x);
        counts.oracle_cases++;
    };
    // Include both signs, zero, the normal/subnormal transition, every binade,
    // the largest finite value, overflow boundary and exact halfway neighbours.
    const lowerWords=new Set([0,1,2,0x007ffffe,0x007fffff,0x00800000,0x7f7ffffe,0x7f7fffff]);
    for(let e=1;e<=254;e++) {
        lowerWords.add(e*0x800000);lowerWords.add(e*0x800000+1);
        lowerWords.add(e*0x800000+0x7fffff);
    }
    for(const w of lowerWords) {
        const x=ref(w), y=w===0x7f7fffff?(1n<<426n):ref(w+1);
        demand(A.f32AtScale298(w)===x && A.f32AtScale298(w+0x80000000)===-x,
               "word decoder versus independent decoder");
        for(const sign of [1n,-1n]) {
            compare(sign*x);
            for(const delta of [-1n,0n,1n])compare(sign*((x+y)/2n+delta));
        }
    }
    let state=0x37bd52f1;
    const random=()=>{state^=state<<13;state^=state>>>17;state^=state<<5;return state>>>0;};
    for(let j=0;j<2048;j++) {
        const w=random()%0x7f7fffff, x=ref(w), y=ref(w+1);
        const v=x+((y-x)*BigInt(random())>>32n);
        compare((random()&1)?v:-v);
    }
    function rejected(f) {
        let t=false; try{f();}catch(e){t=e instanceof RangeError;} demand(t,"invalid fixture accepted");
        counts.rejected_invalid_inputs++;
    }
    for(const w of [-1,1.25,0x100000000,0x7f800000,0xff800000,0x7fc00000])
        rejected(()=>A.integerOfF32(w));
    const M=((1n<<24n)-1n)<<253n, cap=512n*M*M;
    for(const part of [0n,1n,-1n,cap,-cap]) {
        const b=A.encodePartial(part); demand(b.length===71&&A.decodePartial(b)===part,"integer wire codec");
    }
    rejected(()=>A.encodePartial(cap+1n));
    rejected(()=>A.decodePartial(new Uint8Array(70)));
    rejected(()=>A.decodePartial(new Uint8Array(71).fill(127)));
    const left={owner:0,numerator:0n}, right={owner:1,numerator:0n};
    rejected(()=>A.anchoredOutput(0,left,left,"linear"));
    rejected(()=>A.anchoredOutput(0,right,left,"linear"));
    rejected(()=>A.anchoredOutput(0,left,right,"unspecified"));
    rejected(()=>A.ownerDot(1,[],[],[]));
    demand(A.anchoredOutput(0x80000000,left,right,"linear")===0x80000000,"negative zero bit copy");
    const row=(v=0)=>new Uint32Array(512).fill(v);
    function apply(base,old,next,h,mode){
        const result=A.joinedBlock([base],[old],[next],h,mode);
        counts.exact_fixture_terms+=result.exactTerms;
        counts.partial_payload_bytes_simulated+=result.partialPayloadBytes;
        return result.words[0];
    }
    const pos=row(0x7f7fffff), neg=row(0xff7fffff);
    const extremes=pos.slice();extremes.fill(0xff7fffff,256);
    const a=A.ownerDot(0,neg.slice(0,256),pos.slice(0,256),pos.slice(0,256));
    const b=A.ownerDot(1,neg.slice(256),pos.slice(256),extremes.slice(256));
    counts.exact_fixture_terms+=512;
    demand(a.numerator===cap && b.numerator===-cap,"local extreme attained");
    demand(apply(bits(1078),neg,pos,extremes,"linear")===bits(1078),"extreme cancellation");
    const one=row(bits(1)), zero=row(), next=row();
    next[0]=bits(2**24);next[1]=bits(1);next[2]=bits(-(2**24));next[3]=bits(-1);
    const sequentialF32=(words)=>words.reduce((agg,x)=>Math.fround(agg+number(x)),0);
    const nativeExample=sequentialF32(next);
    demand(nativeExample===-1&&apply(bits(0),zero,next,one,"linear")===bits(0),"rounded sum counterexample");
    const rNumer=18958680061n, rDen=4503599627370496n;
    const R=(rNumer*unit)/rDen;
    demand(R*rDen===rNumer*unit,"aggregate dyadic identity");
    demand(2n*rNumer*10000n<rDen && rNumer*131072n<rDen,"original tolerance and dead zone");
    const samples=[0,0x80000000,bits(1),bits(-1),bits(128),bits(-128),bits(1078),bits(-1078)];
    const examples=[];
    for(const w of samples)for(const sign of [-1n,1n]){
        const l={owner:0,numerator:sign*R};
        const linear=A.anchoredOutput(w,l,right,"linear"), dead=A.anchoredOutput(w,l,right,"deadzone_2^-17");
        demand(dead===w && mag(ref(linear)-ref(w))<=2n*R,"aggregate bound fixture");
        examples.push({base_word:w,sign:Number(sign),linear_word:linear,deadzone_word:dead});
    }
    const sparse=row();sparse[0]=bits(2**-17);
    demand(apply(bits(0),zero,sparse,one,"deadzone_2^-17")===0,"dead zone endpoint");
    sparse[0]++;
    demand(apply(bits(0),zero,sparse,one,"deadzone_2^-17")===sparse[0],"first value above dead zone");
    const tiny=row();tiny[0]=1;
    const factor=row();factor[0]=bits(0.5);
    demand(apply(bits(0),zero,tiny,factor,"linear")===0,"subnormal tie to even");
    factor[0]=bits(1.5);
    demand(apply(bits(0),zero,tiny,factor,"linear")===2,"subnormal odd tie");
    const c1=A.anchoredOutput(bits(0),{owner:0,numerator:unit},right,"linear");
    const c2=A.anchoredOutput(bits(2**24),{owner:0,numerator:unit},right,"linear");
    demand(number(c1)===1 && number(c2)===2**24,"absolute logit offset counterexample");
    return {schema:"pft.anchored-head-arithmetic-fixtures.v1",passed:true,counts,
        original_saved_bound:{numerator:String(rNumer),denominator:String(rDen),
            two_R_strictly_below_1e_4:true,R_strictly_below_two_to_minus_17:true},
        demonstrated_sequential_float32_sum_of_zero_exact_sum:nativeExample,
        extreme_local_integer_bits:cap.toString(2).length,examples,
        new_models:0,new_model_forwards:0,new_qr_or_svd:0,new_bp:0,physical_transmissions:0,
        scope:"Arithmetic fixtures only. The saved maximum is an input, not a replay of the original 36x36 arrays."};
}
if (typeof module!=="undefined"&&module.exports) module.exports=()=>check(require("./exact_head.cjs"));
