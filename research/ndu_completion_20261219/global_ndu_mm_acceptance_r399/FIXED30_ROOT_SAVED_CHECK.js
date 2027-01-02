function validateSavedLocal30(raw) {
  const packet = JSON.parse(raw), checks = [], rows = [];
  function check(name, value) { if (!value) throw Error(name); checks.push(name); }
  function abs(x) { return x < 0n ? -x : x; }
  function F(n, d=1n) { check("positive rational denominator",d>0n); let a=abs(n),b=d; while(b){const t=a%b;a=b;b=t;} return {n:n/a,d:d/a}; }
  function hx(s) { if(typeof s!=="string"||!/^[-]?0x[0-9a-f]+$/.test(s))throw Error("exact hex"); return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s); }
  function read(x) { if(x?.type!=="Fraction")throw Error("Fraction wire required"); return F(hx(x.numerator_hex),hx(x.denominator_hex)); }
  function add(a,b){return F(a.n*b.d+b.n*a.d,a.d*b.d);}
  function neg(a){return F(-a.n,a.d);}
  function sub(a,b){return add(a,neg(b));}
  function mul(a,b){return F(a.n*b.n,a.d*b.d);}
  function div(a,b){if(b.n<=0n)throw Error("positive divisor");return F(a.n*b.d,a.d*b.n);}
  function sq(a){return mul(a,a);}
  function cmp(a,b){const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;}
  function equal(a,b){return cmp(a,b)===0;}
  function frac(a){return a.n.toString()+"/"+a.d.toString();}
  function utf8len(s){let n=0;for(const c of s){const k=c.codePointAt(0);n+=k<128?1:k<2048?2:k<65536?3:4;}return n;}
  const files=new Map();
  for(const f of packet.files){check("unique member "+f.path,!files.has(f.path));check("member bytes "+f.path,utf8len(f.content)===f.bytes);files.set(f.path,f.content);}
  check("complete 86 members",files.size===86);
  check("complete original byte count",packet.files.reduce((s,f)=>s+f.bytes,0)===1322925);
  const get=name=>{if(!files.has(name))throw Error("missing "+name);return JSON.parse(files.get(name));};
  const parent=get("LAUNCHER_RESULT.json"),worker=get("WORKER_RESULT.json");
  check("original terminal exit",packet.external_originals.terminal.exit_code===0);
  check("parent and child actual success",parent.passed===true&&parent.child.terminal_known===true&&parent.child.exit_code===0&&worker.passed===true);
  check("first and secondary errors absent",parent.first_error===null&&worker.first_error===null&&parent.secondary_errors.length===0&&worker.secondary_errors.length===0);
  check("source before after equal",files.get("SOURCES.before.json")===files.get("SOURCES.after.json"));
  check("python before after equal",files.get("PYTHON.before.json")===files.get("PYTHON.after.json"));
  const zero=F(0n),one=F(1n),two=F(2n),normal=[0,1,2,3,4,5,6,7,10,11,27,28,29],holds=[8,9];
  let opTotal=0n,returned=0,refused=0;
  function count(w){if(w?.type!=="int"||!/^[0-9]+$/.test(w.decimal))throw Error("nonnegative typed operation count");return BigInt(w.decimal);}
  function law(w,b,eta,scale) {
    const f=w.fields,mode=f.contract.fields.cost_mode.value;
    check("declared objective matches cost mode",f.contract.fields.family.value===(mode==="subtract_declared_fees"?"global_terminal_ndu":mode==="excluded_side_ledger"?"global_terminal_empirical_quality":null));
    let mass=0n,ys=[];
    for(const a of f.atoms.items){
      const row=a.fields,n=BigInt(row.count.decimal),fees=mode==="subtract_declared_fees"?row.fees.items.map(read):[];
      check("nonnegative count",n>=0n);
      let y=read(row.terminal);if(mode==="subtract_declared_fees")for(const c of fees)y=sub(y,c);
      else check("explicit quality-only cost mode",mode==="excluded_side_ledger");
      ys.push({n,y});mass+=n;
    }
    check("positive total mass",mass>0n);
    let mu=zero,q=zero,g=zero;
    for(const {n,y} of ys){const p=F(n,mass);mu=add(mu,mul(p,y));q=add(q,mul(p,sq(y)));g=add(g,mul(p,sub(y,mul(div(b,mul(two,scale)),sq(sub(y,eta))))));}
    return {mu,q,v:sub(q,sq(mu)),g,error:read(f.evaluation_error.fields.bound)};
  }
  for(let i=0;i<30;i++){
    const stem="calls/"+String(i).padStart(2,"0"),input=get(stem+".INPUT.json"),outcome=get(stem+".OUTCOME.json"),j=outcome.journal;
    const ops=j.combined_checked_operations?count(j.combined_checked_operations):count(j.checked_operations)+(j.core_entered===true?count(j.core_journal.checked_operations):0n);opTotal+=ops;
    if(!outcome.returned){refused++;check("expected refusal index "+i,i>=12&&i<=26);check("retained first refusal "+i,j.status==="REFUSED"&&j.first_error!==null);check("core refusal phase "+i,Boolean(j.core_entered)===(i===21));rows.push({index:i,status:"REFUSED",first_error:j.first_error});continue;}
    returned++;check("complete return "+i,j.status==="COMPLETE");
    const result=outcome.result;
    for(const flag of ["actual_coverage_admitted","cost_ledger_admitted","policy_activation","parameter_update_performed","global_policy_optimum_claimed","output_mixing_performed"])check("scope "+i+" "+flag,result[flag]===false);
    if(holds.includes(i)){check("unknown stays before core "+i,result.decision==="KEEP_UNRESOLVED"&&!j.core_entered);rows.push({index:i,status:"UNKNOWN_HOLD"});continue;}
    check("normal core menu "+i,normal.includes(i)&&j.core_entered===true&&j.core_returned===true);
    const p=input.parameters.fields,b=read(p.beta),delta=read(p.delta),eta=read(p.eta),scale=read(p.scale),threshold=read(p.threshold);
    const old=law(input.baseline,b,eta,scale),next=law(input.candidate,b,eta,scale),rr=p.baseline_root.items.map(read),target=add(one,div(old.v,delta));
    check("root enclosure "+i,cmp(sq(rr[0]),target)<=0&&cmp(sq(rr[1]),target)>=0&&cmp(rr[0],rr[1])<=0);
    const ra=sq(sub(scale,rr[0])),rb=sq(sub(scale,rr[1]));
    const gap=mul(div(b,mul(two,scale)),add(sq(sub(eta,old.mu)),mul(delta,cmp(ra,rb)>0?ra:rb)));
    const dg=sub(next.g,old.g),lower=sub(sub(sub(dg,old.error),next.error),gap),surplus=sub(lower,threshold),core=result.core_result;
    check("independent per-atom G difference "+i,core.surrogate_G_difference.items.every(x=>equal(read(x),dg)));
    check("independent anchor gap "+i,equal(read(core.baseline_actual_anchor_gap_upper),gap));
    check("independent gain lower "+i,equal(read(core.actual_J_gain_lower),lower));
    check("strict threshold "+i,equal(read(core.surplus_above_threshold),surplus)&&core.accepted_under_declared_assumptions===(surplus.n>0n));
    check("advice remains advisory "+i,result.decision===(surplus.n>0n?"CANDIDATE_MATHEMATICAL_ADVICE":"KEEP_NOT_CERTIFIED"));
    rows.push({index:i,status:"CORE_COMPLETE",gain_lower:frac(lower),surrogate_difference:frac(dg),baseline_gap_upper:frac(gap),accept_advice:surplus.n>0n,parameter_freeze:j.parameter_freeze});
  }
  check("complete return/refusal count",returned===15&&refused===15);
  check("saved operation total",opTotal===2869n);
  const row=i=>rows.find(r=>r.index===i);
  check("common random fee reverses ordering",row(6).gain_lower==="5/96"&&row(7).gain_lower==="-1/16");
  check("identity variations preserve number",[27,28,29].every(i=>row(i).gain_lower==="63/1024"));
  check("candidate/execution identity freeze differs",new Set([27,28,29].map(i=>row(i).parameter_freeze)).size===3);
  return {schema:"hepta.cell-mm.fixed30.root-saved-independent.v1",status:"PASS",source_actual_blob:"4888fdca8d14719a4a0da9f80858841dee1db1f6",checks:checks.length,rows,checks_complete:checks,arithmetic:"exact BigInt fractions; direct per-atom quadratic utility, not candidate kernel",member_sha256_recomputed:false,member_bytes_and_complete_original_count_checked:true,model_calls:0,candidate_comparisons:0,H_calls:0,Rust_calls:0,native_calls:0,actual_coverage_admitted:false,cost_ledger_admitted:false,policy_activation:false};
}
