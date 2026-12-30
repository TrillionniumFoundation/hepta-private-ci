"use strict";
// Read-only bridge over already published aggregate counts. No dialogue files required.
const M=require("./predictor_revision.cjs");
const {need,seq,integer,eq,digest}=M;
const sum=a=>a.reduce((s,x)=>s+x,0);
function connect(donor,counts){
    need(Array.isArray(counts)&&counts.length===96&&sum(counts)<=65536,"global-cap");
    const cells=seq(4,b=>M.counters(counts.slice(b*24,(b+1)*24)));
    const live=donor.map((v,i)=>v+sum(cells.map(w=>w[i])));
    const state={old:live,extra:counts.slice(),unknown:donor.slice(),mode:"forward"};
    need(eq(M.verify(state),cells),"live");
    return state;
}
function immutable(s){
    Object.freeze(s.prior);Object.freeze(s.donor);Object.freeze(s.state.old);
    Object.freeze(s.state.extra);Object.freeze(s.state.unknown);
    Object.freeze(s.state);Object.freeze(s.closed);
    return Object.freeze(s);
}
function freeze(domain,fields,counts,patch){
    const expected=M.input(patch,0).slice(5);
    need(Array.isArray(fields)&&fields.length===16&&seq(16,i=>Array.isArray(fields[i])&&
        fields[i].length===12&&seq(12,j=>Object.is(fields[i][j],expected[12*i+j])).every(Boolean)).every(Boolean),"donor");
    need(typeof domain==="string"&&domain.length>0,"domain");
    need(seq(8,c=>12+patch[2*c]+patch[2*c+1]).every(d=>d<=65548),"donor-cap");
    return immutable({domain,world:M.key,prior:fields.flatMap(r=>r.slice(0,2)),donor:patch.slice(),state:connect(patch,counts),closed:[]});
}
// Both anchors are supplied by the trusted caller. Hashing a proposal is not authorization.
function bound(snapshot,anchor,transaction){
    need(Object.isFrozen(snapshot)&&Object.isFrozen(snapshot.prior)&&Object.isFrozen(snapshot.donor)&&
        eq(snapshot.donor,snapshot.state.unknown)&&snapshot.donor!==snapshot.state.old,"immutable");
    need(snapshot.world===M.key&&snapshot.domain===anchor.domain&&digest(snapshot)===anchor.state,"snapshot");
    need(transaction.id===anchor.id&&digest(transaction.prefix)===anchor.prefix,"prefix");
    need(integer(transaction.id,2147483647)&&!snapshot.closed.includes(transaction.id),"replay");
}
function advance(snapshot,anchor,transaction){
    bound(snapshot,anchor,transaction);
    need(anchor.complete===true&&transaction.complete===true,"closure");
    need(sum(snapshot.state.extra)+M.events(transaction.prefix).length<=65536,"global-cap");
    const state=M.learn(snapshot.state,transaction.prefix);
    need(sum(state.extra)<=65536,"global-cap");
    return immutable({...snapshot,state,closed:snapshot.closed.concat(transaction.id)});
}
function proposal(snapshot,anchor,transaction){
    bound(snapshot,anchor,transaction);
    const t=transaction.prefix;
    const events=M.events(t);
    need(t.length&&t.at(-1)>=2,"not-S");
    const {c,past}=events.at(-1);
    const expected=packet(snapshot,c,past);
    // Compare the complete scalar payload, not just its 3-bit context tag.
    if(Object.hasOwn(transaction,"supplied")){
        const v=transaction.supplied;
        need(Array.isArray(v)&&v.length===20&&seq(20,i=>Object.is(v[i],expected[i])).every(Boolean),"payload");
    }
    return expected;
}
function packet(snapshot,c,past){
    const {state,prior,donor}=snapshot;
    need(Object.isFrozen(snapshot)&&Object.isFrozen(prior)&&Object.isFrozen(donor)&&eq(donor,state.unknown),"immutable");
    need(state.mode==="forward"&&sum(state.extra)<=65536,"source-mode");
    M.verify(state);M.bucket(past);need(integer(c,7),"context");
    const get=k=>[prior[k]+donor[k],prior[k]+prior[k+1]+donor[k]+donor[k+1]];
    const [a,d]=get(2*c),[f,g]=get(16+2*c);
    need(d===g&&d<=65548,"donor-cap");
    const rows=seq(4,b=>state.extra.slice(24*b+3*c,24*b+3*c+3)).flat();
    return [c>>2,c>>1&1,c&1,past,c,a,f,d,...rows];
}
function point(v){
    // Integer contract rederived for the frozen graph, not the Hepta interpreter.
    need(Array.isArray(v)&&v.length===20&&seq(20,i=>Number.isSafeInteger(v[i])).every(Boolean),"integral");
    const [u,e,q,past,c,a,f,d,...rows]=v;
    need([u,e,q].every(x=>integer(x,1))&&integer(c,7)&&4*u+2*e+q===c,"tag");
    need(f>=1&&a>=f&&a<d&&d>=12&&d<=65548,"ratio");
    const b=M.bucket(past);
    need(rows.every(x=>integer(x,65536))&&sum(rows)<=65536,"row-cap");
    const selected=rows.slice(3*b,3*b+3);
    const n=BigInt(sum(rows)),m=BigInt(sum(selected)),den=BigInt(d),D=den*(16n+n)*(24n+m);
    const out=[c,b,Number(D)];
    for(let h=0;h<2;h++){
        const s=BigInt(sum(rows.filter((_,i)=>i%3>h))),x=BigInt(sum(selected.slice(h+1)));
        const N=24n*(16n*BigInt(h?f:a)+den*s)+x*den*(16n+n);
        need(0n<N&&N<D&&D<=281698371637760n,"fraction");
        let r=N,z=0n;
        for(let width of [11n,11n,10n]){
            const t=r<<width;
            need(t<(1n<<63n),"i64");
            z=(z<<width)+t/D;r=t%D;
        }
        need(z===(N<<32n)/D&&r===(N<<32n)%D,"division");
        out.push(Number(N),Number(z));
    }
    return out;
}
// A zero Q32 floor is exact but cannot safely enter a logarithm as a probability.
const GRAPH="996002563f736d997bd9e5a1b52c4d0a711485662c546e402ba421a4d58116d9";
function scoreable(values){
    const out=point(values);
    return protect(out);
}
function protect(out){
    // Called only with seven values from a successful verified graph execution.
    need(Array.isArray(out)&&out.length===7&&integer(out[0],7)&&integer(out[1],3)&&
         integer(out[2],281698371637760)&&out[2]>0,"output");
    for(const i of [3,5]){
        need(integer(out[i],out[2]-1)&&out[i]>0&&integer(out[i+1],4294967295)&&
             (BigInt(out[i])<<32n)/BigInt(out[2])===BigInt(out[i+1]),"floor");
    }
    need(out[3]>=out[5]&&out[4]>=out[6],"order");
    return [Math.max(1,out[4]),Math.max(1,out[6])];
}
function read(snapshot,anchor,transaction,r){
    const v=proposal(snapshot,anchor,transaction);
    need(r?.status==="returned"&&r.program_sha256===GRAPH&&r.steps===212&&r.word_bits===64,"execution");
    need(eq(r.values,point(v)),"result");
    return protect(r.values);
}
module.exports={freeze,advance,proposal,packet,point,scoreable,protect,read,GRAPH};
