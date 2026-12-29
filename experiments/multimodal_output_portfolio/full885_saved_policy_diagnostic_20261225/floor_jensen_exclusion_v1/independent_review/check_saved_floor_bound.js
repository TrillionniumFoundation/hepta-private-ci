function checkSavedFloorBound(snapshots, baseline, rootResult) {
  const abs=x=>x<0n?-x:x;
  function gcd(a,b){a=abs(a);b=abs(b);while(b){const r=a%b;a=b;b=r;}return a;}
  function q(n,d=1n){if(d===0n)throw new Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return{n:n/g,d:d/g};}
  const add=(a,b)=>q(a.n*b.d+b.n*a.d,a.d*b.d);
  const neg=a=>q(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>q(a.n*b.n,a.d*b.d);
  const cmp=(a,b)=>{const v=a.n*b.d-b.n*a.d;return v<0n?-1:v>0n?1:0;};
  const equal=(a,b)=>cmp(a,b)===0;
  function scaled(n,e){return e>=0?q(n<<BigInt(e)):q(n,1n<<BigInt(-e));}
  function word(hex){
    if(!/^[0-9a-f]{16}$/.test(hex))throw new Error("exact eight little-endian bytes required");
    const bits=BigInt("0x"+hex.match(/../g).reverse().join(""));
    const sign=(bits>>63n)?-1n:1n, e=Number((bits>>52n)&2047n), f=bits&((1n<<52n)-1n);
    if(e===2047)throw new Error("nonfinite F64");
    return scaled(sign*(e===0?f:(1n<<52n)+f),(e===0?-1022:e-1023)-52);
  }
  function hexfloat(text){
    const match=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?\d+)$/.exec(text);
    if(!match)throw new Error("canonical hexfloat required");
    const n=BigInt("0x"+match[2]+match[3])*(match[1]?-1n:1n);
    return scaled(n,Number(match[4])-4*match[3].length);
  }
  function record(a){return{numerator:a.n.toString(),denominator:a.d.toString()};}
  function scalar(row,context){
    if(row.dtype!=="<f8"||row.shape.length!==0||row.context!==context||row.float_hex.length!==1)throw new Error("scalar wrapper mismatch");
    const a=word(row.words_le_hex), b=hexfloat(row.float_hex[0]);
    if(!equal(a,b))throw new Error("F64 bytes differ from hexfloat");
    if(!/^[0-9a-f]{64}$/.test(row.source_npy_sha256)||row.source_content_key!=="npy:"+row.source_npy_sha256)throw new Error("retained source identity absent");
    return a;
  }
  const base=word(baseline.ce.ieee754_le_hex);
  if(!equal(base,hexfloat(baseline.ce.float_hex))||baseline.deployment_work!==3||baseline.baseline_independent_of_final_parameters!==true)throw new Error("baseline scope/word mismatch");
  const alpha=q(1n,8n), depth=add(alpha,mul(alpha,alpha)), work=add(q(4n),mul(q(18n),depth)), price=q(1n,2000n);
  const expectedPaths=[[]];
  const edges=[[1,-1],[1,1],[2,-1],[2,1]];
  for(const e of edges){expectedPaths.push([e]);for(const f of edges)expectedPaths.push([e,f]);}
  const pathSet=new Set(expectedPaths.map(JSON.stringify));
  const output=[], details=[];
  let words=0;
  for(const label of ["initial","final"]){
    const data=snapshots[label], maxima=[];
    if(data.contexts.length!==2||data.new_model_calls!==0||data.new_counterfactual_solves!==0)throw new Error("saved input scope");
    if(data.source_profile!=="hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40")throw new Error("profile mismatch");
    if(new Set(data.original_external_paths.map(JSON.stringify)).size!==21||
       data.original_external_paths.some(p=>!pathSet.has(JSON.stringify(p))))throw new Error("external path coverage");
    for(const c of data.contexts){
      if(c.context!==maxima.length||c.nodes.length!==21)throw new Error("two ordered complete contexts");
      const observed=new Set();
      let maximum=null, maxPaths=[];
      for(const n of c.nodes){
        const path=JSON.stringify(n.history);
        if(!pathSet.has(path)||observed.has(path)||n.depth!==n.history.length||n.work_units!==4+18*n.depth)throw new Error("history/work mismatch");
        if(JSON.stringify(n.legal_actions)!==JSON.stringify(n.depth===2?[0]:[0,1,2]))throw new Error("legal action contract");
        observed.add(path);
        const g=scalar(n.gross_terminal_ce_original,c.context);
        const ell=scalar(n.terminal_log_moment_original,c.context);
        if(!equal(ell,mul(q(-4n),g)))throw new Error("conditional CE/log-moment scaling mismatch");
        if(maximum===null||cmp(g,maximum)>0){maximum=g;maxPaths=[n.history];}
        else if(equal(g,maximum))maxPaths.push(n.history);
        details.push({snapshot:label,context:c.context,path:n.history,depth:n.depth,work:n.work_units,
          gross_word:n.gross_terminal_ce_original.words_le_hex,gross_hex:n.gross_terminal_ce_original.float_hex[0],
          gross_exact:record(g),terminal_log_word:n.terminal_log_moment_original.words_le_hex,
          exact_minus_four_log_relation:true,source_npy_sha256:n.gross_terminal_ce_original.source_npy_sha256});
        words++;
      }
      if(observed.size!==21)throw new Error("incomplete node coverage");
      maxima.push({context:c.context,paths:maxPaths,value:maximum});
    }
    const mean=mul(q(1n,2n),add(maxima[0].value,maxima[1].value));
    const upper=sub(mean,mul(price,work)),gap=sub(base,upper);
    const expected=rootResult.rows.find(r=>r.snapshot===label);
    const from=r=>q(BigInt(r.numerator),BigInt(r.denominator));
    if(!expected||!equal(mean,from(expected.average_max_gross))||
       !equal(upper,from(expected.risk_neutral_upper_on_real_CE))||
       !equal(gap,from(expected.baseline_minus_upper))||!equal(base,from(expected.saved_baseline)))throw new Error("independent bound differs from root");
    for(let i=0;i<2;i++)if(!equal(maxima[i].value,from(expected.context_maxima[i].gross))||
       !maxima[i].paths.some(p=>JSON.stringify(p)===JSON.stringify(expected.context_maxima[i].path)))throw new Error("root maximum differs");
    if(cmp(gap,q(0n))<=0)throw new Error("no strict exclusion");
    output.push({snapshot:label,maxima:maxima.map(m=>({context:m.context,paths:m.paths,gross:record(m.value)})),
      average_max_gross:record(mean),declared_real_ce_upper:record(upper),baseline_minus_upper:record(gap),strictly_positive_gap:true});
  }
  if(words!==84||!equal(depth,q(9n,64n))||!equal(work,q(209n,32n)))throw new Error("fixed count/algebra mismatch");
  return{schema:"hepta.full885.floor_bound.independent_readback.v1",status:"PASSED_EXACT_SAVED_WORD_CHECK",
    scalar_gross_words_checked:84,terminal_log_words_checked:84,baseline_words_checked:1,
    source_tree_nodes_per_context:21,readback_only:true,new_models:0,new_implicit:0,new_exp_log:0,
    minimum_expected_depth:record(depth),minimum_expected_work:record(work),price:record(price),
    saved_baseline:record(base),root_result_all_exact_fractions_equal:true,rows:output,checked_words:details};
}
