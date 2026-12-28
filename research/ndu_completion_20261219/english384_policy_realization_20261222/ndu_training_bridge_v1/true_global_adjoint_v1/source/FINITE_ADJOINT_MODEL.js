"use strict";
function createFiniteAdjointModelTools(A,I) {
  const {need,read,pack,rat,zero,one,add,sub,mul,cmp,equal}=A;
  function rawAffine(base,k,entries=[]) {
    const gradient=Array.from({length:k},()=>["0","1"]);
    for(const [j,v] of entries)gradient[j]=v;
    return {base,gradient};
  }
  function compile(raw,h) {
    need(Number.isSafeInteger(raw.dimension)&&raw.dimension>=1&&raw.dimension<=6,"adjoint parameter cap");
    const k=raw.dimension,ids=Object.keys(raw.nodes);
    need(ids.length>=1&&ids.length<=600&&Object.hasOwn(raw.nodes,raw.root),"adjoint node cap/root");
    const nodes={};let edges=0;
    function affine(x) {
      need(x&&Array.isArray(x.gradient)&&x.gradient.length===k,"affine derivative shape");
      const base=read(x.base),gradient=x.gradient.map(read);
      let radius=zero;for(const g of gradient)radius=add(radius,mul(g.n<0n?A.neg(g):g,h));
      return {base,gradient,box:[sub(base,radius),add(base,radius)]};
    }
    for(const id of ids) {
      const row=raw.nodes[id],n={id,kind:row.kind,role:row.role||null};
      need(["terminal","mix","identity","service"].includes(n.kind),"adjoint node kind");
      if(n.kind==="terminal") {
        n.reward=affine(row.reward);n.cost=affine(row.cost);
        need(cmp(n.cost.box[0],zero)>=0,"nonnegative cost box");
        n.payoff={base:sub(n.reward.base,n.cost.base),gradient:n.reward.gradient.map((x,j)=>sub(x,n.cost.gradient[j])),
          box:[sub(n.reward.box[0],n.cost.box[1]),sub(n.reward.box[1],n.cost.box[0])]};
        need(cmp(n.payoff.box[0],rat(-4n))>=0&&cmp(n.payoff.box[1],zero)<=0,"terminal payoff box");
      }else{
        need(Array.isArray(row.edges)&&row.edges.length>=1&&row.edges.length<=64,"finite conditional menu");
        n.edges=row.edges.map(e=>({child:e.child,p:affine(e.p)}));edges+=n.edges.length;
        need(new Set(n.edges.map(e=>e.child)).size===n.edges.length,"no duplicated child edge");
        let total=zero;const gradient=Array.from({length:k},()=>zero);
        for(const e of n.edges){
          need(Object.hasOwn(raw.nodes,e.child),"known child");
          need(cmp(e.p.box[0],zero)>=0&&cmp(e.p.box[1],one)<=0,"probability neighborhood");
          total=add(total,e.p.base);e.p.gradient.forEach((v,j)=>gradient[j]=add(gradient[j],v));
        }
        need(equal(total,one)&&gradient.every(x=>equal(x,zero)),"same finite probability simplex throughout neighborhood");
        if(n.kind==="identity")need(n.edges.length===1&&equal(n.edges[0].p.base,one)&&n.edges[0].p.gradient.every(x=>equal(x,zero)),"fixed selected action");
        if(n.kind==="service"){
          n.a=affine(row.a);n.d=affine(row.d);
          need(cmp(n.a.box[0],rat(1n,128n))>=0&&cmp(n.a.box[1],rat(3n,128n))<=0,"driver coefficient neighborhood");
          need(cmp(n.d.box[0],zero)>=0&&cmp(n.d.box[1],rat(9n))<=0,"duration neighborhood");
        }
      }
      nodes[id]=n;
    }
    need(edges<=1200,"adjoint edge cap");
    const postorder=[],done=new Set(),active=new Set();
    function visit(id,depth){
      need(depth<=64&&!active.has(id),"finite acyclic adjoint graph");
      if(done.has(id))return;active.add(id);
      for(const e of nodes[id].edges||[])visit(e.child,depth+1);
      active.delete(id);done.add(id);postorder.push(id);
    }
    visit(raw.root,0);need(done.size===ids.length,"all declared nodes reachable");
    return {name:raw.name,dimension:k,root:raw.root,h,nodes,postorder,raw_metadata:raw.metadata||{},edge_count:edges};
  }
  function baseline(g,lifecycle,ndu) {
    const k=6,nodes={},f=(b,e=[])=>rawAffine(b,k,e);
    need(Object.keys(g.nodes).length===3368&&Object.keys(lifecycle.nodes).length===400,"accepted fixed input sizes");
    const ratio=(n,d)=>pack(rat(BigInt(n),BigInt(d)));
    const fixed=(child,p=["1","1"],entries=[])=>({child,p:f(p,entries)});
    for(const [id,row] of Object.entries(lifecycle.nodes)){
      const n=g.nodes[id],key="n:"+id;
      need(n&&n.kind===row.kind&&JSON.stringify(n.support)===JSON.stringify(row.support),"actual graph identity");
      if(row.kind==="terminal") {
        const cost=read(n.terminal_cost);
        need(row.terminal_assessments.length===row.support.length,"actual terminal assessment mass");
        for(const assessment of row.terminal_assessments)need(
          assessment.risk[0]===0&&assessment.risk[1]===0&&equal(read(assessment.cost),cost)&&
          equal(read(assessment.utility),A.neg(cost)),"frozen zero-error terminal payoff");
        nodes[key]={kind:"terminal",reward:f(["0","1"],[[0,["1","1"]]]),
          cost:f(n.terminal_cost,[[1,["1","1"]]])};
      }else if(row.kind==="choice"){
        const children=Object.keys(row.transitions);
        need(children.length===1,"actual fixed policy child");
        nodes[key]={kind:"identity",edges:[fixed("n:"+children[0])]};
      }else{
        const children=Object.keys(row.transitions).sort((a,b)=>Number(a)-Number(b));
        need(n.duration===1&&children.reduce((total,child)=>total+row.transitions[child],0)===row.support.length,
          "actual one-duration complete service law");
        const p=n.held_p,Q=1n<<32n,a=pack(rat(4n*Q-BigInt(p[0])-BigInt(p[1]),256n*Q));
        nodes[key]={kind:"service",role:"original_saved_service",
          a:f(a,id==="0"?[[4,["-1","256"]]]:[]),d:f(["1","1"],id==="0"?[[5,["1","1"]]]:[]),
          edges:children.map((child,j)=>fixed("n:"+child,ratio(row.transitions[child],row.support.length),
            id==="2"?[[3,[j===0?"1":"-1","1"]]]:[]))};
        if(id==="2")need(children.join(",")==="3,7","fixed internal probability fixture");
      }
    }
    ndu.prefix_R.forEach((row,j)=>{
      nodes["R:"+j]={kind:"service",role:"common_prefix_R",a:f(["1","64"]),d:f(["1","1"]),
        edges:row.children.map(([id,m])=>fixed("n:"+id,ratio(m,row.mass)))};
    });
    ndu.prefix_L.forEach((row,j)=>{
      const children=ndu.prefix_R.map((r,i)=>({r,i})).filter(x=>JSON.stringify(x.r.visible.slice(0,1))===JSON.stringify(row.visible));
      need(children.reduce((n,x)=>n+x.r.mass,0)===row.mass,"full I0 prefix regrouping");
      nodes["L:"+j]={kind:"service",role:"common_prefix_L",a:f(["1","64"]),d:f(["1","1"]),
        edges:children.map(x=>fixed("R:"+x.i,ratio(x.r.mass,row.mass)))};
    });
    nodes.root={kind:"mix",role:"original_initial_law",edges:ndu.prefix_L.map((row,j)=>fixed("L:"+j,ratio(row.mass,64),
      j===0?[[2,["1","1"]]]:j===1?[[2,["-1","1"]]]:[]))};
    need(Object.keys(nodes).length===465,"fixed 400+64+1 fixture");
    return {name:"frozen_baseline_sensitivity",dimension:k,root:"root",nodes,
      metadata:{original_episode:ndu.episode.value,physical_risk_is_not_modified_or_reevaluated:true,
        original_nodes:400,common_prefix_nodes:64,parameters_are_mathematical_directions_not_new_actor_weights:true}};
  }
  function actorTiming(early) {
    const f=(b,e=[])=>rawAffine(b,1,e),p=[f(["1","2"],[[0,["1","1"]]]),f(["1","2"],[[0,["-1","1"]]])];
    const nodes={
      good:{kind:"terminal",reward:f(["-1","1"]),cost:f(["0","1"])},
      bad:{kind:"terminal",reward:f(["-3","1"]),cost:f(["0","1"])}
    };
    const service=child=>({kind:"service",a:f(["1","64"],[[0,["1","256"]]]),
      d:f(["1","1"],[[0,["1","1"]]]),edges:[{child,p:f(["1","1"])}]});
    if(early){
      nodes.good_flow=service("good");nodes.bad_flow=service("bad");
      nodes.root={kind:"mix",role:"earlier_observed_action_randomization",
        edges:[{child:"good_flow",p:p[0]},{child:"bad_flow",p:p[1]}]};
    }else{
      nodes.action={kind:"mix",role:"fresh_action_at_declared_decision_time",
        edges:[{child:"good",p:p[0]},{child:"bad",p:p[1]}]};
      nodes.root=service("action");
    }
    return {name:early?"early_revealed_action":"late_fresh_action",dimension:1,root:"root",nodes,
      metadata:{mathematical_probe_only:true,not_a_new_registered_actor:true}};
  }
  function sharedChild() {
    const f=(b,e=[])=>rawAffine(b,1,e),edge=(child,p)=>({child,p:f(p)});
    return {name:"shared_child_adjoint_accumulation",dimension:1,root:"root",nodes:{
      leaf:{kind:"terminal",reward:f(["-1","1"],[[0,["1","1"]]]),cost:f(["0","1"])},
      left:{kind:"identity",edges:[edge("leaf",["1","1"])]},
      right:{kind:"identity",edges:[edge("leaf",["1","1"])]},
      root:{kind:"mix",edges:[edge("left",["1","3"]),edge("right",["2","3"])]}
    }};
  }
  function evalAffine(a,theta) {
    let x=a.base;
    for(let j=0;j<theta.length;j++)if(a.gradient[j].n!==0n&&theta[j].n!==0n)x=add(x,mul(a.gradient[j],theta[j]));
    return x;
  }
  return {rawAffine,compile,baseline,actorTiming,sharedChild,evalAffine};
}
return {createFiniteAdjointModelTools};
