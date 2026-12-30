"use strict";
// Independent reconstruction of the frozen graph for bounded scalar CPU tests.
const {digest,need,seq}=require("./predictor_revision.cjs");
const {canonical}=require("./predictor_hia.cjs");
const {createHash}=require("node:crypto");
const A=require("./revision_join.cjs");
function graph(){
    const inputs=["ue","se","query","past","tag","a","b","den",...seq(12,i=>"v"+i)];
    const ty=name=>({name,type:"i64"}),args=seq(20,i=>"x"+i);
    let prefix="r",ops=[],constants={};
    const emit=(op,args,attrs={})=>{
        const name=prefix+ops.length;
        ops.push({op,args,attrs,out:[{name,type:/^(bool|compare)\./.test(op)?"bool":"i64"}]});
        return name;
    };
    const k=value=>constants[value]??(constants[value]=emit("const",[],{value}));
    const fn=code=>(...a)=>emit(code,a);
    const add=fn("int.add.checked"),mul=fn("int.mul.checked"),sel=fn("select");
    const rem=fn("int.rem.checked"),div=fn("int.div.checked");
    const ge=fn("compare.ge"),eq=fn("compare.eq"),and=fn("bool.and");
    const fold=(v,op=add)=>v.reduce((x,y)=>op(x,y));
    const range=(x,l,h)=>and(ge(x,k(l)),ge(k(h),x));
    const branch=(id,params,cond,target,values)=>({id,params:params.map(ty),ops,
        term:{op:"branch",cond,then:{target,args:values},else:{target:"bad",args:[]}}});
    const guards=inputs.map((v,i)=>i<3?range(v,0,1):i===3?range(v,0,2147483647):
        i===4?range(v,0,7):i<7?range(v,1,65547):i===7?range(v,12,65548):range(v,0,65536));
    const entry=branch("entry",inputs,fold(guards,and),"compute",inputs);
    prefix="t";ops=[];constants={};
    const [u,e,q,past,tag,a,b,d]=args;
    const c=fold([mul(k(4),u),mul(k(2),e),q]);
    const age=fold([2,5,8].map(n=>sel(ge(past,k(n)),k(1),k(0))));
    const rows=seq(4,i=>args.slice(8+i*3,11+i*3));
    let chosen=rows[0];
    for(let i=1;i<4;i++)chosen=chosen.map((v,j)=>sel(eq(age,k(i)),rows[i][j],v));
    let sums=seq(3,j=>fold(rows.map(r=>r[j]))),n=fold(sums),m=fold(chosen);
    const valid=fold([eq(c,tag),ge(a,b),ge(d,add(a,k(1))),ge(k(65536),n)],and);
    const safe=(x,z=0)=>sel(valid,x,k(z));
    n=safe(n);m=safe(m);
    const prior=[safe(a,1),safe(b,1)];
    sums=sums.map(x=>safe(x));chosen=chosen.map(x=>safe(x));
    const factor=mul(d,add(k(16),n)),D=mul(factor,add(k(24),m)),out=[c,age,D];
    for(let h=0;h<2;h++){
        const s=fold(sums.slice(1+h)),r=fold(chosen.slice(1+h));
        const N=add(mul(k(24),add(mul(k(16),prior[h]),mul(d,s))),mul(factor,r));
        let z=N,v=k(0);
        for(let shift of [11,11,10]){
            const p=mul(z,k(1<<shift));
            v=add(mul(v,k(1<<shift)),div(p,D));z=rem(p,D);
        }
        out.push(N,v);
    }
    const next=branch("compute",args,valid,"commit",out),z=seq(7,i=>"z"+i);
    return {schema:"hepta.hia.program.v9",module:"progress",exports:["step"],functions:[{
        name:"step",params:inputs.map(ty),returns:z.map(()=>"i64"),entry:"entry",effects:["trap"],
        blocks:[entry,next,{id:"commit",params:z.map(ty),ops:[],term:{op:"ret",values:z}},
            {id:"bad",params:[],ops:[],term:{op:"trap",code:"bounds"}}]}]};
}
function replay(vectors){
    const g=graph(),blob=canonical(g);
    const sha=createHash("sha256").update(blob).digest("hex");
    need(sha===A.GRAPH&&blob.length===21161,"graph identity");
    const table=new Map(g.functions[0].blocks.map(b=>[b.id,b]));
    let peak=0n,fired=0,rejected=0;
    const operations={
        "int.add.checked":(x,y)=>x+y,"int.mul.checked":(x,y)=>x*y,
        "int.div.checked":(x,y)=>x/y,"int.rem.checked":(x,y)=>x%y,
        "compare.eq":(x,y)=>x===y,"compare.ge":(x,y)=>x>=y,
        "bool.and":(x,y)=>x&&y,"select":(x,y,z)=>x?y:z
    };
    function step(v){
        let b=table.get("entry"),a=v.map(BigInt),fuel=1;
        while(true){
            need(a.length===b.params.length,"arguments");
            const env=Object.fromEntries(b.params.map((p,i)=>[p.name,a[i]]));
            for(const ins of b.ops){
                const x=ins.op==="const"?BigInt(ins.attrs.value):operations[ins.op](...ins.args.map(k=>env[k]));
                if(typeof x==="bigint"){
                    need(x>=-(1n<<63n)&&x<(1n<<63n),"overflow");
                    if(x>peak)peak=x;
                }
                env[ins.out[0].name]=x;
            }
            fuel+=b.ops.length+1;need(fuel<=1000,"budget");
            const t=b.term;
            if(t.op==="ret"){
                need(fuel===212,"graph fuel");fired+=fuel;
                const w=t.values.map(k=>Number(env[k]));
                return [v,w,A.protect(w)];
            }
            if(t.op==="trap"){rejected++;return [v,t.code]}
            const edge=env[t.cond]?t.then:t.else;
            a=edge.args.map(k=>env[k]);b=table.get(edge.target);
        }
    }
    const trace=[...vectors.valid,...vectors.invalid].map(step);
    return {graph:sha,bytes:blob.length,successful_steps:fired,peak:peak.toString(),rejected,trace:digest(trace)};
}
module.exports={graph,replay};
if(require.main===module)process.stdout.write(canonical(graph()));
