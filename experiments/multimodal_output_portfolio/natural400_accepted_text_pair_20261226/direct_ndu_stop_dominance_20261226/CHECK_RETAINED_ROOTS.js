function inspect(original) {
  function gcd(a,b){a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;}
  function q(n,d=1n){if(d<=0n)throw Error("denominator");const g=gcd(n,d);return[n/g,d/g];}
  function read(v){const n=v.fraction_numerator_decimal,d=v.fraction_denominator_decimal;if(!/^-?(0|[1-9][0-9]*)$/.test(n)||! /^[1-9][0-9]*$/.test(d))throw Error("fraction syntax");return q(BigInt(n),BigInt(d));}
  const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
  const cmp=(a,b)=>{const n=a[0]*b[1]-b[0]*a[1];return n<0n?-1:n>0n?1:0;};
  const save=a=>({numerator:a[0].toString(),denominator:a[1].toString()});
  const S=original.static.paths[0], paths=original.dynamic.paths, P=q(1n,2000n);
  if(S.history.length!==0||S.rows.length!==8||paths.length!==21)throw Error("dimensions");
  const rows=[];let leaves=0;
  for(let i=0;i<8;i++){
    const s=S.rows[i],g=read(s.gross),fixed=add(read(s.fees.setup_fee),read(s.fees.copy_fee));
    const M=sub(g,q(9n,2000n)),net=sub(g,add(fixed,q(15n,2000n)));
    if(cmp(M,q(0n))<=0||cmp(M,q(1n))>0||cmp(net,read(s.net))!==0||cmp(M,add(net,add(fixed,q(6n,2000n))))!==0)throw Error("root emission condition");
    if(s.fees.abstract_path_units!==15||cmp(read(s.fees.operation_fee),q(15n,2000n))!==0)throw Error("static fee");
    for(const h of paths){
      const d=h.history.length,x=h.rows[i],v=read(x.gross);
      if(x.packet!==s.packet||x.target!==s.target||x.bank_index!==s.bank_index||cmp(v,q(0n))<0||cmp(v,q(1n))>0||cmp(v,g)>0)throw Error("fixed row table");
      if(d===0&&cmp(v,g)!==0)throw Error("root gross");
      if(cmp(read(x.fees.setup_fee),read(s.fees.setup_fee))!==0||cmp(read(x.fees.copy_fee),read(s.fees.copy_fee))!==0||x.fees.abstract_path_units!==16+18*d||cmp(read(x.fees.operation_fee),q(BigInt(16+18*d),2000n))!==0)throw Error("dynamic fee");
      const expected=sub(v,add(fixed,q(BigInt(16+18*d),2000n)));
      if(cmp(expected,read(x.net))!==0)throw Error("dynamic net");
      leaves++;
    }
    rows.push({row:i,bank_index:s.bank_index,gross:save(g),setup_copy:save(fixed),static_net:save(net),root_emit_value_M:save(M),M_strictly_positive:true,M_in_original_continuation_box:true});
  }
  return {schema:"natural400.optional-stop.saved-root-condition.v1",passed:true,source_result_blob:"3d922f26b2beae09fcbdf35e3f5cea0a6d8f5012",source_result_sha256:"892873d55169a682e50f41df6edcd3d104ee5465570a9cf46b1bf230ab74e609",owner:original.evaluated_owner_identity,rows,terminal_comparisons:leaves,all_exact_gross_in_unit_interval:true,all_leaves_below_same_row_static:true,root_gross_equal:true,exact_fee_decomposition:true,NDu_corollary_scope:"real monotone C0 on common box; new theorem, not IEEE outward evaluation",new_C0_calls:0,new_model_calls:0,new_exp_log:0};
}
