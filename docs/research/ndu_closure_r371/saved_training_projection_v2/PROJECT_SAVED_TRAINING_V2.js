function exactSavedNumbers(){
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
const q=(n,d=1n)=>{if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>q(a[0]*b[1],a[1]*b[0]),abs=a=>[a[0]<0n?-a[0]:a[0],a[1]],lt=(a,b)=>a[0]*b[1]<b[0]*a[1];
const lift=x=>{if(!Number.isFinite(x))throw Error("nonfinite saved number");const v=new DataView(new ArrayBuffer(8));v.setFloat64(0,x,false);const u=v.getBigUint64(0,false),e=Number((u>>52n)&2047n),f=u&((1n<<52n)-1n),m=e===0?f:(1n<<52n)+f,p=e===0?-1074:e-1075,n=(u>>63n)?-m:m;return p<0?q(n,1n<<BigInt(-p)):q(n<<BigInt(p));};
const mean=a=>div(a.reduce(add,q(0n)),q(BigInt(a.length))),sq=a=>mul(a,a),view=a=>({n_hex:(a[0]<0n?"-0x"+(-a[0]).toString(16):"0x"+a[0].toString(16)),d_hex:"0x"+a[1].toString(16),display:Number(a[0])/Number(a[1])});
return{q,add,sub,mul,div,abs,lt,lift,mean,sq,view};}

function projectSavedTraining(result,math){
const {q,add,sub,mul,div,abs,lt,lift,mean,sq,view}=math,beta=lift(.1),rows=[],comparisons=[];
for(const arm of result.arms)for(const phase of ["initial","final"])for(const split of ["validation","test"]){
 const e=arm[phase][split],ys=e.content.continuation;if(ys.length!==128||e.content.image.per_example_mse.length!==64||e.content.speech.per_example_mse.length!==64)throw Error("fixed data shape");
 const y=ys.map(lift),im=y.slice(0,64),sp=y.slice(64),m=mean(y),mi=mean(im),ms=mean(sp),vi=mean(im.map(a=>sq(sub(a,mi)))),vs=mean(sp.map(a=>sq(sub(a,ms)))),v=mean(y.map(a=>sq(sub(a,m)))),within=div(add(vi,vs),q(2n)),between=div(sq(sub(mi,ms)),q(4n));
 if(sub(v,add(within,between))[0]!==0n)throw Error("variance decomposition");
 const deviation=y.reduce((mx,a)=>{const z=abs(sub(a,m));return lt(mx,z)?z:mx;},q(0n)),bound=mul(beta,deviation);if(!lt(bound,q(1n)))throw Error("positive continuation weights");
 rows.push({arm:arm.arm,phase,split,atoms:128,mean_exact_lift:view(m),variance_exact_lift:view(v),within_task_variance:view(within),between_task_variance:view(between),between_fraction:view(div(between,v)),relative_F_weight_deviation_upper:view(bound),saved_float_mean:e.common_ndu_objective.mean,saved_float_variance:e.common_ndu_objective.variance,exact_minus_saved_mean:view(sub(m,lift(e.common_ndu_objective.mean))),exact_minus_saved_variance:view(sub(v,lift(e.common_ndu_objective.variance)))});
}
for(const arm of result.arms)for(const split of ["validation","test"]){const end=arm.final[split],start=arm.initial[split],sil=result.baselines.rows.find(b=>b.split===split&&b.name==="mean_image_silence");comparisons.push({arm:arm.arm,split,common_u_gain:view(sub(lift(end.common_ndu_objective.value),lift(start.common_ndu_objective.value))),speech_mse_gain:view(sub(lift(end.content.speech.mean_mse),lift(start.content.speech.mean_mse))),speech_mse_to_silence_ratio:view(div(lift(end.content.speech.mean_mse),lift(sil.content.speech.mean_mse)))});}
return{schema:"hepta.r371.saved_training_mixture_projection.v2",input_status:result.status,source_scope:"exact binary64 lifting of stored RESULT numbers; no Tensor load, model, root, gradient or retraining",recovery_note:"V1 in-memory source/results were lost in runtime replacement. V2 reconstructs the same saved arithmetic and explicitly labels F weights. This is a second saved-data projection, not a second scientific training run.",beta_word:"3fb999999999999a",weight_definition:"w_i=dF/dY_i=h'(U)*dU/dY_i",pointwise_bound:"|w_i/p_i-1| <= beta * max_j |Y_j-mu| because sqrt(1+v)>=1",joint_semantic_law_identified:false,new_model_calls:0,new_root_calls:0,new_backward_calls:0,new_training_updates:0,variance_rows:rows,quality_comparisons:comparisons};
}
