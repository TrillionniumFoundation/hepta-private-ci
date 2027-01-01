function constructLocalRankOne(input) {
  "use strict";
  const trace = {
    arithmetic: 0, comparisons: 0, fraction_reductions: 0, gcd_divisions: 0,
    maximum_integer_bits: 0, input_f32_words_decoded: 0,
    candidate_rne: 0, independent_midpoint_checks: 0, control_rne: 0,
    exact_endpoint_checks: 0, energy_identity_checks: 0, cells_completed: 0,
    model_calls: 0, gate_queries: 0, joint_matrix_solves: 0
  };
  const cells = [];
  function need(ok, code) { if (!ok) throw new Error(code); }
  const abs = x => x < 0n ? -x : x;
  const bits = n => abs(n).toString(2).length;
  function bound(n) {
    const b = bits(n);
    trace.maximum_integer_bits = Math.max(trace.maximum_integer_bits, b);
    need(b <= 32768, "INTEGER_BIT_CAP");
  }
  function tick(name) {
    trace[name]++;
    need(trace.arithmetic + trace.comparisons + trace.fraction_reductions <= 300000,
         "HIGH_LEVEL_OPERATION_CAP");
  }
  function F(n, d = 1n) {
    need(typeof n === "bigint" && typeof d === "bigint" && d !== 0n, "RATIONAL_TYPE");
    tick("fraction_reductions"); bound(n); bound(d);
    if (d < 0n) { n = -n; d = -d; }
    if (!n) return [0n, 1n];
    let a = abs(n), b = d;
    while (b) { const r = a % b; a = b; b = r; trace.gcd_divisions++; }
    return [n / a, d / a];
  }
  function add(a,b) { tick("arithmetic"); return F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]); }
  function sub(a,b) { tick("arithmetic"); return F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]); }
  function mul(a,b) { tick("arithmetic"); return F(a[0]*b[0],a[1]*b[1]); }
  function div(a,b) { tick("arithmetic"); need(b[0]!==0n,"DIV_ZERO"); return F(a[0]*b[1],a[1]*b[0]); }
  function cmp(a,b) { tick("comparisons"); const x=a[0]*b[1]-b[0]*a[1]; bound(x); return x<0n?-1:x>0n?1:0; }
  const absf = a => [abs(a[0]),a[1]];
  const enc = a => ({numerator:a[0].toString(),denominator:a[1].toString()});
  const zero = [0n,1n], two = [2n,1n];
  function f32(word, inputWord=false) {
    need(Number.isInteger(word)&&word>=0&&word<=4294967295,"WORD_U32");
    const e=Math.floor(word/8388608)%256, m=word%8388608;
    need(e!==255,"FINITE_F32_REQUIRED");
    let units=e===0?BigInt(m):BigInt(8388608+m)<<BigInt(e-1);
    if(word>=2147483648)units=-units;
    if(inputWord)trace.input_f32_words_decoded++;
    return F(units,1n<<149n);
  }
  function hex(x) {
    need(typeof x==="string"&&x.length<=32,"HEX_BOUND");
    const m=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?[0-9]+)$/.exec(x);
    need(m!==null,"HEX_FORMAT");
    let n=BigInt("0x"+m[2]+m[3]);
    if(m[1])n=-n;
    const e=Number(m[4])-4*m[3].length;
    need(Number.isInteger(e)&&Math.abs(e)<=1100,"HEX_EXPONENT");
    return e>=0?F(n<<BigInt(e)):F(n,1n<<BigInt(-e));
  }
  function nearest(n,d) {
    const q=n/d,r=n%d;
    return q+((2n*r>d||(2n*r===d&&(q&1n)))?1n:0n);
  }
  function rne(x, control=false) {
    if(control) { trace.control_rne++; need(trace.control_rne<=11,"CONTROL_CAP"); }
    else { trace.candidate_rne++; need(trace.candidate_rne<=4608,"RNE_CAP"); }
    const n=abs(x[0]),d=x[1],negative=x[0]<0n;
    const sign=negative?2147483648:0;
    if(n>=d*((1n<<128n)-(1n<<103n)))return sign+2139095040;
    if(n===0n)return 0;
    if((n<<126n)<d)return sign+Number(nearest(n<<149n,d));
    let e=bits(n)-bits(d);
    if(e>=0?n<(d<<BigInt(e)):(n<<BigInt(-e))<d)e--;
    const shift=e-23;
    let m=shift>=0?nearest(n,d<<BigInt(shift)):nearest(n<<BigInt(-shift),d);
    if(m===(1n<<24n)){m>>=1n;e++;}
    need(e>=-126&&e<=127&&m>=(1n<<23n)&&m<(1n<<24n),"NORMAL_RANGE");
    return sign+(e+127)*8388608+Number(m-(1n<<23n));
  }
  function midpointCheck(x,word) {
    trace.independent_midpoint_checks++;
    const magnitude=word%2147483648, negative=x[0]<0n;
    need(magnitude<2139095040,"CANDIDATE_OVERFLOW");
    need((word>=2147483648)===negative,"RNE_SIGN");
    const ax=absf(x),v=f32(magnitude),even=(magnitude%2===0);
    if(magnitude>0){
      const low=add(v,f32(magnitude-1));
      const relation=cmp(mul(two,ax),low);
      need(relation>0||(relation===0&&even),"LOW_MIDPOINT");
    }
    if(magnitude===2139095039){
      need(cmp(ax,F((1n<<128n)-(1n<<103n)))<0,"OVERFLOW_MIDPOINT");
    } else {
      const high=add(v,f32(magnitude+1));
      const relation=cmp(mul(two,ax),high);
      need(relation<0||(relation===0&&even),"HIGH_MIDPOINT");
    }
    return f32(word);
  }
  try {
    need(input.schema==="pft.disjoint-local-rank-one.input.v1","INPUT_SCHEMA");
    need(input.shape.cells===12&&input.shape.rows===3&&input.shape.features===128,"FIXED_SHAPE");
    need(JSON.stringify(input.head_row_ids)==="[0,2502,4797]","HEAD_ROWS");
    need(input.teacher_hidden_words_u32.length===1536&&input.parent_rows_words_u32.length===384,"WORD_COUNTS");
    need(input.fixed_wanted_delta_hex.length===12&&input.fixed_wanted_delta_hex.every(a=>a.length===3),"DELTA_SHAPE");
    const controls=[
      [F(0n),0], [F(1n),1065353216], [F(-1n),3212836864],
      [F((1n<<24n)+1n,1n<<24n),1065353216],
      [F((1n<<24n)+3n,1n<<24n),1065353218],
      [F(1n,1n<<150n),0], [F(-1n,1n<<150n),2147483648],
      [F(3n,1n<<150n),2], [F((1n<<24n)-1n,1n<<150n),8388608],
      [F((1n<<128n)-(1n<<103n)),2139095040],
      [F(-((1n<<128n)-(1n<<103n))),4286578688]
    ];
    const controlResults=[];
    for(const [x,expected] of controls) {
      const observed=rne(x,true);
      need(observed===expected,"RNE_CONTROL");
      controlResults.push({input:enc(x),expected,observed,passed:true});
    }
    const H=input.teacher_hidden_words_u32.map(x=>f32(x,true));
    const P=input.parent_rows_words_u32.map(x=>f32(x,true));
    let totalEnergy=zero,totalStoredEnergy=zero,maxResidual=zero,maxTriangle=zero;
    const allWords=[];
    for(let i=0;i<12;i++) {
      const h=H.slice(i*128,(i+1)*128),delta=input.fixed_wanted_delta_hex[i].map(hex);
      let norm=zero,deltaNorm=zero;
      for(const x of h)norm=add(norm,mul(x,x));
      for(const d of delta)deltaNorm=add(deltaNorm,mul(d,d));
      need(cmp(norm,zero)>0,"NONZERO_TEACHER");
      let energy=zero,storedEnergy=zero;
      const exactRows=[],absoluteWords=[],rows=[];
      for(let r=0;r<3;r++) {
        let response=zero,residual=zero,triangle=zero;
        const exactRow=[],words=[];
        for(let k=0;k<128;k++) {
          const u=div(mul(delta[r],h[k]),norm),absolute=add(P[r*128+k],u);
          const word=rne(absolute),stored=midpointCheck(absolute,word);
          const error=sub(stored,absolute),term=mul(error,h[k]);
          response=add(response,mul(u,h[k]));
          residual=add(residual,term);triangle=add(triangle,absf(term));
          energy=add(energy,mul(u,u));
          const storedDelta=sub(stored,P[r*128+k]);
          storedEnergy=add(storedEnergy,mul(storedDelta,storedDelta));
          exactRow.push(enc(u));words.push(word);allWords.push(word);
        }
        trace.exact_endpoint_checks++;
        need(cmp(response,delta[r])===0,"EXACT_ENDPOINT");
        need(cmp(absf(residual),triangle)<=0,"TRIANGLE_RESIDUAL");
        if(cmp(absf(residual),maxResidual)>0)maxResidual=absf(residual);
        if(cmp(triangle,maxTriangle)>0)maxTriangle=triangle;
        exactRows.push(exactRow);absoluteWords.push(words);
        rows.push({row_id:input.head_row_ids[r],delta:enc(delta[r]),exact_response:enc(response),
                   exact_endpoint:true,stored_minus_target_exact:enc(residual),
                   storage_error_triangle_bound:enc(triangle)});
      }
      const expected=div(deltaNorm,norm);
      trace.energy_identity_checks++;
      need(cmp(energy,expected)===0,"MINIMUM_ENERGY_IDENTITY");
      totalEnergy=add(totalEnergy,div(energy,two));
      totalStoredEnergy=add(totalStoredEnergy,div(storedEnergy,two));
      cells.push({index:i,label:input.teacher_labels[i].label,
                  hidden_norm_squared:enc(norm),minimum_energy:enc(div(energy,two)),
                  stored_energy:enc(div(storedEnergy,two)),rows,
                  exact_delta_rows:exactRows,absolute_f32_words:absoluteWords});
      trace.cells_completed++;
    }
    need(allWords.length===4608&&trace.exact_endpoint_checks===36&&
         trace.energy_identity_checks===12&&trace.independent_midpoint_checks===4608,"FINAL_COUNTS");
    return {
      schema:"pft.disjoint-local-rank-one.result.v1",status:"completed",
      controls:controlResults,cells,absolute_f32_words:allWords,
      sum_minimum_cell_energy:enc(totalEnergy),mean_minimum_cell_energy:enc(div(totalEnergy,F(12n))),
      sum_stored_cell_energy:enc(totalStoredEnergy),
      maximum_absolute_storage_endpoint_residual:enc(maxResidual),
      maximum_storage_error_triangle_bound:enc(maxTriangle),trace,
      scope:{new_candidate:true,shared_W1_changed:false,body_changed:false,gate_radii_active_changed:false,
             native_verified:false,multi_operator_execution:false,global_F32_optimality_claimed:false,
             target_delta_reoptimized:false,model_calls:0,gate_queries:0},
      arithmetic_scope:"Exact rational construction and final absolute F32 RNE only; no native head or model call."
    };
  } catch(error) {
    error.partial={schema:"pft.disjoint-local-rank-one.failure.v1",status:"failed",
                   error_type:error.name,error_code:error.message,trace,cells};
    throw error;
  }
}
