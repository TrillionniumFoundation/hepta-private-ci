function parseExact(text) {
  let at=0,nodes=0;
  function space(){while(at<text.length&&/\s/.test(text[at]))at++;}
  function value(depth){
    if(depth>128||++nodes>1000000)throw Error("JSON structural cap");
    space();const ch=text[at];
    if(ch==='"'){const start=at++;while(at<text.length){if(text[at]==="\\"){at+=2;continue;}if(text[at++]==='"')return JSON.parse(text.slice(start,at));}throw Error("unterminated JSON string");}
    if(ch==="["){at++;space();const out=[];if(text[at]==="]"){at++;return out;}for(;;){out.push(value(depth+1));space();const end=text[at++];if(end==="]")return out;if(end!==",")throw Error("JSON array separator");}}
    if(ch==="{"){at++;space();const out=Object.create(null);if(text[at]==="}"){at++;return out;}for(;;){space();if(text[at]!=='"')throw Error("JSON object key");const k=value(depth+1);if(Object.hasOwn(out,k))throw Error("duplicate JSON key");space();if(text[at++]!==":")throw Error("JSON object colon");out[k]=value(depth+1);space();const end=text[at++];if(end==="}")return out;if(end!==",")throw Error("JSON object separator");}}
    for(const [literal,v] of [["true",true],["false",false],["null",null]])if(text.startsWith(literal,at)){at+=literal.length;return v;}
    const match=/^-?(?:0|[1-9][0-9]*)/.exec(text.slice(at));if(!match)throw Error("JSON exact integer token");at+=match[0].length;
    if(text[at]==="."||text[at]==="e"||text[at]==="E"||match[0].length>400)throw Error("JSON integer contract");
    return BigInt(match[0]);
  }
  const out=value(0);space();if(at!==text.length)throw Error("trailing JSON");return out;
}
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const c=a%b;a=b;b=c;}return a;}
class Q {
  constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero rational denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);this.n=n/g;this.d=d/g;}
  add(b){b=qq(b);return new Q(this.n*b.d+b.n*this.d,this.d*b.d);}
  sub(b){b=qq(b);return new Q(this.n*b.d-b.n*this.d,this.d*b.d);}
  mul(b){b=qq(b);return new Q(this.n*b.n,this.d*b.d);}
  div(b){b=qq(b);return new Q(this.n*b.d,this.d*b.n);}
  cmp(b){b=qq(b);const c=this.n*b.d-b.n*this.d;return c<0n?-1:c>0n?1:0;}
  abs(){return new Q(this.n<0n?-this.n:this.n,this.d);}
  toString(){return this.d===1n?String(this.n):this.n+"/"+this.d;}
}
function hexInt(s){if(typeof s!=="string"||!/^(-)?0x(?:0|[1-9a-f][0-9a-f]*)$/.test(s))throw Error("canonical hex integer");const n=s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);if((n<0n?"-0x"+(-n).toString(16):"0x"+n.toString(16))!==s)throw Error("noncanonical hex");return n;}
function qq(x){
  if(x instanceof Q)return x;if(typeof x==="bigint"||typeof x==="number")return new Q(x);
  if(x&&typeof x==="object"&&Object.keys(x).sort().join(",")==="denominator_hex,numerator_hex"){const n=hexInt(x.numerator_hex),d=hexInt(x.denominator_hex);if(d<=0n||gcd(n,d)!==1n)throw Error("unreduced fraction wire");return new Q(n,d);}
  throw Error("exact fraction wire required");
}
function less(a,b){return qq(a).cmp(b)<0;}
function same(a,b){
  if(a instanceof Q||b instanceof Q)return qq(a).cmp(qq(b))===0;if(typeof a!==typeof b)return false;
  if(a===null||b===null||typeof a!=="object")return a===b;if(Array.isArray(a)!==Array.isArray(b))return false;
  const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();if(ka.join("\0")!==kb.join("\0"))return false;return ka.every(k=>same(a[k],b[k]));
}
function render(x){if(x instanceof Q)return x.toString();if(typeof x==="bigint")return x.toString();if(Array.isArray(x))return x.map(render);if(x&&typeof x==="object")return Object.fromEntries(Object.entries(x).map(([k,v])=>[k,render(v)]));return x;}
function auditGridResult(actualText,baselineText,freezeText){
  const audit={schema:"hepta.root.saved-grid-independent-audit.v1",status:"RUNNING",checks:0,current_section:null,current_index:null,first_error:null,candidate_imports:0,candidate_calls:0,old_candidate_replays:0,checked_grids:0,checked_dp_positions:0};
  function check(ok,label,actual,expected){audit.checks++;if(!ok){audit.failed_values={actual:render(actual),expected:render(expected)};throw Error(label);}}
  function equal(a,b,label){check(same(a,b),label,a,b);}
  function frac(a,b,label){check(qq(a).cmp(b)===0,label,qq(a),qq(b));}
  function grid(answer,args,journal){
    const [alpha,epoch,keys,p,n,J]=args,a=qq(alpha),common=a.div(epoch*(epoch+1n)*keys*p);
    equal([answer.epoch,answer.key_count,answer.positive_coordinates,answer.count,answer.maximum_index],[epoch,keys,p,n,J],"grid request identity");frac(answer.alpha,a,"grid alpha");equal(BigInt(answer.points.length),J+1n,"grid length");
    let best=null,bestIndex=0n,budget=new Q(0n),iterations=0n,maxBits=0n;
    answer.points.forEach((point,index)=>{
      const j=BigInt(index),allocation=common.div((j+1n)*(j+2n));let left=2n*allocation.d,right=allocation.n,q=0n;
      while(left>right){if(q>=48n)throw Error("audit exponential cap");left*=24n;right*=65n;q++;const bits=BigInt(Math.max(left.toString(2).length,right.toString(2).length));if(bits>maxBits)maxBits=bits;}
      const tilt=new Q(1n,1n<<j),bound=new Q(q*(1n<<j),n).add(tilt.div(8n));
      equal([point.index,point.exponent],[j,q],"point index/minimal exponent");frac(point.tilt,tilt,"point tilt");frac(point.allocation,allocation,"point probability");frac(point.normalized_bound,bound,"point radius");
      if(best===null||less(bound,best)){best=bound;bestIndex=j;}budget=budget.add(allocation);iterations+=q;
      if(journal?.completed_grid_points)equal(journal.completed_grid_points[index],point,"completed grid prefix");
    });
    const radius=less(best,1n)?best:new Q(1n);equal(answer.selected_index,bestIndex,"minimum tie order");frac(answer.normalized_radius,radius,"support-clamped radius");frac(answer.allocated_grid_budget,budget,"sum allocated grid budget");frac(budget,common.mul(new Q(J+1n,J+2n)),"telescoping grid budget");
    if(journal){equal(journal.status,"COMPLETE","grid journal terminal");equal(journal.grid_members_completed,J+1n,"grid journal completed");equal(journal.integer_iterations,iterations,"integer loop count");equal(journal.maximum_integer_bits,maxBits,"integer bit peak");equal(journal.checked_operations,5n*J+10n,"grid rational arithmetic count");equal(journal.current_integer_prefix,null,"grid partial cleared");equal(journal.real_statistical_conditions_admitted,false,"grid empirical admission remains false");}
    audit.checked_grids++;return radius;
  }
  try{
    const result=parseExact(actualText),base=parseExact(baselineText),freeze=parseExact(freezeText),q=result.qualification,old=base.qualification;
    audit.current_section="owner";equal(result.status,"PASS","owner PASS");equal(result.first_error,null,"owner first error");equal(result.secondary_errors,[],"owner secondary errors");equal(result.operation_key,"ndu-grid-confidence-282018-r398-ai395-v1","new native identity");
    equal(result.sources_before,freeze.files,"whole sources before");equal(result.sources_used,freeze.files,"whole sources at use");equal(result.sources_after,freeze.files,"whole sources after");equal(result.interpreter_before,freeze.interpreter.pin,"interpreter before");equal(result.interpreter_after,freeze.interpreter.pin,"interpreter after");
    equal([result.module_imports_entered,result.module_imports_returned,result.qualifier_entered,result.qualifier_returned],[3n,3n,1n,1n],"owner import and qualification counts");equal([q.calls_entered,q.calls_returned,q.expected_refusals,BigInt(q.calls.length)],[149n,137n,12n,149n],"fixed public menu");
    for(const key of ["h_calls","model_calls","provider_calls","hia_calls","old_qualification_replays"])equal(q[key],0n,"no external activity:"+key);
    for(const key of ["encoder_calibrated","real_receipts_admitted","production_policy_activated","real_model_gain_measured","all_prefix_general_coverage_empirically_established"])equal(q[key],false,"scope:"+key);
    equal(q.status,"PASS","qualification terminal");equal(q.first_error,null,"qualification first error");equal(q.current_case,null,"qualification completed case");equal([old.calls_entered,old.calls_returned,old.expected_refusals],[154n,142n,12n],"saved baseline menu");
    audit.current_section="returned grids";const radii=[];
    for(let i=0;i<135;i++){audit.current_index=i;const call=q.calls[i];equal(call.name,"grid_radius","fixed grid function");equal(call.expected_refusal,null,"normal grid expected");equal(call.error,null,"normal grid error");equal(call.returned_value_recorded,true,"normal grid retention");radii.push(grid(call.returned_value,call.arguments,call.journal));}
    for(let i=0;i<6;i++)equal(q.calls[i].arguments,[...old.calls[i].arguments.slice(0,5),12n],"same edge arguments");
    for(let n=1;n<=128;n++){const args=q.calls[n+5].arguments;frac(args[0],new Q(1n,10n),"fair alpha");equal(args.slice(1),[1n,1n,1n,BigInt(n),12n],"fair fixed request");}
    equal(q.calls[134].arguments.slice(1),[1n,4n,8n,8192n,12n],"same calibration request");frac(q.calls[134].arguments[0],new Q(1n,20n),"calibration alpha");
    audit.current_section="all fair paths";let alive=[1n],ever=0n;
    for(let n=1;n<=128;n++){
      audit.current_index=n;const row=q.finite_paths.rows[n-1],r=radii[n+5],next=Array(n+1).fill(0n);let first=0n;
      for(let k=0;k<=n;k++){const count=(k>0?alive[k-1]:0n)+(k<alive.length?alive[k]:0n),deviation=new Q(BigInt(2*k-n),BigInt(2*n)).abs();if(deviation.cmp(r)<=0)next[k]=count;else first+=count;audit.checked_dp_positions++;}
      ever=2n*ever+first;const total=next.reduce((a,b)=>a+b,0n),sparse=Object.fromEntries(next.map((x,k)=>[String(k),x]).filter(x=>x[1]!==0n));
      equal(row.n,BigInt(n),"prefix n");frac(row.radius,r,"prefix radius");equal(row.dense_surviving_counts,next,"complete dense path counts");equal(row.surviving_counts,sparse,"complete sparse path counts");equal(row.first_crossing_paths,first,"first crossing paths");equal(row.ever_crossed_paths,ever,"cumulative crossing paths");equal(total+ever,1n<<BigInt(n),"all binary paths conserved");equal(row.completed_positions,BigInt(n+1),"DP completion cursor");equal(row.current_successes,null,"DP cursor terminal");equal(row.status,"COMPLETE","DP terminal");alive=next;
    }
    const probability=new Q(ever,1n<<128n);frac(q.finite_paths.crossing_probability,probability,"exact ever-crossing probability");frac(q.finite_paths.allocated_grid_budget,new Q(13n,280n),"all-time finite grid budget");check(probability.cmp(0n)>0&&probability.cmp(new Q(13n,280n))<=0,"positive crossing within allocated budget",probability,new Q(13n,280n));
    audit.exact_probability=probability.toString();audit.ever_crossed_paths=String(ever);audit.first_crossing_prefix=q.finite_paths.rows.find(row=>row.first_crossing_paths>0n)?.n.toString();
    audit.current_section="same-prefix error boxes";const boxes=[];
    for(let i=135;i<=136;i++){
      audit.current_index=i;const call=q.calls[i],args=call.arguments,answer=call.returned_value;equal(call.name,"apply_radius","error-box function");equal(call.error,null,"error-box error");equal(call.returned_value_recorded,true,"error-box retained");
      const [d,g,c,width,sample,deploy,radius]=args;equal(d,2n,"fixed error-box dimension");frac(g,1n,"fixed exposure support");frac(c,1n,"fixed fee support");
      const r=grid(radius,[radius.alpha,radius.epoch,radius.key_count,radius.positive_coordinates,radius.count,radius.maximum_index],call.journal.grid_recheck);
      const caps=[...Array(Number(d)).fill(qq(g)),...Array(Number(d)).fill(qq(g).mul(g)),...Array(Number(d)).fill(qq(g).mul(c)),qq(c),qq(c).mul(c)];
      const expected=caps.map((cap,k)=>{const v=cap.mul(r).add(qq(width[k])).add(qq(sample[k])).add(qq(deploy[k]));return less(v,cap)?v:cap;});
      for(let k=0;k<expected.length;k++){frac(answer.errors[k],expected[k],"coordinate error");frac(answer.radius[k],caps[k].mul(r),"coordinate radius");frac(call.journal.completed_errors[k],expected[k],"retained coordinate error");}
      equal(answer.unresolved_width,width,"unresolved widths retained");equal(answer.sampling_bias,sample,"sampling biases retained");equal(answer.deployment_bias,deploy,"deployment biases retained");equal(call.journal.checked_operations,35n,"error-box arithmetic count");equal(call.journal.current_coordinate,null,"error-box completed cursor");boxes.push(expected);
    }
    function bound(e){const sum=(a,b)=>qq(a).add(qq(b));const em=sum(e[0],e[1]),ea=sum(e[2],e[3]),eb=sum(e[4],e[5]),ec=qq(e[6]),ed=qq(e[7]),mean=em.mul(2n).add(ec),second=ea.mul(4n).add(eb.mul(4n)).add(em.mul(6n)).add(ed).add(ec.mul(3n)),variance=second.add(mean.mul(3n)),risk=mean.add(variance.div(8n));return{mean_error:mean,centered_second_error:second,variance_error:variance,risk_function_error:risk,backup_error:risk.div(2n)};}
    for(let i=0;i<2;i++){const row=q.direct_bound_comparisons[i],original=old.calls[134+i].returned_value;equal(row.physical_prefix,8192n,"same submission prefix");equal(row.unchanged_width,original.unresolved_width,"same unresolved physical width");const b=bound(boxes[i]),ob=bound(original.errors);for(const key of Object.keys(b)){frac(row.grid_bound[key],b[key],"new NDU error:"+key);frac(row.original_bound[key],ob[key],"saved NDU error:"+key);}for(const k of ["policy_bound_admitted","actual_h_slope_verified","unknown_costs_settled"])equal(row[k],false,"conditional NDU scope:"+k);if(!audit.backup_errors)audit.backup_errors=[];audit.backup_errors.push({name:row.name,original:ob.backup_error.toString(),grid:b.backup_error.toString(),ratio:b.backup_error.div(ob.backup_error).toString()});}
    audit.current_section="all saved radius comparisons";equal(q.radius_comparisons.length,134,"comparison count");let smaller=0,equalCount=0,larger=0;
    q.radius_comparisons.forEach((row,i)=>{const baseline=i<6?old.calls[i].returned_value[2]:old.finite_paths.rows[i-6].radius,newr=radii[i];frac(row.baseline,baseline,"comparison baseline");frac(row.grid,newr,"comparison new");frac(row.difference,qq(baseline).sub(newr),"comparison difference");frac(row.grid_over_baseline,newr.div(qq(baseline)),"comparison ratio");equal(row.strictly_smaller,less(newr,qq(baseline)),"comparison order");equal(row.joint_minimum_used,false,"no unbudgeted minimum");const c=newr.cmp(qq(baseline));if(c<0)smaller++;else if(c===0)equalCount++;else larger++;});audit.radius_comparison_counts={smaller,equal:equalCount,larger};
    audit.current_section="fixed refusals";const messages=["alpha outside (0,1)","positive submitted count required","epoch bound","coordinate count bound","fixed grid index bound","exponential integer loop bound","pending width outside support","negative sampling conditional-mean bias","negative deployment conditional-mean bias","grid object does not match its exact declared construction","positive coordinate family mismatch","fraction bit bound"];
    for(let i=0;i<12;i++){audit.current_index=137+i;const call=q.calls[137+i];equal(call.name,i<6?"grid_radius":"apply_radius","refusal function");equal(call.expected_refusal,messages[i],"fixed expected refusal");equal(call.error,{type:"ValueError",message:messages[i]},"exact actual refusal");equal(call.returned_value_recorded,false,"no fabricated return");equal(call.journal.status,"REFUSED","refusal terminal");equal(call.journal.first_error,call.error,"retained first error");}
    for(const [refIndex,normalIndex] of [[146,134],[148,0]]){const original=q.calls[normalIndex];grid(original.returned_value,original.arguments,q.calls[refIndex].journal.grid_recheck);}
    const loop=q.calls[142].journal,tail=q.calls[148].journal;equal([BigInt(loop.completed_grid_points.length),loop.grid_members_completed],[1n,1n],"integer-refusal earlier point");equal([loop.current_integer_prefix.index,loop.current_integer_prefix.exponent,loop.current_integer_prefix.phase],[1n,48n,"INTEGER_LOOP"],"integer-refusal current prefix");check(loop.current_integer_prefix.left>loop.current_integer_prefix.right,"integer refusal inequality");
    equal([BigInt(tail.completed_radii.length),BigInt(tail.completed_errors.length),tail.current_coordinate.index,tail.current_coordinate.stage],[7n,7n,7n,"ERROR_SUM"],"fraction-refusal retained coordinates");frac(tail.current_coordinate.radius,1n,"fraction-refusal radius");equal(tail.maximum_fraction_bits,257n,"fraction-refusal actual bit growth");equal(q.finite_paths.two_families_joint_coverage_claimed,false,"no joint family claim");
    audit.status="PASS";audit.current_section=null;audit.current_index=null;return audit;
  }catch(error){audit.status="FAILED";audit.first_error={type:error.name,message:error.message};return audit;}
}
