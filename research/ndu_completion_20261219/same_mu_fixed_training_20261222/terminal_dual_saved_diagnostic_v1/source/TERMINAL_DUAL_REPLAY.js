"use strict";
// Pure fixed saved-value replay; codec.enc/codec.sha are supplied byte primitives.
// Tool file identity and bounded record acquisition are recorded in READ_PLAN/ROOT_REVIEW.
function replay_terminal_dual(input, codec) {
  const work={hash_calls:0,hashed_bytes:0,rational_ops:0,comparisons:0,gcd_steps:0,max_integer_bits:0,decoded_f64_words:0};
  const limits={integer_bits:8192,rational_ops:30000,comparisons:20000,gcd_steps:1000000};
  function need(x,k){if(!x)throw Error(k);}
  function pin(b,n,h,k){need(b instanceof Uint8Array&&b.length===n,k+"_size");work.hash_calls++;work.hashed_bytes+=n;need(codec.sha(b)===h,k+"_sha");}
  function json(s,n,h,k){need(typeof s==="string"&&s.length<=n,k+"_bound");pin(codec.enc(s),n,h,k);return JSON.parse(s);}
  const outer=json(input.outer,618135,"76f296ecccf6e271472a6eaa80ed7837a82948a8317678b26fbaf200126c1f52","outer");
  const inner=json(input.inner,256211,"1018d312d793f18ef8ef3d8148f2d4ebe178d02c5342820dd52d3378653d9d4c","inner");
  const endpoint=json(input.endpoints,364947,"6af89554d0b5b4ef92509cfb9096683513726ab2253b8ffa451c14a5c0f05662","endpoint");
  pin(input.zero,16384,"4fe7b59af6de3b665b67788cc2f99892ab827efae3a467342b3bb4e3bc8e5bfe","zero");
  pin(input.terminal,16384,"5ea5c7f1a1d9deaef291ef1137c2558e4859d9e241aa01decb6b0a5b87bf1155","terminal");
  const w=inner.selected_compute_work,last=w.last_dual_record,a=endpoint.audit,ids=outer.constraint_ids;
  need(input.zero.every(x=>x===0)&&outer.passed===true&&outer.first_error===null&&outer.final_errors.length===0,"producer_closed");
  need(inner.completed_updates===600&&inner.dual_cap===1&&w.dual_records===601&&last.index===600&&last.offset===9830400&&last.bytes===16384&&last.durable===true&&last.sha256==="5ea5c7f1a1d9deaef291ef1137c2558e4859d9e241aa01decb6b0a5b87bf1155","terminal_reference");
  need(endpoint.computed===true&&endpoint.first_error===null&&endpoint.source_input_closure_passed===true&&a.populations.primary===1078&&a.populations.constraints===512&&a.epsilon[0]===1&&a.epsilon[1]===512&&a.vertices.length===512,"endpoint_closed");
  need(Array.isArray(ids)&&ids.length===512&&new Set(ids).size===512,"C512");
  const ib=new Uint8Array(4096),idh="7cad6a27ab0585a3270778f1074010cbe20817e7e434bbfac1aa36580fd38c83";
  for(let i=0;i<512;i++){need(Number.isSafeInteger(ids[i])&&ids[i]===a.vertices[i].id,"ID_order");let n=BigInt.asUintN(64,BigInt(ids[i]));for(let j=0;j<8;j++){ib[8*i+j]=Number(n&255n);n>>=8n;}}
  pin(ib,4096,idh,"IDs");need(w.baseline.before.constraint_ids.bytes===4096&&w.baseline.before.constraint_ids.sha256===idh&&JSON.stringify(w.baseline.before)===JSON.stringify(w.baseline.after),"baseline_identity");
  function ck(n){let b=n===0n?0:(n<0n?-n:n).toString(2).length;work.max_integer_bits=Math.max(work.max_integer_bits,b);need(b<=limits.integer_bits,"bit_cap");return n;}
  function q(n,d=1n){ck(n);ck(d);need(d!==0n,"denominator");if(d<0n){n=-n;d=-d;}let x=n<0n?-n:n,y=d;while(y){let r=x%y;x=y;y=r;need(++work.gcd_steps<=limits.gcd_steps,"gcd_cap");}return[n/x,d/x];}
  function op(k,x,y){need(++work.rational_ops<=limits.rational_ops,"op_cap");return k==="mul"?q(ck(x[0]*y[0]),ck(x[1]*y[1])):q(ck(ck(x[0]*y[1])+(k==="add"?1n:-1n)*ck(y[0]*x[1])),ck(x[1]*y[1]));}
  function cmp(x,y){need(++work.comparisons<=limits.comparisons,"cmp_cap");let d=ck(ck(x[0]*y[1])-ck(y[0]*x[1]));return d<0n?-1:d>0n?1:0;}
  function hex(s){need(typeof s==="string"&&s.length<=2200&&/^-?0x[0-9a-f]+$/.test(s),"hex");return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);}
  function read(x){need(Array.isArray(x)&&x.length===2,"fraction");return q(hex(x[0]),hex(x[1]));}
  function f64(i){let b=0n;for(let j=7;j>=0;j--)b=(b<<8n)+BigInt(input.terminal[8*i+j]);let s=(b>>63n)===0n?1n:-1n,e=Number((b>>52n)&2047n),f=b&((1n<<52n)-1n);need(e!==2047,"nonfinite");work.decoded_f64_words++;if(e===0&&f===0n)return[0n,1n];let m=e===0?f:(1n<<52n)+f,p=e===0?-1074:e-1075;return p>=0?q(s*(m<<BigInt(p))):q(s*m,1n<<BigInt(-p));}
  const z=[0n,1n],one=[1n,1n],mass=[z,z,z,z],dots=[z,z,z,z],positive=[0,0,0,0],negative=[0,0,0,0],max=[null,null,null,null],maxid=[null,null,null,null];
  let sum=z,l1=z,V=z,Vrow=null;
  for(let i=0;i<512;i++){let row=a.vertices[i];need(row.metric_differences.length===4,"metric_order");for(let j=0;j<4;j++){let l=f64(4*i+j),g=read(row.metric_differences[j]);mass[j]=op("add",mass[j],l);sum=op("add",sum,l);l1=op("add",l1,[l[0]<0n?-l[0]:l[0],l[1]]);dots[j]=op("add",dots[j],op("mul",l,g));if(l[0]>0n)positive[j]++;if(l[0]<0n)negative[j]++;if(max[j]===null||cmp(g,max[j])>0){max[j]=g;maxid[j]=row.id;}if(cmp(g,V)>0){V=g;Vrow={id:row.id,column:j};}}}
  const names=["moment_eta5","negative_quality","pixel","mac_over_18000"];for(let j=0;j<4;j++)need(cmp(max[j],read(a.support[names[j]].maximum))===0&&maxid[j]===a.support[names[j]].first_maximizing_id,"support_join");
  const dot=dots.reduce((x,y)=>op("add",x,y),z),gap=op("sub",V,dot),slack=op("sub",one,sum),nonnegative=negative.every(x=>x===0),cap=cmp(l1,one)<=0,valid=nonnegative&&cap;
  if(valid)need(cmp(gap,z)>=0,"inner_bound");const F=read(a.primary.final_moment),Fb=read(a.primary.initial_moment),enc=x=>x.map(String);
  return {schema:"hepta.same-mu.terminal-dual-exact-replay.v1",record:600,shape:[512,4],zero_record_confirmed:true,C512_ID_order_equal:true,metric_order:names,
    lambda_nonnegative:nonnegative,lambda_exact_L1_within_cap:cap,lambda_admissible:valid,lambda_sum:enc(sum),lambda_L1:enc(l1),lambda_sum_slack:enc(slack),lambda_saturated_exact:cmp(sum,one)===0,
    positive_counts:positive,negative_counts:negative,per_metric_lambda_sum:mass.map(enc),per_metric_pairing:dots.map(enc),support_maximum:enc(V),support_maximizer:Vrow,lambda_pairing:enc(dot),
    raw_inner_residual:enc(gap),valid_inner_gap:valid?enc(gap):null,terminal_inner_value:enc(op("add",F,dot)),exact_capped_sup_value:enc(op("add",F,V)),actual_pairing_relative_baseline:enc(op("sub",op("add",F,dot),Fb)),
    scope:"Exact terminal dual against complete saved endpoint rows; no whole-trajectory replay, physical q+, global outer gap, model, AD, exp/log, LP or H.",
    global_outer_gap:null,lambda_star:null,new_model:0,new_AD:0,new_exp:0,new_log:0,new_LP:0,new_H:0,limits,work};
}
