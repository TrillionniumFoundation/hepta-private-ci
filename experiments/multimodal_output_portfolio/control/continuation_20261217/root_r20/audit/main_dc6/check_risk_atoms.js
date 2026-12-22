function verifyRiskCores(data){
 let checks=0;const need=(v,s)=>{checks++;if(!v)throw Error(s);},C=1n<<20n,B=1n<<52n,I=(1n<<53n)-1n;
 const num=x=>{need(Number.isSafeInteger(x),"safe integer");return BigInt(x);};
 function run(core,row){
  need(core.schema==="hepta.hia.program.v8"&&core.functions.length===1,"one Core");
  const f=core.functions[0];need(f.name===row.function&&f.effects.length===0,"fixed export");
  const blocks=new Map(f.blocks.map(b=>[b.id,b])),seen=new Set();let b=blocks.get(f.entry),argv=row.arguments.map(num);
  for(;;){
   need(b&&!seen.has(b.id),"finite acyclic CFG");seen.add(b.id);
   need(b.params.length===argv.length,"arguments");const env=new Map(b.params.map((p,i)=>[p.name,argv[i]]));
   for(const op of b.ops){
    need(op.out.length===1,"one output");const o=op.out[0],a=op.args.map(k=>{need(env.has(k),"operand dominance");return env.get(k);});let v;
    switch(op.op){
     case"const":v=num(op.attrs.value);break;
     case"compare.gt":v=a[0]>a[1];break;
     case"bool.or":v=a[0]||a[1];break;
     case"select":v=a[0]?a[1]:a[2];break;
     case"int.add.wrap":v=BigInt.asUintN(o.type==="u32"?32:64,a[0]+a[1]);break;
     case"int.sub.wrap":v=BigInt.asUintN(o.type==="u32"?32:64,a[0]-a[1]);break;
     case"int.cast":need(op.attrs.mode==="wrap","cast mode");v=BigInt.asUintN(o.type==="u32"?32:64,a[0]);break;
     default:throw Error("unsupported op");
    }
    need(!env.has(o.name),"fresh SSA");need(o.type==="bool"?typeof v==="boolean":["u32","u64"].includes(o.type)&&typeof v==="bigint"&&v>=0n&&v<(1n<<BigInt(o.type==="u32"?32:64)),"typed result");env.set(o.name,v);
   }
   const t=b.term;if(t.op==="ret"){need(t.values.length===1,"return width");return env.get(t.values[0]);}
   need(t.op==="branch"&&typeof env.get(t.cond)==="boolean","branch");
   const edge=env.get(t.cond)?t.then:t.else;argv=edge.args.map(k=>{need(env.has(k),"edge operand");return env.get(k);});b=blocks.get(edge.target);
  }
 }
 const specs=[["bound","01b70574f197797c7639e8abc83f5d3362cf72b3","9a0474d29fb356c27c5fbd0159ec2fa802cd2d00",C,1024n,1024n],["odd_v1","2de85745b270bcd551fba84bd5223b747fe0a4a1","522856e3d3df6ae61f904448ac1d640ddee10d79",5n,11n,7n],["odd_v2","bd1b5f30540f9519375053ba02ba3ccb82d80b03","522856e3d3df6ae61f904448ac1d640ddee10d79",5n,11n,7n],["odd_v3","1b47d452c48e7304b43af4ccae45bd2d6e859597","522856e3d3df6ae61f904448ac1d640ddee10d79",5n,11n,7n]];
 const reports=[];
 for(const[label,core,workload,p,n,d]of specs){
  const w=data[workload];need(w.schema==="hepta.hia.agent.workload.v1"&&w.cases.length===111,"frozen workload");let valid=0,invalid=0;
  for(const row of w.cases){
   need(row.arguments.length===3,"input width");const[code,fee,etaCode]=row.arguments.map(num);need([code,fee,etaCode].every(x=>0n<=x&&x<(1n<<32n)),"input domain");
   let reference;if(code>2n*C||fee>C||etaCode>2n*C){reference=I;invalid++;}
   else{const loss=code-C,eta=etaCode-C,h=fee+loss-eta;reference=B-p*(d*loss+n*(h>0n?h:0n));need(0n<=reference&&reference<=B+(1n<<50n)&&reference<I,"analytic output bound");valid++;}
   need(row.expected.status==="returned"&&row.expected.values.length===1,"saved expected shape");const result=run(data[core],row);
   need(result===reference&&result===num(row.expected.values[0]),"Core/original risk formula/saved expected identity");
  }reports.push({label,core,workload,cases:111,valid,invalid,all_exact:true});
 }
 return{schema:"hepta.mainfresh.risk-core-functional-check.v1",reports,total_core_interpretations:444,assertions:checks,execution:"pure JavaScript BigInt interpreter of pinned saved Core; original risk formula oracle",new_Python_native_HIA_VM_or_solver_executions:0,new_model_forwards:0,machine_refinement_still_unknown:true,all_typed_inputs_exhausted:false};
}
