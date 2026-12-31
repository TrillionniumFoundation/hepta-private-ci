"use strict";
// Source identities only. No imports or execution of the audited package.
const prefix="research/ndu_portfolio_continuation_20261229/";
const pinned="c19140a03ab66360d84b4339029da7736c035327c20868e15cfa7c2f1b752624";
function check(k,label){if(!k)throw Error(label)}
function verify(index,read,hash,bytes){
    check(hash(index,"sha256")===pinned,"index");
    const rows=index.trimEnd().split("\n").slice(1);
    const seen=new Map(),aliases=new Set(),json=new Map(),linked=new Set();
    let size=0,lines=0;
    for(const line of rows){
        const [path,blob,sha256,b,n]=line.split("\t");
        check(path.startsWith(prefix)&&!path.includes(".."),"prefix");
        const key=path.slice(prefix.length);
        check(!seen.has(key),"duplicate");
        const raw=read(path);
        check(bytes(raw)===+b&&raw.split("\n").length-Number(raw.endsWith("\n"))===+n,key);
        check(hash(raw,"sha256")===sha256&&hash("blob "+b+"\0"+raw,"sha1")===blob,key);
        if(path.endsWith(".json"))json.set(key,JSON.parse(raw));
        seen.set(key,{blob,sha256,bytes:+b,lines:+n});
        aliases.add(blob);size+=+b;lines+=+n;
    }
    const J="joint_mass_sensitivity_v1/";
    const P="physical_kernel_transfer_theory_v1/";
    const B="source_drafts_v1/exact_finite_belief_qualification_v2/";
    const A="theory_drafts_v1/belief_mass_adjoint_v2/";
    const C="theory_drafts_v1/ctmc_uniformization_transfer_v1/";
    const S="theory_drafts_v1/exact_semigroup_rare_moments_v1/";
    check([J,P,B,A,C,S].every((g,i)=>[...seen.keys()].filter(k=>k.startsWith(g)).length===
        [29,7,43,7,3,3][i]),"scope");
    const named=(g,key)=>json.get(g+key);
    function bind(g,row,path=row.relative_path||row.path){
        const key=g+path,v=seen.get(key);
        check(v&&row.sha256===v.sha256&&row.bytes===v.bytes&&
             (row.blob||row.git_blob_sha1)===v.blob&&
             (row.lines===undefined||row.lines===v.lines)&&!linked.has(key),"link "+key);
        linked.add(key);
    }
    const refs=[J+"ROOT_INDEPENDENT_SOURCE_REVIEW_V2.json",
        P+"ROOT_INDEPENDENT_MATHEMATICAL_REVIEW_V1.json",
        B+"reviews/ROOT_QUALIFICATION_DELTA_REVIEW_V2.json",
        A+"DELTA_REVIEW_V2.json", C+"reviews/INDEPENDENT_MATH_REVIEW_V1.json",
        S+"ROOT_INDEPENDENT_MATH_REVIEW_V1.json"];
    const [j,p,b,a,c,s]=refs.map(k=>json.get(k));
    const checks=[j,p,b,a,c,s].map((v,i)=>{
        const amount=[30,20,24,10,32,15][i];
        check(v.status.startsWith("PASS_")&&v.checks.length===amount&&
            v.checks.every(k=>(k.status||k.result).startsWith("PASS")),refs[i]);
        check(Object.values(v.execution||v.current_actual).every(n=>n===0),refs[i]);
        return amount;
    });
    check(!j.authorization.scientific_execution&&!b.scientific_execution_authorized&&
        !a.scope_limits.implementation_qualification&&!c.implementation_or_execution_authorized&&
        !s.scientific_execution_authorized&&p.physical_transfer_on_current_checkpoints===null,"scope");
    for(const v of [...j.metadata,...j.payloads])bind(J,v);
    const parent=named(J,"SOURCE_FREEZE_V2.json").preserved_parent;
    for(const k of ["freeze","locations","candidate"])bind(J+"history/v1/",parent[k]);
    for(const v of named(J,"history/v1/SOURCE_FREEZE_V1.json").files)bind(J+"history/v1/",v);
    for(const v of p.reviewed_files)bind(P,v);
    bind(B,b.target);
    const draft=named(B,b.target.relative_path);
    check(draft.files.length===41&&draft.files.reduce((n,x)=>n+x.bytes,0)===321390,"stage");
    for(const v of draft.files)bind(B,v);
    for(const v of named(A,"DRAFT_SOURCE_MANIFEST_V2.json").files)bind(A,v);
    bind(C,c.source);bind(C,c.manifest);
    bind(S,s.source,"EXACT_SEMIGROUP_RARE_MOMENTS_V1_ZH.md");
    bind(S,s.manifest,"DRAFT_SOURCE_MANIFEST_V1.json");
    const anchors=[refs[0],refs[1],refs[2],A+"DRAFT_SOURCE_MANIFEST_V2.json",refs[4],refs[5]];
    check(anchors.every(x=>seen.has(x)&&!linked.has(x))&&linked.size===86&&seen.size===92,
          "reachability");
    check(size===680214&&lines===13746&&aliases.size===76,"totals");
    // Count source-level arithmetic attempts on the declared maximum all-positive fixture.
    // A symbolic count is not evidence of an execution or a host-time bound.
    const admit=11+3*21+4+16+4+256+64+256+156+68*5;
    const branch=16*6+8+11+18+51+48+9+1+4+2+2+8+2+18;
    const candidate=admit+4*branch+39;
    const reference=4*(16*11+12+16*27+17)+21;
    check(admit===1170&&branch===278&&candidate===2321&&reference===2569,"count");
    check(admit+branch<1501&&1501<=admit+branch+16*6,"second branch");
    return {files:seen.size,unique:aliases.size,bytes:size,lines,anchors:anchors.length,
            linked:linked.size,reviewItems:checks,paperCounts:{candidate,reference},executedPackages:0};
}
module.exports=verify;
if(require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    check(process.argv.length===3,"pass root of main checkout at 150d86734f323326bdee2cc64099614ad49a31c8");
    const file=k=>fs.readFileSync(k,"utf8");
    console.log(JSON.stringify(verify(file(path.join(__dirname,"transfer_delta.tsv")),
        k=>file(path.join(process.argv[2],k)),
        (s,m)=>crypto.createHash(m).update(s).digest("hex"),s=>Buffer.byteLength(s))));
}
