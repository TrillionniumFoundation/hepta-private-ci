"use strict";
function createFiniteAdjointEvaluator(A,I,M) {
  const meter={primal_calls:0,primal_returns:0,reverse_calls:0,reverse_returns:0,
    box_jet_calls:0,box_jet_returns:0,point_flows:0,box_flows:0,
    logical_flow_returns:0,point_flow_cache_hits:0,point_flow_cache_entries:0,
    first_error:null};
  const limits={primal_calls:14,reverse_calls:4,box_jet_calls:2};
  const pointCache=new Map();let pending=null,lastFlow=null;
  const iz=I.integer(0),io=I.integer(1),two=I.integer(2),four=I.integer(4),eight=I.integer(8);
  function need(v,s){if(!v&&meter.first_error===null)meter.first_error=s;A.need(v,s);}
  function enter(kind){need(meter[kind]<limits[kind],"adjoint call cap: "+kind);meter[kind]++;}
  function service(a,d,value) {
    A.charge("flow_calls");meter.point_flows++;
    A.interval(value);
    const key=[A.pack(a),A.pack(d),A.packInterval(value)].map(x=>JSON.stringify(x)).join("|");
    if(pointCache.has(key)){meter.point_flow_cache_hits++;meter.logical_flow_returns++;lastFlow={kind:"point",a,d,...pointCache.get(key)};return pointCache.get(key);}
    const u=A.mul(A.integer(4),A.mul(a,d)),E=A.exponential(u);
    const result=A.outward([A.mobius(E[1],value[0]),A.mobius(E[0],value[1])]);
    const row={value:result,u,E};pointCache.set(key,row);
    meter.point_flow_cache_entries++;meter.logical_flow_returns++;lastFlow={kind:"point",a,d,...row};return row;
  }
  function mean(edges,rows,theta) {
    let lo=A.zero,hi=A.zero;const probabilities=[];
    for(const e of edges){
      const p=M.evalAffine(e.p,theta);need(A.cmp(p,A.zero)>=0&&A.cmp(p,A.one)<=0,"point probability");
      probabilities.push(p);const v=rows[e.child].value;
      lo=A.add(lo,A.mul(p,v[0]));hi=A.add(hi,A.mul(p,v[1]));
    }
    return {value:A.interval([lo,hi]),probabilities};
  }
  function primal(model,theta,withTangent=false) {
    enter("primal_calls");
    need(theta.length===model.dimension,"point dimension");
    for(const t of theta)need(A.cmp(A.neg(model.h),t)<=0&&A.cmp(t,model.h)<=0,"point inside frozen neighborhood");
    const rows={};pending={kind:"primal",name:model.name,root:model.root,dimension:model.dimension,theta,nodes:rows,current_node:null};
    for(const id of model.postorder){
      pending.current_node=id;
      const n=model.nodes[id],row={id,kind:n.kind};rows[id]=row;
      if(n.kind==="terminal"){
        const g=M.evalAffine(n.payoff,theta);row.value=A.interval([g,g]);
        if(withTangent)row.first=n.payoff.gradient.map(I.fromR);
      }else{
        const m=mean(n.edges,rows,theta);row.mean=m.value;row.probabilities=m.probabilities;
        if(n.kind==="service"){
          row.a=M.evalAffine(n.a,theta);row.d=M.evalAffine(n.d,theta);
          const f=service(row.a,row.d,row.mean);row.value=f.value;row.E=f.E;row.u=f.u;
          if(withTangent)row.partials=I.partials(I.fromPair(row.E),I.fromPair(row.mean));
        }else row.value=row.mean;
        if(withTangent){
          row.mean_first=Array.from({length:model.dimension},(_,j)=>I.sum(n.edges.map((e,index)=>
            I.add(I.mul(I.fromR(e.p.gradient[j]),I.fromPair(rows[e.child].value)),
              I.mul(I.fromR(row.probabilities[index]),rows[e.child].first[j])))));
          if(n.kind==="service"){
            row.E_first=n.a.gradient.map((a,j)=>I.mul(I.fromPair(row.E),
              I.mul(four,I.add(I.mul(I.fromR(row.d),I.fromR(a)),I.mul(I.fromR(row.a),I.fromR(n.d.gradient[j]))))));
            row.first=row.mean_first.map((v,j)=>I.add(I.mul(row.partials.L,v),I.mul(row.partials.H,row.E_first[j])));
          }else row.first=row.mean_first;
        }
      }
      rows[id]=row;
    }
    meter.primal_returns++;pending=null;
    return {name:model.name,root:model.root,dimension:model.dimension,theta,value:rows[model.root].value,
      first:withTangent?rows[model.root].first:null,nodes:rows};
  }
  function reverse(model,point) {
    enter("reverse_calls");need(point.name===model.name&&point.first!==null,"saved primal with derivatives");
    const adjoints=Object.fromEntries(model.postorder.map(id=>[id,iz]));
    adjoints[model.root]=io;
    const groups=Object.fromEntries(["terminal_reward","terminal_cost","root_probability","action_probability",
      "transition_probability","driver_coefficient","duration"].map(k=>[k,Array.from({length:model.dimension},()=>iz)]));
    const local=[];pending={kind:"reverse",name:model.name,adjoints,groups,local,current_node:null};
    function contribute(group,j,x,id){groups[group][j]=I.add(groups[group][j],x);local.push({id,group,parameter:j,value:x});}
    for(const id of [...model.postorder].reverse()){
      pending.current_node=id;
      const n=model.nodes[id],p=point.nodes[id],lambda=adjoints[id];
      if(n.kind==="terminal"){
        n.reward.gradient.forEach((v,j)=>{if(v.n!==0n)contribute("terminal_reward",j,I.mul(lambda,I.fromR(v)),id);});
        n.cost.gradient.forEach((v,j)=>{if(v.n!==0n)contribute("terminal_cost",j,I.neg(I.mul(lambda,I.fromR(v))),id);});
        continue;
      }
      const factor=n.kind==="service"?I.mul(lambda,p.partials.L):lambda;
      const probabilityGroup=n.role==="original_initial_law"?"root_probability":
        n.role==="fresh_action_at_declared_decision_time"||n.role==="earlier_observed_action_randomization"?
          "action_probability":"transition_probability";
      n.edges.forEach((e,index)=>{
        adjoints[e.child]=I.add(adjoints[e.child],I.mul(factor,I.fromR(p.probabilities[index])));
        e.p.gradient.forEach((v,j)=>{if(v.n!==0n)contribute(probabilityGroup,j,
          I.mul(I.mul(factor,I.fromR(v)),I.fromPair(point.nodes[e.child].value)),id);});
      });
      if(n.kind==="service"){
        const EH=I.mul(I.mul(lambda,p.partials.H),I.mul(four,I.fromPair(p.E)));
        n.a.gradient.forEach((v,j)=>{if(v.n!==0n)contribute("driver_coefficient",j,
          I.mul(EH,I.mul(I.fromR(p.d),I.fromR(v))),id);});
        n.d.gradient.forEach((v,j)=>{if(v.n!==0n)contribute("duration",j,
          I.mul(EH,I.mul(I.fromR(p.a),I.fromR(v))),id);});
      }
    }
    const gradient=Array.from({length:model.dimension},(_,j)=>I.sum(Object.values(groups).map(v=>v[j])));
    meter.reverse_returns++;pending=null;return {name:model.name,gradient,groups,adjoints,local};
  }
  function boxJet(model) {
    enter("box_jet_calls");const rows={};pending={kind:"box_jet",name:model.name,root:model.root,nodes:rows,current_node:null};
    for(const id of model.postorder){
      pending.current_node=id;
      const n=model.nodes[id],row={id,kind:n.kind};rows[id]=row;
      if(n.kind==="terminal"){
        row.value=I.fromPair(n.payoff.box);
        row.first=n.payoff.gradient.map(I.fromR);row.second=n.payoff.gradient.map(()=>iz);
      }else{
        const p=n.edges.map(e=>I.fromPair(e.p.box));
        row.mean=I.valueBox(I.sum(n.edges.map((e,index)=>I.mul(p[index],rows[e.child].value))));
        row.mean_first=Array.from({length:model.dimension},(_,j)=>I.sum(n.edges.map((e,index)=>
          I.add(I.mul(I.fromR(e.p.gradient[j]),rows[e.child].value),I.mul(p[index],rows[e.child].first[j])))));
        row.mean_second=Array.from({length:model.dimension},(_,j)=>I.sum(n.edges.map((e,index)=>
          I.add(I.mul(two,I.mul(I.fromR(e.p.gradient[j]),rows[e.child].first[j])),
            I.mul(p[index],rows[e.child].second[j])))));
        if(n.kind==="service"){
          A.charge("flow_calls");meter.box_flows++;
          const a=I.fromPair(n.a.box),d=I.fromPair(n.d.box);
          row.u=I.mul(four,I.mul(a,d));row.E=I.exponential(row.u);
          row.value=I.mobius(row.E,row.mean);meter.logical_flow_returns++;lastFlow={kind:"box",u:row.u,E:row.E,value:row.value};
          row.partials=I.partials(row.E,row.mean);
          row.E_first=[];row.E_second=[];row.first=[];row.second=[];
          for(let j=0;j<model.dimension;j++){
            const da=I.fromR(n.a.gradient[j]),dd=I.fromR(n.d.gradient[j]);
            const du=I.mul(four,I.add(I.mul(d,da),I.mul(a,dd)));
            const ddu=I.mul(eight,I.mul(da,dd));
            const dE=I.mul(row.E,du),ddE=I.mul(row.E,I.add(I.square(du),ddu));
            row.E_first.push(dE);row.E_second.push(ddE);
            row.first.push(I.add(I.mul(row.partials.L,row.mean_first[j]),I.mul(row.partials.H,dE)));
            row.second.push(I.sum([
              I.mul(row.partials.L,row.mean_second[j]),I.mul(row.partials.H,ddE),
              I.mul(row.partials.Fmm,I.square(row.mean_first[j])),
              I.mul(two,I.mul(row.partials.FmE,I.mul(row.mean_first[j],dE))),
              I.mul(row.partials.FEE,I.square(dE))
            ]));
          }
        }else{
          row.value=row.mean;row.first=row.mean_first;row.second=row.mean_second;
        }
      }
      rows[id]=row;
    }
    meter.box_jet_returns++;pending=null;return {name:model.name,root:model.root,value:rows[model.root].value,
      first:rows[model.root].first,second:rows[model.root].second,nodes:rows};
  }
  function packPoint(p) {
    const nodes={},exponential_enclosures={};
    for(const [id,r] of Object.entries(p.nodes)){
      const row={kind:r.kind,value:r.value?A.packInterval(r.value):null};
      if(r.mean)row.mean=A.packInterval(r.mean);
      if(r.probabilities)row.probabilities=r.probabilities.map(A.pack);
      if(r.E){row.u=A.pack(r.u);row.exp_key=row.u.join("/");exponential_enclosures[row.exp_key]=A.packInterval(r.E);row.a=A.pack(r.a);row.d=A.pack(r.d);}
      if(r.first)row.first=r.first.map(I.pack);
      nodes[id]=row;
    }
    return {name:p.name,root:p.root,dimension:p.dimension,theta:p.theta.map(A.pack),value:p.value?A.packInterval(p.value):null,
      first:p.first?p.first.map(I.pack):null,nodes,exponential_enclosures};
  }
  function packReverse(r) {
    return {name:r.name,gradient:r.gradient?r.gradient.map(I.pack):null,
      groups:Object.fromEntries(Object.entries(r.groups).map(([k,v])=>[k,v.map(I.pack)])),
      adjoints:Object.fromEntries(Object.entries(r.adjoints).map(([k,v])=>[k,I.pack(v)])),
      local:r.local.map(x=>({...x,value:I.pack(x.value)}))};
  }
  function packBox(r) {
    return {name:r.name,root:r.root,value:r.value?I.pack(r.value):null,first:r.first?r.first.map(I.pack):null,second:r.second?r.second.map(I.pack):null,
      nodes:Object.fromEntries(Object.entries(r.nodes).map(([id,x])=>[id,{kind:x.kind,value:x.value?I.pack(x.value):null,
        first:x.first?x.first.map(I.pack):null,second:x.second?x.second.map(I.pack):null}]))};
  }
  function prefix() {
    const partial=pending?{kind:pending.kind,current_node:pending.current_node,
      returned_nodes:pending.kind==="primal"?packPoint(pending):pending.kind==="reverse"?packReverse(pending):packBox(pending)}:null;
    const last=lastFlow===null?null:lastFlow.kind==="point"?
      {kind:"point",a:A.pack(lastFlow.a),d:A.pack(lastFlow.d),u:A.pack(lastFlow.u),E:A.packInterval(lastFlow.E),value:A.packInterval(lastFlow.value)}:
      {kind:"box",u:I.pack(lastFlow.u),E:I.pack(lastFlow.E),value:I.pack(lastFlow.value)};
    return {pending:partial,last_returned_flow:last};
  }
  return {primal,reverse,boxJet,packPoint,packReverse,packBox,prefix,snapshot:()=>({...meter})};
}
return {createFiniteAdjointEvaluator};
