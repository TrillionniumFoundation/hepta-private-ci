"use strict";
function verifyContinuousCoupling(source,actual,correction,pins,h) {
  const out={schema:"hepta.continuous-latent-abstraction-root-review.v1",complete:false,checks:0,first_error:null,
    original_entry_replays:0,H:0,Rust:0,Reader:0,model:0,owner:0,new_model_samples:0,
    reference:{method:"own rational arithmetic, factorial-128 exponential and alternate Mobius form",exp_terms:0,flow_checks:0,arithmetic_ops:0,max_bits:0},corrected_proof:null};
  const need=(v,s)=>{out.checks++;if(out.checks>10000||!v)throw Error(s);};
  const abs=x=>x<0n?-x:x;
  function R(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}
    out.reference.arithmetic_ops++;if(out.reference.arithmetic_ops>100000)throw Error("arithmetic cap");
    let a=abs(n),b=d;while(b){const t=a%b;a=b;b=t;}n/=a;d/=a;
    const bits=Math.max(abs(n).toString(2).length,d.toString(2).length);out.reference.max_bits=Math.max(out.reference.max_bits,bits);
    if(bits>16384)throw Error("rational bit cap");return {n,d};}
  const add=(a,b)=>R(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>R(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),
    mul=(a,b)=>R(a.n*b.n,a.d*b.d),div=(a,b)=>R(a.n*b.d,a.d*b.n),cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0,
    rd=x=>R(x[0],x[1]),pk=x=>[String(x.n),String(x.d)],point=x=>[x,x],iv=x=>x.map(rd);
  const eq=(a,b,s)=>need(cmp(a,b)===0,s),same=(a,b,s)=>need(JSON.stringify(a)===JSON.stringify(b),s);
  const contains=(outer,inner,s)=>need(cmp(outer[0],inner[0])<=0&&cmp(inner[1],outer[1])<=0,s);
  const one=R(1n),zero=R(0n),four=R(4n),Q=1n<<32n,G=1n<<96n;
  const em=new Map();
  function exponential(u){const key=pk(u).join("/");if(em.has(key))return em.get(key);
    let pow=one,fac=one,sum=one;
    for(let i=1n;i<=128n;i++){pow=mul(pow,u);fac=mul(fac,R(i));sum=add(sum,div(pow,fac));out.reference.exp_terms++;}
    const next=div(mul(pow,u),mul(fac,R(129n))),upper=add(sum,div(next,sub(one,div(u,R(130n)))));
    const e=[sum,upper];em.set(key,e);return e;}
  function flow(e,y){const d=sub(four,mul(sub(e,one),y));need(cmp(d,zero)>0,"positive alternate denominator");
    return add(R(-4n),div(mul(four,add(y,four)),d));}
  function grid(x,ceil){const n=x.n*G,d=x.d;let k=n/d;if(n<0n&&n%d!==0n)k--;if(ceil&&n%d!==0n)k++;return R(k,G);}
  const expFor=p=>exponential(R(4n*Q-BigInt(p[0])-BigInt(p[1]),1n<<38n));
  const flowI=(p,input)=>{const e=expFor(p);return [grid(flow(e[1],input[0]),false),grid(flow(e[0],input[1]),true)];};
  const mix=(l,r)=>[0,1].map(i=>div(add(l[i],mul(R(2n),r[i])),R(3n)));
  const select=xs=>{const wins=[];xs.forEach((a,i)=>{if(xs.every((b,j)=>i===j||cmp(a[0],b[1])>0))wins.push(i);});need(wins.length<=1,"unique strict choice");return wins.length?wins[0]:null;};
  try {
    for(const [label,obj,text] of [["source",source,pins.source_text],["actual",actual,pins.actual_text],["correction",correction,pins.correction_text]]) {
      need(h.utf8(text).length===pins[label].bytes,label+" bytes");need(h.sha256(h.utf8(text))===pins[label].sha256,label+" sha256");
      need(obj.files.length===obj.manifest.length,label+" manifest size");const seen=new Set();
      for(const f of obj.files){need(!seen.has(f.path),label+" unique path");seen.add(f.path);
        const m=obj.manifest.find(x=>x.path===f.path);need(!!m,label+" manifest member");
        need(h.utf8(f.content).length===m.bytes&&h.sha256(h.utf8(f.content))===m.sha256,label+" member identity "+f.path);}
    }
    const sm=Object.fromEntries(source.files.map(f=>[f.path,f.content])),am=Object.fromEntries(actual.files.map(f=>[f.path,f.content])),
      cm=Object.fromEntries(correction.files.map(f=>[f.path,f.content]));
    for(const [p,c] of Object.entries(sm))need(am[p]===c,"actual retains original "+p);
    need(cm["parent/THEORY_AND_SCOPE_ZH.md"]===sm["THEORY_AND_SCOPE_ZH.md"],"correction parent exact");
    const parent=cm["parent/THEORY_AND_SCOPE_ZH.md"].split("\n"),patch=cm["PROOF_CORRECTION.patch"].split("\n"),rebuilt=[];let cursor=0,hunks=0,added=0,removed=0;
    for(let i=0;i<patch.length;i++)if(patch[i].startsWith("@@")){
      const match=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@/.exec(patch[i]);need(!!match,"patch header");
      const start=Number(match[1])-1;need(start>=cursor,"nonoverlap hunks");rebuilt.push(...parent.slice(cursor,start));cursor=start;
      let oldN=0,newN=0;hunks++;
      while(i+1<patch.length&&!patch[i+1].startsWith("@@")){const line=patch[i+1];if(line===""&&i+2===patch.length){i++;break;}i++;
        const k=line[0],v=line.slice(1);need(k===" "||k==="+"||k==="-","patch line");
        if(k!="+"){need(parent[cursor]===v,"patch original exact");cursor++;oldN++;}
        if(k!="-"){rebuilt.push(v);newN++;}
        if(k==="+")added++;if(k==="-")removed++;}
      need(oldN===Number(match[2])&&newN===Number(match[4]),"patch hunk counts");
    }
    rebuilt.push(...parent.slice(cursor));need(rebuilt.join("\n")===cm["candidate/THEORY_AND_SCOPE_ZH.md"],"patch output exact");
    need(hunks===2&&added===4&&removed===2,"correction only declared hunks");
    const corrected=cm["candidate/THEORY_AND_SCOPE_ZH.md"];
    for(const term of ["L_h d_sup/v","L_h ε<m","L_h ε/v≤r","已接受的数学 Q48 / DAG 参考"])need(corrected.includes(term),"correction wording "+term);
    const ce=R(1n,16n),Lh=R(2n),v=R(2n);eq(div(mul(Lh,ce),v),ce,"correct transversal bound sharp");
    need(cmp(div(ce,v),ce)<0,"old missing-factor bound fails");need(cmp(mul(Lh,ce),R(1n,2n))<0,"strict external margin");need(cmp(div(mul(Lh,ce),v),R(1n,4n))<=0,"crossing window");
    out.corrected_proof={hunks,added,removed,general_time_bound:"L_h * d_sup / v",original_fixture_entry_replays:0};
    const plan=JSON.parse(am["FIXED_PLAN.json"]),result=JSON.parse(am["actual/RESULT.json"]),execution=JSON.parse(am["actual/EXECUTION.json"]);
    need(plan.actual===null,"plan frozen before execution");need(result.complete&&result.first_error===null&&execution.entry_attempts===1&&execution.complete,"one complete original entry");
    need(result.verification.complete&&result.verification.checks===352&&result.verification.reference_flows===15,"original independent check totals");
    for(const k of ["H","Rust","Reader","model","owner","new_training_candidates","RNG","old_fixture_entries"])need(result.scope[k]===0,"original scope "+k);
    need(h.sha256(h.utf8(am["actual/RESULT.json"]))===execution.result.sha256,"result digest");
    const core=result.core,flows=new Map(core.flows.map(f=>[f.tag,f]));need(flows.size===15&&core.flow_attempts===15&&core.flow_returns===15&&core.pending===null,"all fifteen original flows");
    const cases=core.cases;need(cases.length===5,"five cases");same(cases.map(c=>c.id),plan.cases,"case order");
    const px=plan.inputs.production_profile,P0=[0,0],PL=[4294967296,4294967296],PR=[-4294967296,-4294967296];
    same(px.P_zero,P0,"P0");same(px.P_low_a,PL,"PL");same(px.P_high_a,PR,"PR");
    const vals=new Map(),refs=new Map();
    for(const [tag,f] of flows){need(f.duration===1,"duration "+tag);const input=iv(f.mean),actualI=iv(f.value),ref=flowI(f.p,input);
      need(cmp(input[0],R(-4n))>=0&&cmp(input[1],zero)<=0&&cmp(input[0],input[1])<=0,"mean domain "+tag);
      contains(actualI,ref,"128-term reference nested "+tag);out.reference.flow_checks++;vals.set(tag,actualI);refs.set(tag,ref);
      const saved=result.verification.flow_references.find(x=>x.tag===tag);need(!!saved,"saved independent reference "+tag);contains(iv(saved.value),ref,"128 inside saved 64 "+tag);}
    const expectMean=(tag,p,x)=>{same(flows.get(tag).p,p,"flow P "+tag);iv(flows.get(tag).mean).forEach((y,i)=>eq(y,x[i],"exact expected mean "+tag));};
    for(const [tag,y] of [["reset.true",zero],["reset.abstract",R(-4n)],["reset.safe",R(-2n)],["path.true",R(-4n)],["path.abstract",zero],["state.C0",R(-1n)],["state.C1",R(-2n)]])expectMean(tag,P0,point(y));
    expectMean("state.P_low",PL,point(R(-1n)));expectMean("state.P_high",PR,point(R(-1n)));
    const eps=rd(plan.inputs.epsilon),reset=cases[0],path=cases[1],alias=cases[2],pos=cases[3],strip=cases[4];
    eq(eps,R(1n,1048576n),"fixed epsilon");eq(rd(reset.TV),one,"nonatomic TV");eq(rd(reset.W1),div(eps,R(2n)),"continuous reset W1");
    eq(rd(reset.boundary_cross_probability),one,"reset crossing mass");eq(rd(reset.utility_gap),four,"reset utility gap");
    need(reset.true_selected===select([vals.get("reset.true"),vals.get("reset.safe")])&&reset.true_selected===0,"reset true action");
    need(reset.abstract_selected===select([vals.get("reset.abstract"),vals.get("reset.safe")])&&reset.abstract_selected===1,"reset abstract reversal");
    same(path.times,plan.inputs.first_passage.times,"path same knots");
    same(path.true_path.map(x=>pk(rd(x))),[eps,neg(eps),eps].map(pk),"true complete path");same(path.abstract_path.map(x=>pk(rd(x))),[eps,eps,eps].map(pk),"abstract complete path");
    eq(rd(path.endpoint_distance),zero,"same endpoint");eq(rd(path.path_sup_distance),mul(R(2n),eps),"sup path distance");
    need(path.true_hit&&!path.abstract_hit,"path first-passage classification");
    need(path.true_selected===select([vals.get("path.true"),vals.get("reset.safe")])&&path.true_selected===1,"true path action");
    need(path.abstract_selected===select([vals.get("path.abstract"),vals.get("reset.safe")])&&path.abstract_selected===0,"abstract path action");
    const pSafe=point(R(-17n,16n)),cSafe0=point(R(-19n,18n)),cSafe1=point(R(-37n,18n));
    need(alias.P_low_selected===select([vals.get("state.P_low"),pSafe])&&alias.P_low_selected===0,"P low choice");
    need(alias.P_high_selected===select([vals.get("state.P_high"),pSafe])&&alias.P_high_selected===1,"P high choice");
    need(alias.C0_selected===select([vals.get("state.C0"),cSafe0])&&alias.C0_selected===0,"C0 choice");
    need(alias.C1_selected===select([vals.get("state.C1"),cSafe1])&&alias.C1_selected===1,"C1 choice");
    need(new Set(Object.values(alias.full_state_keys)).size===5,"five full states");
    for(const [name,key] of Object.entries(alias.full_state_keys))same(JSON.parse(key),alias.states[name],"full state key "+name);
    need(alias.clock_comparison_status==="incompatible_actions"&&!alias.states.expired.legal.includes("delay")&&alias.states.C0.legal.includes("delay"),"clock changes menu");
    const mt=R(-61n,48n),ma=R(-81n,64n),error=sub(ma,mt),leftP=R(1n,3n),rightP=R(2n,3n);
    eq(rd(pos.exact_integrals.second_moment),div(add(add(R(1n,16n),R(3n,16n)),R(9n,16n)),R(3n)),"uniform exact second moment");
    eq(rd(pos.exact_integrals.abstract_second_moment),div(add(R(9n,64n),R(25n,64n)),R(2n)),"midpoint second moment");
    eq(error,R(1n,192n),"exact abstraction error");
    for(const [name,m] of [["true",mt],["abstract",ma]]) {
      expectMean("positive."+name+".left",PL,point(m));expectMean("positive."+name+".right",PR,point(m));
      expectMean("positive."+name+".root",P0,mix(vals.get("positive."+name+".left"),vals.get("positive."+name+".right")));
      const recursive=flowI(P0,mix(refs.get("positive."+name+".left"),refs.get("positive."+name+".right")));
      contains(vals.get("positive."+name+".root"),recursive,"independent full DAG "+name);
    }
    eq(rd(pos.coupling.W1),R(1n,16n),"positive W1");eq(rd(pos.coupling.L),R(3n,2n),"positive Lipschitz");eq(rd(pos.coupling.local_bound),R(3n,32n),"positive local bound");
    const er=iv(pos.operator_bounds.root),el=iv(pos.operator_bounds.left),eh=iv(pos.operator_bounds.right);
    [er,el,eh].forEach((e,i)=>contains(e,expFor([P0,PL,PR][i]),"operator independent exponential"));
    const wl=mul(er[1],leftP),wr=mul(er[1],rightP),omega=add(mul(wl,el[1]),mul(wr,eh[1])),wrong=mul(wr,eh[1]);
    for(const [name,x] of [["left",wl],["right",wr],["shared_terminal",omega],["wrong_last_incoming_only",wrong],["coarse_root_bound",mul(omega,R(3n,32n))],["exact_mean_root_bound",mul(omega,error)]])eq(rd(pos.transport[name]),x,"DAG transport "+name);
    const tr=vals.get("positive.true.root"),ar=vals.get("positive.abstract.root"),gap=[sub(ar[0],tr[1]),sub(ar[1],tr[0])];
    iv(pos.root_gap).forEach((x,i)=>eq(x,gap[i],"root gap endpoint"));
    need(cmp(gap[0],mul(wrong,error))>0,"last incoming loses true gap");
    need(cmp(gap[1],add(mul(omega,error),add(sub(tr[1],tr[0]),sub(ar[1],ar[0]))))<=0,"complete weighted bound contains gap");
    const coarse=mul(omega,R(3n,32n)),expanded=[sub(ar[0],coarse),add(ar[1],coarse)],others=plan.inputs.positive.other_menu_values.map(x=>point(rd(x)));
    contains(expanded,tr,"expanded abstraction includes true");iv(pos.expanded_abstract_root).forEach((x,i)=>eq(x,expanded[i],"robust enclosure"));
    for(const [name,x] of [["true_selected",tr],["abstract_selected",ar],["robust_selected",expanded]])need(pos[name]===0&&select([x,...others])===0,"five-action strict "+name);
    const W=R(1n,1024n),radius=R(1n,32n),beta=add(radius,div(W,radius));
    eq(rd(strip.W1),W,"strip W1");eq(rd(strip.boundary_mass_upper),radius,"uniform strip probability");
    eq(rd(strip.markov_tail_upper),div(W,radius),"same-coupling Markov");eq(rd(strip.cross_probability_upper),beta,"strip crossing bound");
    eq(rd(strip.jump_augmented_mean_bound),add(W,mul(R(2n),beta)),"strip jump-inclusive bound");
    eq(rd(strip.actual_cross_probability),zero,"midpoints preserve side");eq(rd(strip.true_mean),R(-5n,2n),"piecewise analytic mean");eq(rd(strip.grid_mean),R(-5n,2n),"piecewise midpoint mean");
    need(strip.finite_cells===512,"512 analytic bins, not samples");
    need(out.reference.exp_terms===384&&out.reference.flow_checks===15,"fixed independent work");
    out.root_gap=gap.map(pk);out.complete=true;
  }catch(e){out.first_error=String(e&&e.message||e);}
  return out;
}
return {verifyContinuousCoupling};
