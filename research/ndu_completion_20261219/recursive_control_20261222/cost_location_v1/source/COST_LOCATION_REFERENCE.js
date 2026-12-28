"use strict";
function createCostLocationReference() {
  const caps=Object.freeze({checks:200000,rational_results:20000,gcd_steps:200000,
    input_bits:64,reduced_bits:512,intermediate_bits:1026,
    flow_calls:64,tree_calls:4,node_attempts:128,driver_calls:1});
  const work={checks:0,rational_results:0,gcd_steps:0,max_reduced_bits:0,max_intermediate_bits:0,
    flow_calls:0,flow_returns:0,tree_calls:0,tree_returns:0,node_attempts:0,node_returns:0,
    unique_state_returns:0,memo_hits:0,driver_calls:0,driver_returns:0,first_error:null};
  let pending=null;
  function fail(message){if(work.first_error===null)work.first_error=message;throw Error(message);}
  function charge(key){if(work[key]>=caps[key])fail("cost_reference_budget:"+key);work[key]++;}
  function need(value,message){charge("checks");if(!value)fail("cost_reference_invalid:"+message);}
  function bits(x){return (x<0n?-x:x).toString(2).length;}
  function wide(x){
    need(typeof x==="bigint","BigInt");const n=bits(x);
    work.max_intermediate_bits=Math.max(work.max_intermediate_bits,n);
    need(n<=caps.intermediate_bits,"intermediate_bits");return x;
  }
  function rat(n,d=1n){
    charge("rational_results");wide(n);wide(d);need(d!==0n,"zero_denominator");
    if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;
    while(b!==0n){charge("gcd_steps");[a,b]=[b,a%b];}
    n/=a;d/=a;const size=Math.max(bits(n),bits(d));
    work.max_reduced_bits=Math.max(work.max_reduced_bits,size);need(size<=caps.reduced_bits,"reduced_bits");
    return Object.freeze({n,d});
  }
  function read(x){
    need(Array.isArray(x)&&x.length===2&&x.every(v=>typeof v==="string"),"rational_pair");
    need(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1])&&x[0]!=="-0","spelling");
    need(x[0].length<=21&&x[1].length<=20,"input_decimal_bytes");
    const n=BigInt(x[0]),d=BigInt(x[1]);need(Math.max(bits(n),bits(d))<=caps.input_bits,"input_bits");
    const r=rat(n,d);need(r.n.toString()===x[0]&&r.d.toString()===x[1],"canonical_rational");return r;
  }
  const pack=x=>[x.n.toString(),x.d.toString()];
  const add=(a,b)=>rat(wide(a.n*b.d+b.n*a.d),wide(a.d*b.d));
  const neg=a=>rat(-a.n,a.d),sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>rat(wide(a.n*b.n),wide(a.d*b.d));
  const div=(a,b)=>{need(b.n!==0n,"division");return rat(wide(a.n*b.d),wide(a.d*b.n));};
  const cmp=(a,b)=>{const n=wide(a.n*b.d-b.n*a.d);return n<0n?-1:n>0n?1:0;};
  const equal=(a,b)=>a.n===b.n&&a.d===b.d;
  const zero=rat(0n),one=rat(1n),four=rat(4n),low=rat(-4n);
  function valueBox(y){need(cmp(low,y)<=0&&cmp(y,zero)<=0,"value_box");}
  function parameterE(E){need(cmp(one,E)<=0&&cmp(E,rat(3n))<=0,"semigroup_parameter");}
  function flow(E,y){
    charge("flow_calls");parameterE(E);valueBox(y);
    const denominator=add(four,mul(sub(one,E),y));need(cmp(denominator,zero)>0,"Mobius_denominator");
    const result=div(mul(mul(four,E),y),denominator);valueBox(result);work.flow_returns++;return result;
  }
  function costPositionIdentity(E,y,cost){
    need(cmp(cost,zero)>=0,"nonnegative_edge_cost");
    const shifted=sub(y,cost),correct=flow(E,shifted),after=sub(flow(E,y),cost);
    const Dy=add(four,mul(sub(one,E),y)),Ds=add(four,mul(sub(one,E),shifted));
    const correction=mul(cost,sub(one,div(mul(rat(16n),E),mul(Dy,Ds))));
    return {correct,after,difference:sub(correct,after),correction,Dy,Ds};
  }
  function compileTree(raw){
    need(raw&&typeof raw.root==="string"&&raw.nodes&&typeof raw.nodes==="object","tree_shape");
    const ids=Object.keys(raw.nodes);need(ids.length>=1&&ids.length<=32,"node_count");
    const nodes=Object.create(null);let edgeCount=0;
    for(const id of ids){
      need(/^[A-Za-z0-9_:-]{1,64}$/.test(id)&&id!=="__proto__","node_id");
      const r=raw.nodes[id];
      if(r.kind==="terminal"){
        const reward=read(r.reward);valueBox(reward);nodes[id]=Object.freeze({kind:r.kind,reward});
      }else{
        need(r.kind==="flow"&&Array.isArray(r.edges)&&r.edges.length>=1&&r.edges.length<=4,"flow_node");
        const E=read(r.E);parameterE(E);let mass=zero;
        const edges=r.edges.map(e=>{
          need(typeof e.child==="string"&&Object.hasOwn(raw.nodes,e.child),"child");
          const p=read(e.p),cost=read(e.cost);need(cmp(p,zero)>=0&&cmp(p,one)<=0,"probability");
          need(cmp(cost,zero)>=0&&cmp(cost,four)<=0,"edge_cost");mass=add(mass,p);edgeCount++;
          return Object.freeze({child:e.child,p,cost});
        });
        need(equal(mass,one),"conditional_mass");nodes[id]=Object.freeze({kind:r.kind,E,edges:Object.freeze(edges)});
      }
    }
    need(edgeCount<=64&&Object.hasOwn(nodes,raw.root),"edge_count_root");
    const active=new Set(),done=new Set();
    function visit(id,depth){
      need(depth<=8&&!active.has(id),"acyclic_depth");
      if(done.has(id))return;active.add(id);
      for(const e of nodes[id].edges||[])visit(e.child,depth+1);
      active.delete(id);done.add(id);
    }
    visit(raw.root,0);need(done.size===ids.length,"no_unreachable_nodes");
    return Object.freeze({root:raw.root,nodes:Object.freeze(nodes),node_count:ids.length,edge_count:edgeCount});
  }
  function evaluate(tree,initialCost,mode){
    charge("tree_calls");need(mode==="net"||mode==="shifted","evaluation_mode");
    need(cmp(initialCost,zero)>=0&&cmp(initialCost,four)<=0,"initial_cost");
    const memo=new Map(),trace=[],memoHits=[];
    pending={mode,initial_cost:pack(initialCost),trace,memo_hits:memoHits,current:null};
    function recur(id,C,depth){
      charge("node_attempts");need(depth<=8,"evaluation_depth");
      const key=JSON.stringify([id,...pack(C)]);pending.current={id,cumulative_cost:pack(C),key};
      if(memo.has(key)){work.memo_hits++;work.node_returns++;memoHits.push(key);return memo.get(key);}
      const n=tree.nodes[id],record={id,mode,cumulative_cost:pack(C),memo_key:key,complete:false};
      trace.push(record);let result;
      if(n.kind==="terminal"){
        valueBox(sub(n.reward,C));
        result=mode==="net"?sub(n.reward,C):n.reward;
        record.gross_reward=pack(n.reward);
      }else{
        let mean=zero;record.edges=[];
        for(const edge of n.edges){
          const childCost=add(C,edge.cost),childValue=recur(edge.child,childCost,depth+1);
          pending.current={id,cumulative_cost:pack(C),key};
          const netChild=mode==="net"?childValue:sub(childValue,childCost);
          mean=add(mean,mul(edge.p,netChild));
          record.edges.push({child:edge.child,probability:pack(edge.p),edge_cost:pack(edge.cost),
            child_cumulative_cost:pack(childCost),returned_child:pack(childValue),net_argument:pack(netChild)});
        }
        record.conditional_mean=pack(mean);
        const flowed=flow(n.E,mean);record.flow_value=pack(flowed);
        result=mode==="net"?flowed:add(C,flowed);
      }
      record.value=pack(result);record.complete=true;memo.set(key,result);
      work.unique_state_returns++;work.node_returns++;return result;
    }
    const value=recur(tree.root,initialCost,0);
    const output={mode,initial_cost:pack(initialCost),root:tree.root,value:pack(value),trace,memo_hits:memoHits};
    work.tree_returns++;pending=null;return output;
  }
  function transformedDriver(f,args){
    charge("driver_calls");
    const u=sub(args.w,args.C),z=sub(args.zW,args.k),original=f(u,z);
    need(original&&typeof original.n==="bigint"&&typeof original.d==="bigint"&&original.d>0n,"driver_return");
    const value=sub(original,args.rate);work.driver_returns++;
    return {u,z,original_driver:original,transformed_driver:value};
  }
  const packIdentity=x=>Object.fromEntries(Object.entries(x).map(([k,v])=>[k,pack(v)]));
  return {read,pack,rat,add,sub,neg,mul,div,cmp,equal,zero,one,four,
    flow,costPositionIdentity,compileTree,evaluate,transformedDriver,packIdentity,
    snapshot:()=>Object.freeze({...work}),failurePrefix:()=>pending,caps};
}
return {createCostLocationReference};
