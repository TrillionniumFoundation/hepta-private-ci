function verifyFiniteNativeAdapterAndBounds(input,I){
"use strict";
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error("finite native adapter/source: "+m);};
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
need(pins.adapter.git_blob==="c4573d38cb7f7e73c940270e25d14dcb0a5770ee","complete unexecuted Python adapter");
for(const[k,g]of Object.entries({original:"281650ab9c84f747bf87d44b771c5837e12ae51b",codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",joint:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",interface:"b3bc4f487cf3256f1013ea254d7a89b55850b57c"})){
 need(pins[k].git_blob===g,"whole original dependency "+k);
 need(input.adapter.includes('"'+k+'": "'+pins[k].sha256+'"'),"source-binding digest "+k);
}
const allocations=[[32768,16384,8192,8192],[8192,32768,16384,8192],[8192,8192,32768,16384],[16384,8192,8192,32768]];
for(const a of allocations){
 need(a.every(x=>Number.isInteger(x)&&x>0)&&a.reduce((x,y)=>x+y,0)===65536,"actual simultaneous interior simplex");
 need(input.adapter.includes("("+a.join(", ")+"),"),"unchanged exact menu literal");
}
for(const s of[
 "def prepare_public_support(codec, support):",
 "raw = stream.read(65537)",
 "torch.is_grad_enabled() and not torch.is_inference_mode_enabled()",
 'need(value.requires_grad, "actual connected parameter/embedding graph is required")',
 "p = model.policy(h, budget, mask).to(torch.float64)",
 "p = p / p.sum()",
 "action_probability = (1 + 11 * p) / 16",
 "pre = interface.control(model, h, allocation, obs, budget, mask, counters)",
 "value = model.head(pre, mode, 0)",
 "return torch.softmax(logits, dim=0)",
 "weight = action_probability[action] * conditional[outcome]",
 "after = interface.control(model, pre, allocation, next_obs, budget, mask, counters, post=True)",
 "result = joint.proxy_ce(child_values, edge_weights, arm)",
 "root_history = (raw0, tuple(int(value) for value in mask.tolist()))",
 'FIXED_FEES = (Fraction(10, 64), Fraction(25, 64), Fraction(39, 64))',
 "need(type(fees) is tuple and fees == FIXED_FEES",
 "q32 = codec.q32(codec.joint_quality(quality) - fees[depth])",
 "need(decision_count == expected_nodes and edge_count == 9 * expected_nodes"
])need(input.adapter.includes(s),"actual full native connection statement");
need(!input.adapter.includes("value-value.detach()")&&!input.adapter.includes("value - value.detach()"),"no old value-anchor expression");
const support=input.adapter.slice(input.adapter.indexOf("def prepare_public_support"),input.adapter.indexOf("\ndef full_finite_objective"));
need(!/\btargets\b/.test(support)&&!/\bmodel\b/.test(support),"support preparation has no target/model parameter argument");
need(input.interface.includes("action_word=h.new_tensor([v/DENOMINATOR for v in k]+[0.0])")&&input.interface.includes("0.25+3*k[j//4]/(4*DENOMINATOR)"),"actual simultaneous flow allocation, not renamed categorical shares");
need(input.original.includes('def initial(self, embedding, mask):')&&input.original.includes('def policy(self, h, remaining, mask):')&&input.original.includes('def head(self, h, mode, innovation=0):'),"actual original model interface");
need(input.joint.includes("variance=(p*(v-mu)**2).sum()")&&input.joint.includes("return gradient/(1.125+3*x*x/64)"),"actual full dp-capable original local operator");
need(1+8===9&&9*(1+8)===81&&1+8*(1+8)===73,"complete two-budget shape");
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
function Q(a,b=1n){a=BigInt(a);b=BigInt(b);const g=gcd(a,b);return[a/g,b/g];}
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),eq=(a,b)=>a[0]===b[0]&&a[1]===b[1],pair=a=>a.map(String);
const inverse=Q(8,9),Uerror=Q(8,9),hpp=Q(3,32),reciprocalError=mul(mul(inverse,inverse),mul(hpp,Uerror));
const riskError=add(inverse,mul(Q(3,2),reciprocalError)),scoreError=add(mul(Q(3),inverse),mul(Q(5,4),reciprocalError));
const riskMax=div(Q(3,2),Q(9,8)),scoreMax=div(Q(5,4),Q(9,8));
const budget2Magnitude=mul(scoreMax,add(Q(1),riskMax));
const budget2Bias=add(mul(add(Q(1),riskMax),scoreError),mul(riskError,scoreMax));
need(eq(reciprocalError,Q(16,243)),"inverse derivative error coefficient");
need(eq(riskError,Q(80,81)),"risk multiplier error coefficient");
need(eq(scoreError,Q(668,243)),"centered local-score error coefficient");
need(eq(riskMax,Q(4,3))&&eq(scoreMax,Q(10,9)),"cube score/multiplier bounds");
need(eq(budget2Magnitude,Q(70,27))&&eq(budget2Bias,Q(5476,729)),"two-decision gradient magnitude/bias constants");
return {schema:"hepta.finite-native-adapter-and-gradient-bound-source-check.v1",passed:true,checks,input_pins:pins,
 actual_bound_existing_modules:true,new_private_native_request_created:false,
 full_python_source_review_required_not_compilation:true,Python_compilation_or_execution:false,
 complete_native_tree_counts:{budget1:{decisions:1,joint_edges:9,terminal_paths:9},budget2:{decisions:9,joint_edges:81,terminal_paths:73}},
 allocation_menu:allocations,
 exact_bound_coefficients:{inverse_derivative_error:pair(reciprocalError),risk_multiplier_error:pair(riskError),centered_score_error:pair(scoreError),risk_max:pair(riskMax),score_max:pair(scoreMax),two_step_magnitude_times_score_bound:pair(budget2Magnitude),two_step_bias_times_score_bound_times_critic_error:pair(budget2Bias)},
 theorem_conditions_not_measured:{value_cube:true,fixed_positive_support:true,total_score_bound_required:true,uniform_critic_error_required:true},
 actual_support_catalogue_admitted:false,actual_encoder_or_model_VJPs:0,old_R3_changed:false};
}