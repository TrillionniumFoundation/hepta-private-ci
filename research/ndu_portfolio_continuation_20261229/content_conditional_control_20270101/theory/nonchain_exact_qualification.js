/*
 * Read-only exact arithmetic for previously published validation scalars.
 * No neural inference, inverse root, data collection, test access or network.
 * Library API: exactNonchainQualification([h400Json, m400Json, h0000Json]).
 * The CLI verifies complete UTF-8 Git blob identities before arithmetic.
 */
function exactNonchainQualification(inputs) {
  function gcd(a,b) { a=a<0n?-a:a; b=b<0n?-b:b; while(b){const r=a%b;a=b;b=r;} return a; }
  function F(n,d=1n) { n=BigInt(n); d=BigInt(d); if(d===0n)throw Error("zero denominator"); if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g}; }
  const add=(x,y)=>F(x.n*y.d+y.n*x.d,x.d*y.d);
  const neg=x=>F(-x.n,x.d);
  const sub=(x,y)=>add(x,neg(y));
  const mul=(x,y)=>F(x.n*y.n,x.d*y.d);
  const div=(x,y)=>F(x.n*y.d,x.d*y.n);
  const cmp=(x,y)=>{const q=x.n*y.d-y.n*x.d;return q<0n?-1:q>0n?1:0;};
  const pow=(x,k)=>F(x.n**BigInt(k),x.d**BigInt(k));
  const sum=xs=>xs.reduce(add,F(0));
  const approx=x=>Number(x.n)/Number(x.d);
  const out=x=>({n:x.n.toString(),d:x.d.toString(),approx:approx(x)});
  const max=xs=>xs.reduce((a,b)=>cmp(a,b)>=0?a:b);
  function lift(x) {
    if(typeof x!=="number"||!Number.isFinite(x))throw Error("finite number required");
    const buf=new ArrayBuffer(8),v=new DataView(buf);v.setFloat64(0,x,false);
    const w=v.getBigUint64(0,false),sgn=w>>63n,exp=Number((w>>52n)&2047n),mant=w&((1n<<52n)-1n);
    if(exp===0&&mant===0n)return F(0);
    let n=exp===0?mant:(1n<<52n)|mant, e=(exp===0?-1022:exp-1023)-52;
    if(sgn)n=-n;return e>=0?F(n<<BigInt(e)):F(n,1n<<BigInt(-e));
  }
  const S=F(10000000000n),a=F(32,33);
  const data=inputs.map(x=>JSON.parse(x));
  const matrices=data.map(x=>x.validation.window_horizon_mse);
  if(!matrices.every(x=>x.length===119&&x.every(y=>y.length===4)))throw Error("matrix extent");
  if(data[0].step!==400||data[1].step!==400||data[2].step!==0)throw Error("checkpoint steps");
  if(!data.every(x=>x.validation.windows===119&&x.validation.captures===7))throw Error("capture extent");
  const [H,M,C]=matrices.map(m=>m.map(row=>row.map(lift)));
  const quality=row=>neg(div(sum(row),F(8)));
  const macH=[729088,229376,182272,229376,182272,229376,182272,229376];
  const macM=[248320,61440,89600,61440,89600,61440,89600,61440];
  const eventH=[256,0,64,0,64,0,64,0];
  const zeros=Array(8).fill(0),ones=Array(8).fill(1);
  const routes={H:{matrix:H,mac:macH,nn:ones,event:eventH},M:{matrix:M,mac:macM,nn:ones,event:zeros},C:{matrix:C,mac:zeros,nn:zeros,event:zeros}};
  const prices=[10,1000000,10000];
  const cases=[];
  for(const prefix of [1,2,3,4]) for(const [cheap,expensive] of [["M","H"],["C","H"],["C","M"]]) {
    const l=routes[cheap],e=routes[expensive];
    const advantages=e.matrix.map((row,i)=>sub(quality(row.slice(0,prefix)),quality(l.matrix[i].slice(0,prefix))));
    const d=max([F(0),...advantages]);
    const sd=mul(S,d);
    const rounded=(sd.n+sd.d-1n)/sd.d;
    const dFloor=div(F(rounded),S);
    const diff=[e.mac.map((x,k)=>x-l.mac[k]),e.nn.map((x,k)=>x-l.nn[k]),e.event.map((x,k)=>x-l.event[k])];
    if(diff.some(row=>row.some(x=>x<0)))throw Error("not stagewise cheaper");
    for(const row of diff)for(let k=2*prefix;k<8;k++)row[k]=0;
    const weighted=diff.map(row=>sum(row.map((x,k)=>mul(F(x),pow(a,k+1)))));
    const lower=div(sum(weighted.map((w,k)=>mul(w,F(prices[k])))),S);
    const margin=sub(lower,dFloor);
    const certified=cmp(margin,F(0))>0;
    const stageFees=Array.from({length:8},(_,k)=>diff.reduce((n,row,j)=>n+BigInt(row[k])*BigInt(prices[j]),0n).toString());
    const bestIdx=advantages.reduce((v,q,i)=>cmp(q,advantages[v])>0?i:v,0);
    const minAdv=advantages.reduce((v,q)=>cmp(q,v)<0?q:v);
    const threshold=div(dFloor,lower);
    cases.push({prefix,cheap,expensive,certified,positive_expensive_quality_advantage_windows:advantages.filter(x=>cmp(x,F(0))>0).length,
      maximum_expensive_quality_advantage:out(d),minimum_signed_expensive_quality_advantage:out(minAdv),
      maximum_advantage_window_index:bestIdx,terminal_floor_loss_upper_bound:out(dFloor),
      stage_fee_saving_ticks:stageFees,total_fee_saving_ticks:stageFees.reduce((n,s)=>n+BigInt(s),0n).toString(),
      discounted_fee_lower_bound:out(lower),strict_generation_margin_lower_bound:out(margin),
      sufficient_uniform_price_scale_threshold:out(threshold),
      discounted_resource_coefficients:Object.fromEntries(["MAC","neural_call","event"].map((k,i)=>[k,out(weighted[i])]))
    });
  }
  const meanMSE=Object.fromEntries(Object.entries(routes).map(([k,r])=>[k,out(div(sum(r.matrix.flat()),F(119*4)))]));
  const maxCopyLoss=max(C.flat());
  const rawFrameGain=div(sub(F(1),maxCopyLoss),F(8));
  const scaledGain=mul(S,rawFrameGain);
  const frameGainFloor=div(F(scaledGain.n/scaledGain.d),S);
  const copyIncrementMargin=sub(mul(pow(a,8),frameGainFloor),div(F(322880),S));
  const copyExtension={maximum_reported_copy_frame_loss:out(maxCopyLoss),minimum_terminal_frame_increment_after_floor:out(frameGainFloor),
    positive_stage_fee_increment_ticks_upper_bound:322880,
    strict_generation_margin_lower_bound:out(copyIncrementMargin),
    scope:"Conditional on a new copy route implementing the original eight-slot owner/cleanup cadence and common input/setup contract; no such adapter was executed by this arithmetic."};
  return {
    schema:"hepta.nonchain-recorded-validation-exact-certificate.v2",
    derivation:"Finite binary64 matrices lifted exactly to reduced BigInt rationals; no neural inference, inverse root or test matrix read.",
    source_identity_check:"The enclosing retrieval must verify complete UTF-8 inputs against the expected Git blob SHAs. This pure arithmetic function does not authenticate caller-provided strings.",
    ref:"da321d218b4bb5444322873aa05080b9a8cb50c5",
    expected_matrix_blob_shas:["915b7c7d4d93d239732341b82973284b4200ad90","e6d29376bf85062e4844a9f39178d1a53d610c1f","05bb56744bf381ee479b95e3f2d7c5a0d9bef4f0"],
    windows:119,horizons:4,captures:7,source_split:"already-observed development validation",
    row_alignment:"video_metrics.windows: capture order from common frozen manifest, then start=0..16; score appends in fixed batch order.",
    copy_surrogate:"hcsn_2993 step 0 has identically zero final readout; PatchForecaster induction yields exact copy_last for every finite context in [0,1].",
    terminal_quality_definition:"For prefix v: common image and missing-frame terms plus -sum(video_MSE[1..v])/8; grid floor at S=1e10 is bounded by ceil(S*d)/S.",
    prices:{MAC:10,neural_call:1000000,event:10000,output_byte:10,owner_operation:100000,ticks_per_utility:"10000000000"},
    shared_route_contract:"Proposed identical eight slots and output/owner-operation schedules; cheaper route resource quotes require new executable adapter qualification. No existing frozen owner is relabeled.",
    a:out(a),cases,exact_development_mean_MSE:meanMSE,copy_prefix_extension:copyExtension,
    nn_calls:0,inverse_roots:0,test_matrix_used:false,new_empirical_law_calibrated:false,
    limitations:[
      "This certifies the specified retained 119-row reported binary64 matrix under the stated proposed route contract, not exact pixel arithmetic, an unseen distribution or the 21-row conditional bank.",
      "All three routes share a target, observation clock and atom weights. Mid-sequence splicing violates this contract.",
      "Common image/output/owner costs cancel. Additional route-specific host, memory, observer or setup charges are not assumed free.",
      "Sufficient price-scale thresholds are sensitivity certificates, not necessary ordering thresholds and not permission to retune the objective after seeing validation.",
      "Validation selected these checkpoints historically; this is exploratory analysis, not a fresh holdout."
    ]
  };
}

if (typeof module !== "undefined") module.exports = exactNonchainQualification;
if (typeof require !== "undefined" && require.main === module) {
  const fs = require("node:fs"), crypto = require("node:crypto");
  const expected = [
    "915b7c7d4d93d239732341b82973284b4200ad90",
    "e6d29376bf85062e4844a9f39178d1a53d610c1f",
    "05bb56744bf381ee479b95e3f2d7c5a0d9bef4f0"
  ];
  const paths = process.argv.slice(2);
  if (paths.length !== 3) throw Error("Provide exactly hcsn_2993/validation_0400.json, mlp_2993/validation_0400.json, hcsn_2993/validation_0000.json.");
  const raws = paths.map(p => fs.readFileSync(p));
  const actual = raws.map(raw => crypto.createHash("sha1").update(Buffer.from("blob " + raw.length + "\0")).update(raw).digest("hex"));
  if (!actual.every((x,i) => x === expected[i])) throw Error("Complete input Git blob identity mismatch.");
  const result = exactNonchainQualification(raws.map(x => x.toString("utf8")));
  result.actual_retrieved_blob_shas = actual;
  result.actual_retrieval_identity_matched = true;
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
}
