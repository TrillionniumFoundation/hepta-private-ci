"use strict";
// Finite law algebra; unchanged makeNduRationalV1 is the sole arithmetic parent.
// No model, restored session, RNG, exp/log, host IO or production authorization.
function makePenTwoStepJointV1(R) {
  const limits=Object.freeze({calls:24,cell_rows:64,observation_rows:16,
    joint_atoms:16,model_vector_words:120,control_vector_words:64});
  const work=Object.fromEntries(Object.keys(limits).map(k=>[k,0]));
  work.returned=0;work.rejected=0;
  function charge(k,n=1){
    if(!Number.isSafeInteger(n)||n<0||n>limits[k]-work[k])R.fail("profile_cap_"+k);
    work[k]+=n;
  }
  const zero=R.zero,one=R.one,txt=x=>R.text(x);
  const unit=x=>R.cmp(x,zero)>=0&&R.cmp(x,one)<=0;
  function four(raw){
    R.array(raw,4,4);charge("cell_rows");const p=raw.map(x=>R.read(x));
    if(!p.every(unit)||R.cmp(R.sum(p),one)!==0)R.fail("four_cell_simplex");
    return p;
  }
  function atom(raw){
    R.array(raw,4,4);const a=raw.map(x=>R.read(x));
    if(!a.every(x=>R.cmp(x,zero)>0&&R.cmp(x,one)<=0)||R.cmp(a[1],a[2])!==0)
      R.fail("quality_atoms");
    return a;
  }
  function metrics(p,a){
    return {cells:p.map(txt),moment:txt(R.sum(p.map((x,i)=>R.mul(x,a[i])))),
      left_error:txt(R.add(p[1],p[3])),right_error:txt(R.add(p[2],p[3]))};
  }
  function fromTriple(q){
    R.exactObject(q,["t","left","right","moment"]);
    const t=R.read(q.t),l=R.read(q.left),r=R.read(q.right),m=R.read(q.moment);
    if(!unit(l)||!unit(r)||R.cmp(t,zero)<=0||R.cmp(t,one)>=0
      ||R.cmp(m,zero)<=0||R.cmp(m,one)>0)R.fail("triple_domain");
    const t2=R.mul(t,t),d=R.sub(one,t);
    const p11=R.div(R.sub(R.sub(m,t2),R.mul(R.mul(t,d),R.add(l,r))),R.mul(d,d));
    const p10=R.sub(l,p11),p01=R.sub(r,p11),p00=R.add(R.sub(R.sub(one,l),r),p11);
    const p=[p00,p10,p01,p11];
    if(!p.every(unit)||R.cmp(R.sum(p),one)!==0)R.fail("incompatible_joint_triple");
    return metrics(p,[t2,t,t,one]);
  }
  function fold(q){
    R.exactObject(q,["events","policy","atoms"]);R.array(q.events,1,4);
    const a=atom(q.atoms),keys=[];
    for(const e of q.events){
      R.exactObject(e,["key","probability","choices"]);R.name(e.key);
      if(keys.includes(e.key))R.fail("duplicate_public_observation");keys.push(e.key);
    }
    R.exactObject(q.policy,keys);let mass=zero;const p=[zero,zero,zero,zero];
    for(const e of q.events){
      charge("observation_rows");R.tick("atoms");const w=R.read(e.probability);
      if(R.cmp(w,zero)<=0||R.cmp(w,one)>0)R.fail("positive_observation");
      mass=R.add(mass,w);R.array(e.choices,2,2);
      const c=e.choices.map(four),k=R.integer(q.policy[e.key],0,1,"suffix_choice");
      for(let j=0;j<4;j++)p[j]=R.add(p[j],R.mul(w,c[k][j]));
    }
    if(R.cmp(mass,one)!==0)R.fail("observation_mass");
    return metrics(p,a);
  }
  function joint(q){
    R.exactObject(q,["events","atoms"]);R.array(q.events,1,8);const a=atom(q.atoms);
    let mass=zero,m=zero,factorMean=zero;const p=[zero,zero,zero,zero];
    for(const e of q.events){
      charge("joint_atoms");R.tick("atoms");R.exactObject(e,["probability","cell","factor"]);
      const w=R.read(e.probability),f=R.read(e.factor),j=R.integer(e.cell,0,3,"cell_index");
      if(R.cmp(w,zero)<=0||R.cmp(w,one)>0||R.cmp(f,zero)<=0||R.cmp(f,R.Q(4n))>0)
        R.fail("joint_domain");
      mass=R.add(mass,w);p[j]=R.add(p[j],w);
      factorMean=R.add(factorMean,R.mul(w,f));m=R.add(m,R.mul(R.mul(w,f),a[j]));
    }
    if(R.cmp(mass,one)!==0)R.fail("joint_mass");
    return {...metrics(p,a),multiplied_moment:txt(m),factor_mean:txt(factorMean),
      scope:"declared_joint_multiplier_not_measured_latency_or_physical_price"};
  }
  const point=[2,0,24,48,48,24,24,24,24,0,0,24,24,1,96];
  const emit=[0,0,0,0,0,0,0,0,0,480,24,0,0,0,0];
  function admit(q){
    R.exactObject(q,["position","endpoint","paid_mask","model_remaining",
      "control_remaining","control_charge","clock"]);
    if(q.position!=="64"&&q.position!=="46")R.fail("suffix_position");
    const reachable=q.position==="64"?["84","66"]:["66","48"];
    if(!reachable.includes(q.endpoint))R.fail("unreachable_suffix");
    R.integer(q.paid_mask,0,3,"paid_mask");
    if(q.paid_mask!==0)R.fail("post_emit_not_ready");
    R.array(q.model_remaining,15,15);charge("model_vector_words",15);
    const need=point.map((p,i)=>2*p+2*emit[i]);
    const remain=q.model_remaining.map(x=>R.integer(x,0,1000000,"model_word"));
    if(need.some((x,i)=>x>remain[i]))R.fail("model_reserve");
    R.array(q.control_remaining,4,4);R.array(q.control_charge,4,4);
    charge("control_vector_words",8);
    const cr=q.control_remaining.map(x=>R.integer(x,0,1000000,"control_word"));
    const cc=q.control_charge.map(x=>R.integer(x,0,1000000,"control_charge"));
    if(cc.some((x,i)=>x>cr[i]))R.fail("program_reserve");
    R.array(q.clock,3,3);const [now,duration,deadline]=q.clock.map(x=>R.read(x));
    if(R.cmp(now,zero)<0||R.cmp(duration,zero)<0||R.cmp(deadline,zero)<0
      ||R.cmp(R.add(now,duration),deadline)>0)R.fail("clock_reserve");
    return {endpoint:q.endpoint,model_upper_reservation:need,program_charge:cc,
      latest_finish:txt(R.add(now,duration)),mutates_session:false,physical_price:null,
      scope:"finite_given_bounds_only_not_live_admission"};
  }
  function invoke(name,input){
    const row={name,complete:false,first_error:null,value:null};
    try{
      charge("calls");R.tick("actions");let value;
      if(name==="triple")value=fromTriple(input);
      else if(name==="metrics"){
        R.exactObject(input,["cells","atoms"]);value=metrics(four(input.cells),atom(input.atoms));
      }else if(name==="fold")value=fold(input);
      else if(name==="joint")value=joint(input);
      else if(name==="admit")value=admit(input);
      else R.fail("API_name");
      row.value=value;work.returned++;row.complete=true;
    }catch(e){work.rejected++;row.complete=false;row.first_error=String(e.code||e.message);}
    return row;
  }
  return {invoke,work,limits};
}
