"use strict";

/*
 * Source-only mathematical admission rules.
 * No I/O, random source, model, policy execution, optimization or old oracle call.
 * Input is one bounded ASCII JSON string. Probabilistic/data premises are external.
 */
function crediblePortfolioRule(inputText) {
  const limits = Object.freeze({
    input_bytes: 2097152, bits: 4096, guards: 8000000,
    rational: 2000000, integer: 16000000, gcd: 16000000,
    comparisons: 2000000, prefix: 128
  });
  const work = {guards:0,rational:0,integer:0,gcd:0,comparisons:0,
    records:0,weighted_cells:0,nodes:0,edges:0,max_bits:0};
  const prefix = [];
  let phase = "admission";
  function need(ok, name) {
    work.guards++;
    if (work.guards > limits.guards) throw new Error("guard_budget");
    if (!ok) throw new Error(name);
  }
  function tick(k) {
    work[k]++;
    need(work[k] <= limits[k], k + "_budget");
  }
  function bits(x) {
    const b = (x < 0n ? -x : x).toString(2).length;
    work.max_bits = Math.max(work.max_bits, b);
    need(b <= limits.bits, "integer_bit_budget");
    return b;
  }
  function addi(a,b) {
    tick("integer");
    need(Math.max(bits(a),bits(b)) + 1 <= limits.bits, "add_bit_budget");
    const c=a+b; bits(c); return c;
  }
  function muli(a,b) {
    tick("integer");
    if (a===0n || b===0n) return 0n;
    need(bits(a)+bits(b) <= limits.bits, "multiply_bit_budget");
    const c=a*b; bits(c); return c;
  }
  function gcd(a,b) {
    a=a<0n?-a:a; b=b<0n?-b:b;
    while (b!==0n) {tick("gcd"); const t=a%b; a=b; b=t;}
    return a;
  }
  function rat(n,d=1n) {
    tick("rational"); bits(n); bits(d); need(d!==0n,"zero_denominator");
    if(d<0n){n=-n;d=-d;}
    const g=gcd(n,d); return {n:n/g,d:d/g};
  }
  const Z=rat(0n), O=rat(1n);
  function parse(s) {
    need(typeof s==="string" && s.length<=160 &&
      /^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_string");
    const a=s.split("/"), n=BigInt(a[0]), d=a.length===2?BigInt(a[1]):1n;
    need(bits(n)<=256 && bits(d)<=256,"input_rational_bits");
    return rat(n,d);
  }
  function put(a){return a.d===1n?a.n.toString():a.n.toString()+"/"+a.d.toString();}
  function add(a,b){return rat(addi(muli(a.n,b.d),muli(b.n,a.d)),muli(a.d,b.d));}
  function neg(a){return rat(-a.n,a.d);}
  function sub(a,b){return add(a,neg(b));}
  function mul(a,b){return rat(muli(a.n,b.n),muli(a.d,b.d));}
  function div(a,b){need(b.n!==0n,"divide_zero");return rat(muli(a.n,b.d),muli(a.d,b.n));}
  function cmp(a,b){tick("comparisons");const x=muli(a.n,b.d),y=muli(b.n,a.d);return x<y?-1:x>y?1:0;}
  function min(a,b){return cmp(a,b)<=0?a:b;}
  function max(a,b){return cmp(a,b)>=0?a:b;}
  function bounded(a,lo,hi,name){need(cmp(a,lo)>=0&&cmp(a,hi)<=0,name);return a;}
  function nat(x,lo,hi,name){need(Number.isSafeInteger(x)&&x>=lo&&x<=hi,name);return x;}
  function count(s){need(typeof s==="string"&&/^(0|[1-9][0-9]*)$/.test(s)&&s.length<=5,"count_string");const n=Number(s);return nat(n,0,65536,"count_range");}
  function id(s){need(typeof s==="string"&&/^[A-Za-z0-9_.-]{1,48}$/.test(s),"identifier");return s;}
  function ids(a,lo,hi,name){need(Array.isArray(a),"id_array");nat(a.length,lo,hi,name);a.forEach(id);need(new Set(a).size===a.length,"unique_ids");return a;}
  function note(x){need(prefix.length<limits.prefix,"prefix_budget");prefix.push(x);}
  function ceilDiv(a,b){need(a>=0n&&b>0n,"ceil_div_domain");tick("integer");return (a+b-1n)/b;}
  function ceilSqrt(a) {
    need(a>=0n,"sqrt_domain");
    if(a===0n)return 0n;
    let lo=0n,hi=1n<<BigInt(Math.ceil(bits(a)/2));
    while(lo<hi){tick("integer");const mid=(lo+hi)/2n;
      if(muli(mid,mid)>=a)hi=mid;else lo=mid+1n;}
    return lo;
  }
  function gridRadius(num,den,g) {
    const Q=1n<<BigInt(g);
    return rat(ceilSqrt(ceilDiv(muli(num,muli(Q,Q)),den)),Q);
  }
  function parseShape(x,k,p,j,name){
    need(Array.isArray(x)&&x.length===k,name);
    return x.map(row=>{need(Array.isArray(row)&&row.length===p,name);
      return row.map(col=>{need(Array.isArray(col)&&col.length===j,name);
        return col.map(v=>bounded(parse(v),neg(O),O,name));});});
  }

  function risk(x) {
    phase="risk";
    need(x.observation_profile==="independent_complete_iid_vectors","complete_iid_profile_required");
    need(x.family_scope==="frozen_complete_policies","frozen_family_required");
    need(x.law_profile==="fixed_bounded_density_catalogue","fixed_density_profile_required");
    const p=ids(x.policy_ids,1,8,"policy_count").length;
    need(x.policy_ids[0]==="baseline","baseline_column_zero");
    const k=ids(x.law_ids,1,4,"law_count").length;
    const j=nat(x.outputs,1,4,"output_count");
    const q=nat(x.tail_bits,1,64,"tail_bits");
    const g=nat(x.radius_grid_bits,0,24,"radius_grid_bits");
    const delta=bounded(parse(x.delta_budget),Z,O,"delta_range");
    need(cmp(delta,Z)>0&&cmp(delta,O)<0,"delta_open_unit");
    const events=(p-1)*k*j;
    const union=rat(BigInt(events),1n<<BigInt(q));
    need(cmp(union,delta)<=0,"simultaneous_failure_budget");
    need(Array.isArray(x.density_bounds)&&x.density_bounds.length===k,"density_bound_shape");
    const B=x.density_bounds.map(s=>bounded(parse(s),O,rat(16n),"density_bound_range"));
    need(Array.isArray(x.records)&&x.records.length>=1&&x.records.length<=1024,"record_count");
    const sums=Array.from({length:k},()=>Array.from({length:p},()=>Array.from({length:j},()=>Z)));
    let n=0;
    for(const row of x.records) {
      const c=count(row.multiplicity);need(c>=1,"positive_multiplicity");
      n+=c;need(n<=65536,"sample_count_cap");
      need(Array.isArray(row.density)&&row.density.length===k,"density_shape");
      const w=row.density.map((s,a)=>bounded(parse(s),Z,B[a],"density_range"));
      need(Array.isArray(row.errors)&&row.errors.length===p,"complete_policy_outcomes");
      for(const e of row.errors){need(Array.isArray(e)&&e.length===j,"complete_output_outcomes");
        for(const v of e)need(v===0||v===1,"binary_complete_outcome");}
      for(let a=0;a<k;a++)for(let m=1;m<p;m++)for(let b=0;b<j;b++){
        const d=row.errors[m][b]-row.errors[0][b];
        if(d!==0)sums[a][m][b]=add(sums[a][m][b],mul(w[a],rat(BigInt(c*d))));
        work.weighted_cells++;
      }
      work.records++;
    }
    need(n>0,"positive_sample_count");
    const radii=B.map(b=>{
      const r=gridRadius(muli(7n*BigInt(q),muli(b.n,b.n)),
        muli(5n*BigInt(n),muli(b.d,b.d)),g);
      need(cmp(mul(rat(5n*BigInt(n)),mul(r,r)),
        mul(rat(7n*BigInt(q)),mul(b,b)))>=0,"exact_hoeffding_sufficient_inequality");
      return r;
    });
    const means=sums.map(a=>a.map(m=>m.map(v=>div(v,rat(BigInt(n))))));
    const upper=means.map((a,aa)=>a.map((m,mm)=>m.map(v=>
      mm===0?Z:max(neg(O),min(O,add(v,radii[aa]))))));
    note({stage:"complete_vectors",compressed_records:work.records,independent_units_declared:n});
    return {
      n,policy_ids:x.policy_ids,law_ids:x.law_ids,outputs:j,
      mean_by_law_policy_output:means.map(a=>a.map(m=>m.map(put))),
      upper_by_law_policy_output:upper.map(a=>a.map(m=>m.map(put))),
      radius_by_law:radii.map(put),union_failure_bound:put(union),
      baseline_exact_zero:true,normalizes_empirical_density:false,
      confidence_is_conditional_on_external_data_contract:true,
      observed_zero_is_structural_zero:false
    };
  }

  function mixture(x) {
    phase="mixture";
