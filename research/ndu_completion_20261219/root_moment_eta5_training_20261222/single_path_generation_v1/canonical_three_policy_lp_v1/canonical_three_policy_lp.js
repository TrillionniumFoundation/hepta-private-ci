"use strict";
/* Pure saved-catalog arithmetic; no model, exp/log, RNG, host or external LP. */
function makeCanonicalThreePolicyLP() {
  const G=1n<<160n, IDS=[1059,205], POLICIES=["initial_baseline","mean600","full_root600"];
  const PROFILE="hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1";
  const KEYS=["canonical_freeze_sha256","input_archive_sha256","public_sha256","target_sha256","label_sha256"];
  const METRICS=["moment","negative_quality","pixel","raw_linear_mac"];
  function worker() {
    const work={integer_calls:0,parses:0,vertex_pairs:0,dual_pairs:0,row_checks:0,
      max_bits:0,phase:"admission",complete:false,first_error:null,
      model_calls:0,exp_calls:0,log_calls:0,external_solver_calls:0};
    function need(ok,code){if(!ok)throw Error(code);}
    function bits(n){return n===0n?0:(n<0n?-n:n).toString(2).length;}
    function charge(){need(work.integer_calls<200000,"integer_call_cap");work.integer_calls++;}
    function checked(n){const b=bits(n);need(b<=8192,"integer_bit_cap");work.max_bits=Math.max(work.max_bits,b);return n;}
    function add(a,b){charge();need(Math.max(bits(a),bits(b))+1<=8192,"add_preflight");return checked(a+b);}
    function neg(a){charge();return checked(-a);}
    function sub(a,b){return add(a,neg(b));}
    function mul(a,b){charge();need(a===0n||b===0n||bits(a)+bits(b)<=8192,"mul_preflight");return checked(a*b);}
    function floor(a,b){charge();need(b>0n,"positive_divisor");let q=a/b;if(a%b<0n)q--;return checked(q);}
    function ceil(a,b){return neg(floor(neg(a),b));}
    function hx(n){return n<0n?"-0x"+(-n).toString(16):"0x"+n.toString(16);}
    function readHex(s,limit=3584){
      work.parses++;need(work.parses<=256,"parse_cap");
      need(typeof s==="string"&&s.length<=900&&/^-?0x(?:0|[1-9a-f][0-9a-f]*)$/.test(s),"canonical_hex");
      const n=s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);need(hx(n)===s&&bits(n)<=limit,"hex_bit_range");return checked(n);
    }
    function readDec(s){work.parses++;need(work.parses<=256&&typeof s==="string"&&s.length<=64&&/^(?:0|[1-9][0-9]*)$/.test(s),"moment_decimal");return checked(BigInt(s));}
    function rat(n,d){need(d>0n,"ratio_denominator");return {numerator_hex:hx(n),denominator_hex:hx(d)};}
    function ratio(r,lo,hi){
      need(r&&typeof r==="object","ratio_record");const n=readHex(r.numerator_hex),d=readHex(r.denominator_hex);
      need(d>0n&&mul(BigInt(lo),d)<=n&&n<=mul(BigInt(hi),d),"metric_range");return [n,d];
    }
    function moment(r){
      need(r&&r.denominator_power===160,"moment_grid");const l=readDec(r.lo),u=readDec(r.hi);
      need(0n<l&&l<=u&&u<(1n<<164n),"positive_moment_range");return [l,u];
    }
    function gridDiff(n,b){
      const numerator=sub(mul(n[0],b[1]),mul(b[0],n[1])),denominator=mul(n[1],b[1]);
      const z=mul(numerator,G);return [floor(z,denominator),ceil(z,denominator)];
    }
    function digest(s){return typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);}
    function build(catalog,expected){
      const encoded=JSON.stringify([catalog,expected]);need(/^[\x00-\x7f]*$/.test(encoded)&&encoded.length<=65536,"input_ascii_size");
      need(catalog&&expected&&catalog.schema==="hepta.canonical-three-policy-catalog.v1"&&
        expected.schema==="hepta.canonical-three-policy-plan.v1","catalog_schema");
      need(["synthetic","saved-canonical"].includes(expected.scope)&&catalog.scope===expected.scope,"scope");
      need(catalog.profile===PROFILE&&catalog.result_sha256===expected.result_sha256&&
        catalog.projection_sha256===expected.projection_sha256&&digest(expected.result_sha256)&&digest(expected.projection_sha256),"source_pins");
      need(Array.isArray(expected.contexts)&&expected.contexts.length===2&&Array.isArray(expected.law_sha256)&&
        expected.law_sha256.length===6&&Array.isArray(catalog.groups)&&catalog.groups.length===6,"six_groups");
      const parsed=[];
      for(let a=0;a<3;a++){
        parsed[a]=[];
        for(let x=0;x<2;x++){
          const r=catalog.groups[2*a+x],b=expected.contexts[x];
          need(b&&b.index===x&&b.identity===IDS[x]&&Number.isInteger(b.label)&&0<=b.label&&b.label<10,"expected_context");
          need(r&&r.schema==="hepta.canonical-reward.context.v1"&&r.profile===PROFILE&&r.policy===POLICIES[a]&&
            r.index===x&&r.identity===IDS[x]&&r.label===b.label&&r.eta===5,"policy_context_order");
          need(r.binding&&r.binding.index===x&&r.binding.identity===IDS[x]&&
            KEYS.every(k=>digest(b[k])&&r.binding[k]===b[k])&&digest(expected.law_sha256[2*a+x])&&
            r.binding.law_sha256===expected.law_sha256[2*a+x],"context_binding");
          need(r.fee&&r.fee.numerator===5902958103587057&&r.fee.denominator==="1180591620717411303424"&&
            r.fee.source_literal==="5e-6"&&r.fee.intermediate_rounding===false,"fee");
          need(r.probability_normalized===true&&Number.isInteger(r.positive_leaves)&&1<=r.positive_leaves&&r.positive_leaves<=320&&
            r.mass_denominator_hex==="0x1"+"0".repeat(52),"complete_law_summary");
          need(r.known_linear_path_budget_pass===true&&r.known_linear_expected_budget_pass===true&&
            Number.isInteger(r.maximum_observed_path_linear_mac)&&0<=r.maximum_observed_path_linear_mac&&r.maximum_observed_path_linear_mac<=18000,"linear_path_budget");
          need(r.total_physical_cost===null&&r.physical_budget_pass===null&&r.decoder_cost===null,"physical_unknown_preserved");
          const e=r.expectations;need(e&&typeof e==="object","expectations");
          const nq=ratio(e.negative_quality,-1,0),p=ratio(e.pixel,0,1),c=ratio(e.raw_linear_mac,0,18000),cn=ratio(e.normalized_linear_mac,0,1);
          need(mul(c[0],cn[1])===mul(18000n,mul(cn[0],c[1])),"raw_normalized_join");
          parsed[a][x]={m:moment(r.reward_moment160),f:[nq,p,c]};
        }
      }
      const delta=[];
      for(let a=0;a<2;a++){delta[a]=[];for(let x=0;x<2;x++){
        const n=parsed[a+1][x],b=parsed[0][x];
        delta[a][x]=[[sub(n.m[0],b.m[1]),sub(n.m[1],b.m[0])],...n.f.map((f,j)=>gridDiff(f,b.f[j]))];
      }}
      function bound(k){
        const rows=[{name:"u_nonnegative",a:-1n,b:0n,c:0n},{name:"v_nonnegative",a:0n,b:-1n,c:0n},{name:"simplex_sum",a:1n,b:1n,c:1n}];
        for(let j=0;j<4;j++)for(let x=0;x<2;x++){
          const co=a=>add(mul(513n,delta[a][x][j][k]),mul(511n,delta[a][1-x][j][k]));
          rows.push({name:METRICS[j]+"/"+IDS[x],a:co(0),b:co(1),c:0n});
        }
        const d=[add(delta[0][0][0][k],delta[0][1][0][k]),add(delta[1][0][0][k],delta[1][1][0][k])];
        need(rows.every(r=>bits(r.a)<186&&bits(r.b)<186)&&d.every(z=>bits(z)<166),"matrix_bit_bound");
        return {rows,d};
      }
      return {parsed,lower:bound(0),upper:bound(1)};
    }
    function det(a,b,c,d){return sub(mul(a,d),mul(b,c));}
    function residual(r,p){work.row_checks++;need(work.row_checks<=4096,"row_check_cap");return sub(add(mul(r.a,p.n[0]),mul(r.b,p.n[1])),mul(r.c,p.d));}
    function obj(d,p){return add(mul(d[0],p.n[0]),mul(d[1],p.n[1]));}
    function compare(n,d,m,e){const z=sub(mul(n,e),mul(m,d));return z<0n?-1:z>0n?1:0;}
    function verifyLP(lp,p,l,claim){
      need(p.d>0n&&l.d>0n&&p.n.length===2&&l.n.length===11,"certificate_shape");
      const residuals=lp.rows.map(r=>residual(r,p));need(residuals.every(z=>z<=0n),"primal_rows");
      need(l.n.every(z=>z>=0n),"dual_nonnegative");
      let s0=mul(lp.d[0],l.d),s1=mul(lp.d[1],l.d),dual=0n;
      for(let i=0;i<11;i++){
        s0=add(s0,mul(lp.rows[i].a,l.n[i]));s1=add(s1,mul(lp.rows[i].b,l.n[i]));dual=add(dual,mul(lp.rows[i].c,l.n[i]));
      }
      need(s0===0n&&s1===0n,"dual_stationarity");
      const objective=obj(lp.d,p);need(add(mul(objective,l.d),mul(dual,p.d))===0n,"duality_gap");
      if(claim){
        const n=readHex(claim.numerator_hex,8192),d=readHex(claim.denominator_hex,8192);
        need(d>0n&&compare(objective,mul(p.d,2n*G),n,d)===0,"claimed_objective");
      }
      return {objective,residuals};
    }
    function solveLP(lp,label){
      work.phase=label;const trials=[];let best=null,bestObjective=null;
      for(let i=0;i<11;i++)for(let j=i+1;j<11;j++){
        work.vertex_pairs++;need(work.vertex_pairs<=110,"vertex_pair_cap");const a=lp.rows[i],b=lp.rows[j];
        let d=det(a.a,a.b,b.a,b.b);
        if(d===0n){trials.push({rows:[i,j],status:"parallel"});continue;}
        let n=[det(a.c,a.b,b.c,b.b),det(a.a,a.c,b.a,b.c)];
        if(d<0n){d=neg(d);n=n.map(neg);}const p={n,d},bad=[];
        for(let r=0;r<11;r++)if(residual(lp.rows[r],p)>0n)bad.push(r);
        if(bad.length){trials.push({rows:[i,j],status:"infeasible",violated:bad});continue;}
        const value=obj(lp.d,p);trials.push({rows:[i,j],status:"feasible",point:n.map(z=>rat(z,d)),objective:rat(value,mul(2n*G,d))});
        let order=best?compare(value,d,bestObjective,best.d):-1;
        if(best&&order===0)order=compare(n[0],d,best.n[0],best.d)||compare(n[1],d,best.n[1],best.d);
        if(order<0){best={n,d,basis:[i,j]};bestObjective=value;}
      }
      need(best!==null,"baseline_vertex_missing");
      const tight=lp.rows.map(r=>residual(r,best)===0n);let dual=null;
      for(let i=0;i<11;i++)for(let j=i+1;j<11;j++){
        work.dual_pairs++;need(work.dual_pairs<=110,"dual_pair_cap");
        if(dual||!tight[i]||!tight[j])continue;
        const a=lp.rows[i],b=lp.rows[j];let d=det(a.a,a.b,b.a,b.b);if(d===0n)continue;
        let n0=sub(mul(b.a,lp.d[1]),mul(b.b,lp.d[0])),n1=sub(mul(a.b,lp.d[0]),mul(a.a,lp.d[1]));
        if(d<0n){d=neg(d);n0=neg(n0);n1=neg(n1);}if(n0<0n||n1<0n)continue;
        const n=Array(11).fill(0n);n[i]=n0;n[j]=n1;dual={n,d,basis:[i,j]};
      }
      need(dual!==null,"dual_certificate_missing");
      const checked=verifyLP(lp,best,dual,null);
      return {point:best,dual,objective:checked.objective,residuals:checked.residuals,
        certificate:{point:{numerators_hex:best.n.map(hx),denominator_hex:hx(best.d)},dual:{numerators_hex:dual.n.map(hx),denominator_hex:hx(dual.d)},
          claimed_objective:rat(checked.objective,mul(2n*G,best.d))},
        rows:lp.rows.map(r=>({name:r.name,a_hex:hx(r.a),b_hex:hx(r.b),rhs_hex:hx(r.c)})),objective_coefficients_hex:lp.d.map(hx),trials};
    }
    function ratioAt(parsed,p,weights){
      const moments=[];
      for(let a=0;a<3;a++)moments.push([add(mul(weights[0],parsed[a][0].m[0]),mul(weights[1],parsed[a][1].m[0])),
        add(mul(weights[0],parsed[a][0].m[1]),mul(weights[1],parsed[a][1].m[1]))]);
      const n0=sub(sub(p.d,p.n[0]),p.n[1]);need(n0>=0n,"simplex_ratio");
      const lo=[add(mul(n0,moments[0][1]),add(mul(p.n[0],moments[1][0]),mul(p.n[1],moments[2][0]))),mul(p.d,moments[0][1])];
      const hi=[add(mul(n0,moments[0][0]),add(mul(p.n[0],moments[1][1]),mul(p.n[1],moments[2][1]))),mul(p.d,moments[0][0])];
      need(lo[0]>0n&&hi[0]>0n&&lo[1]>0n&&hi[1]>0n&&compare(...lo,...hi)<=0,"ratio_order");return {lo,hi};
    }
    function gain(r){return {lower:rat(sub(r.hi[1],r.hi[0]),mul(5n,r.hi[1])),upper:rat(sub(r.lo[1],r.lo[0]),mul(5n,r.lo[0]))};}
    function cleanLP(s){return {rows:s.rows,objective_coefficients_hex:s.objective_coefficients_hex,trials:s.trials,certificate:s.certificate,exact_constraint_residuals_hex:s.residuals.map(hx)};}
    function finish(value){work.complete=true;work.phase="complete";value.work={...work};need(JSON.stringify(value).length<=1048576,"output_size");return value;}
    function fail(e){work.first_error=String(e&&e.message||e).slice(0,256);work.complete=false;return {status:"rejected",error:work.first_error,work:{...work}};}
    function run(catalogText,expectedText,certificateText,verifyOnly){
      try{
        need(typeof catalogText==="string"&&typeof expectedText==="string"&&
          (!verifyOnly||typeof certificateText==="string"),"JSON_text_inputs");
        const total=catalogText.length+expectedText.length+(verifyOnly?certificateText.length:0);
        need(total<=65536&&/^[\x00-\x7f]*$/.test(catalogText+expectedText+(verifyOnly?certificateText:"")),"input_ascii_size");
        const catalog=JSON.parse(catalogText),expected=JSON.parse(expectedText),data=build(catalog,expected);
        if(verifyOnly){
          const certificate=JSON.parse(certificateText);need(certificate&&typeof certificate==="object","certificate_object");
          work.phase="independent_certificate_verification";const verified={};
          for(const label of ["lower","upper"]){
            const c=certificate[label];need(c&&c.point&&c.dual&&c.claimed_objective,"certificate_fields");
            need(Array.isArray(c.point.numerators_hex)&&c.point.numerators_hex.length===2&&Array.isArray(c.dual.numerators_hex)&&c.dual.numerators_hex.length===11,"certificate_arrays");
            const p={n:c.point.numerators_hex.map(s=>readHex(s,8192)),d:readHex(c.point.denominator_hex,8192)};
            const l={n:c.dual.numerators_hex.map(s=>readHex(s,8192)),d:readHex(c.dual.denominator_hex,8192)};
            const v=verifyLP(data[label],p,l,c.claimed_objective);verified[label]=rat(v.objective,mul(2n*G,p.d));
          }
          return finish({status:"verified_bound_LP_certificates",objectives:verified,physical_budget_pass:null});
        }
        const lower=solveLP(data.lower,"optimistic_LP"),upper=solveLP(data.upper,"conservative_LP");
        const ln=lower.objective,ld=mul(2n*G,lower.point.d),un=upper.objective,ud=mul(2n*G,upper.point.d);
        need(compare(ln,ld,un,ud)<=0&&un<=0n,"nested_LP_order");
        const point=upper.point,n0=sub(sub(point.d,point.n[0]),point.n[1]);
        const uniform=ratioAt(data.parsed,point,[1n,1n]),vertices=[ratioAt(data.parsed,point,[513n,511n]),ratioAt(data.parsed,point,[511n,513n])];
        const worst={lo:vertices[0].lo,hi:vertices[0].hi};
        for(const r of vertices.slice(1)){if(compare(...r.lo,...worst.lo)>0)worst.lo=r.lo;if(compare(...r.hi,...worst.hi)>0)worst.hi=r.hi;}
        return finish({schema:"hepta.canonical-three-policy-LP.result.v1",status:"complete",
          scope:expected.scope,source:{result_sha256:expected.result_sha256,projection_sha256:expected.projection_sha256},
          context_ids:IDS.slice(),policy_order:POLICIES.slice(),profile:PROFILE,
          optimistic:cleanLP(lower),conservative:cleanLP(upper),lower_objective:rat(ln,ld),upper_objective:rat(un,ud),
          certified_objective_gap:rat(sub(mul(un,ld),mul(ln,ud)),mul(ud,ld)),
          weights:[n0,...point.n].map(n=>rat(n,point.d)),
          improvement_status:un<0n?"certified_strict_uniform_improvement":ln>=0n?"no_strict_uniform_improvement_in_catalog":"unresolved",
          uniform_ratio:{lower:rat(...uniform.lo),upper:rat(...uniform.hi)},uniform_CE_gain_bounds:gain(uniform),
          same_mu_vertices:vertices.map((r,i)=>({identity:IDS[i],ratio_lower:rat(...r.lo),ratio_upper:rat(...r.hi)})),
          worst_same_mu_ratio:{lower:rat(...worst.lo),upper:rat(...worst.hi)},worst_same_mu_CE_gain_bounds:gain(worst),
          hard_upper_numerators_hex:upper.residuals.slice(3).map(hx),hard_upper_denominator_hex:hx(mul(1024n*G,point.d)),
          complete_P1078_or_C512_certificate:null,root_ticket_implementation:null,physical_budget_pass:null,
          total_physical_cost:null,decoder_cost:null,NN_global_optimum:null,full_outer_acceptance:null});
      }catch(e){return fail(e);}
    }
    return {run};
  }
  return {solve:(catalogText,expectedText)=>worker().run(catalogText,expectedText,null,false),
    verify:(catalogText,expectedText,certificateText)=>worker().run(catalogText,expectedText,certificateText,true)};
}
