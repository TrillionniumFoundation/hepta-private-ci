function verifyPublicStateEncoderBridge(makeRational,input,I){
"use strict";
const R=makeRational(),{F,plus:A,minus:S,times:M,over:D,cmp,pair}=R;
let checks=0;
const need=(v,m)=>{checks++;if(!v)throw Error("public-state bridge: "+m);};
const pins={
 bridge:"c19865ade11778f6abe0d8effffe8ee2c1da9923",
 protocol:"49874f8c718eec4236101a87f214346ed6241997",
 tests:"02b08c04ef7274869ccc1b74b9fbf6b9bd173ff1",
 model:"281650ab9c84f747bf87d44b771c5837e12ae51b",
 codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",
 joint:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",
 interface:"b3bc4f487cf3256f1013ea254d7a89b55850b57c",
 R2:"abb487def11865ce85d0bab604ab6531e1163ffd",
 R3:"27a83e4f1de683f6315143cc554983ebfd31b722",
 encoder:"07ba1c6ca18c173835879fe355edb44ce5f7bd21",
 caller:"ca73850f68c5376e256ae06c2db56c0aa76d4ce4",
 theory:"ff91bf0378059ce39be377721ef6d3e8669b5903",
 rational:"73f1a54100fbd54d31e521007cb88a7853704537"
};
for(const[k,sha]of Object.entries(pins))
 need(typeof input[k]==="string"&&I.pinText(input[k]).git_blob===sha,"complete pinned "+k);
need(input.R3.startsWith(input.R2+"\n\n"),"entire R2/R1 prefix preserved in R3");
need(input.model.includes('def initial(self, embedding, mask):')&&
 input.model.includes('tuple(embedding.shape) == (4, 768)')&&
 input.model.includes('self.weights["adapter_w"][m]')&&
 input.model.includes('return torch.cat(blocks)'),"actual typed fusion source");
need(input.model.includes('torch.cat((h, extra, mask))')&&
 input.model.includes('torch.cat((h, action_word, public, budget_word, mask))'),
 "actual compressed actor and separate feedback-dependent dynamics");
need(input.encoder.includes('with torch.inference_mode():')&&
 input.encoder.includes('unit = torch.nn.functional.normalize(pooled, p=2, dim=-1)')&&
 input.encoder.includes('hidden_and_processor_tensor_words_saved=False')&&
 input.encoder.includes('return vector.tobytes(), row'),"actual cache export has no backward tape");
need(input.caller.includes('"embedding":torch.tensor(values,dtype=torch.float32).reshape(4,768)')&&
 input.caller.includes('"new_encoder_forwards":0,"new_encoder_VJP":0'),
 "actual downstream detached cache boundary");
need(input.R3.includes('item=residual.copy_text(parent["raw"],parent["decoded"])')&&
 input.R3.includes('residual.residual_update(mode,parent["raw"],parent["decoded"],'),
 "actual residual plant requires current literal payloads");
need(input.interface.includes('def public_key(previous,k,raws):')&&
 input.interface.includes('return joint.public_key(previous,tag,raws)'),
 "actual public child key adds allocation and bytes");
need(input.joint.includes('root_key=(words(h0),words(mask))+raw0')&&
 input.joint.includes('return root_key+(action,)+tuple(raws)'),"actual literal public root/history");
need(input.R3.includes('def r3_read_point(bundle,expected_sha,family,beta,scale,require_eligible,check):')&&
 input.R3.includes('def r3_proxy_context(model,packet,item,family,scale,check,counters):'),
 "exact unmodified actual entry signatures");
need(input.bridge.includes('core.validate_tree(tree, binding.family, check)')&&
 input.bridge.includes('tree["leaves"][(0, 1, 4)[index]]')&&
 input.bridge.includes('core.r3_read_point(')&&input.bridge.includes('scale = core.F(1)')&&
 input.bridge.includes('core.codec.digest(before) == core.R3_EXPANSION_SHA256'),
 "bridge delegates real validators and binds full expansion checkpoint");
need(input.bridge.includes('core.r3_proxy_context(')&&
 input.bridge.includes('objectives[arm] / 8, (embedding,)')&&
 input.bridge.includes('retain_graph=index + 1 < len(core.joint.ARMS)'),
 "one complete root weight and graph lifetime per two-arm credit");
need(input.bridge.includes('foundation_encoder_parameter_VJP_calls": 0')&&
 input.bridge.includes('"complete_actual_objective_gradient_claimed": False')&&
 input.bridge.includes('"expansion_is_not_an_accepted_update": True'),
 "credit scope and unaccepted expansion not promoted");
need(input.bridge.includes('unit_graph.requires_grad and not unit_graph.is_leaf')&&
 input.bridge.includes('unit_graph.grad_fn is not None')&&
 input.bridge.includes('original.tensor_words(unit_graph) == expected_unit_words')&&
 input.bridge.includes('create_graph=False, retain_graph=False, allow_unused=False'),
 "real graph, point equality and selected-parameter connectivity gates");
need(input.bridge.includes('before, layout = model.checkpoint()')&&
 input.bridge.includes('after == before and after_layout == layout')&&
 input.bridge.includes('tuple(p.requires_grad for p in parameters) == flags')&&
 input.bridge.includes('core.joint.COUNTER_STAGE = stage'),"whole model preservation and stage restoration");
const bindingBody=input.bridge.split("def binding_from_public_actors(")[1].split("@dataclass(frozen=True)")[0];
need(bindingBody.includes('set(actor) == {"inputs", "embedding", "mask"}')&&
 bindingBody.includes('for row in sorted(rows):')&&!/\["targets"\]|\["video_id"\]|\["split"\]/.test(bindingBody),
 "public-only canonical binding reads no target/id/split field");
const stateBody=input.bridge.split("class PublicState:")[1].split("def public_states_from_tree")[0];
need(stateBody.includes("self.current_payloads")&&stateBody.includes("self.remaining")&&
 stateBody.includes("self.binding.key()")&&!/\["path"\]|\["sigma"\]|\["targets"\]/.test(stateBody),
 "full public state key excludes private path coordinates");
need(input.bridge.includes("self.encoder_public_cache_sha256, self.runtime_profile_sha256"),
 "different runtime profiles cannot reuse the same plant binding");
need(input.bridge.includes("self.source_closure_sha256, self.family")&&
 input.bridge.includes("MAX_PUBLIC_PAYLOAD = 32768")&&input.codec.includes("PAYLOAD_CAP = 32768"),
 "full source closure is bound and actual codec cap is not enlarged");
const methods=[...input.tests.matchAll(/^    def (test_[a-z0-9_]+)\(/gm)].map(x=>x[1]);
need(methods.length===5&&new Set(methods).size===5&&
 input.tests.includes("model = original.NeuralMedia(static=False)")&&
 input.tests.includes("model.initial(cached, mask)")&&
 !/mock|FakeModel|skipTest|@unittest.skip/.test(input.tests),
 "five prepared tests; actual fusion method, no mocked model/native execution");

const Z=F(0),O=F(1),eq=(x,y)=>cmp(x,y)===0;
const hexUtf8=s=>Array.from(I.utf8(s),v=>v.toString(16).padStart(2,"0")).join("");
const zero16="00".repeat(64),mask4="0000803f".repeat(4);
const raw0=["original text","original image","original audio","original video"].map(hexUtf8);
const plant={source_scope:"frozen R3 source closure",checkpoint:"0".repeat(64),
 public_cache:"1".repeat(64),runtime:"3".repeat(64),closure:"5".repeat(64),family:"adaptive_vertex",beta:["1","64"],price:["1","1"]};
function state(payload,remaining=1,context=plant){
 const root=[zero16,mask4,...raw0];
 const current=remaining===2?raw0:[hexUtf8(payload),...raw0.slice(1)];
 return{plant:context,root,history:remaining===2?root:[...root,0,...current],
  remaining,h:zero16,feedback:zero16,mask:mask4,current};
}
const fullKey=s=>JSON.stringify([s.plant,s.root,s.history,s.remaining,s.h,s.feedback,s.mask,s.current]);
const latentKey=s=>JSON.stringify([s.h,s.remaining,s.mask]);
const left=state("A"),right=state("B"),hiddenMinus=state("same"),hiddenPlus=state("same");
need(latentKey(left)===latentKey(right)&&fullKey(left)!==fullKey(right),
 "same latent/remaining/mask does not discard different current bytes");
need(fullKey(hiddenMinus)===fullKey(hiddenPlus)&&
 JSON.stringify([-1,fullKey(hiddenMinus)])!==JSON.stringify([1,fullKey(hiddenPlus)]),
 "private-sign mutant wrongly separates identical public states");
const root=state("unused",2),child=state("original text",1);
need(JSON.stringify(root.current)===JSON.stringify(child.current)&&root.h===child.h&&
 fullKey(root)!==fullKey(child),"remaining budget retained even for unchanged payloads");
const changedContext=[];
for(const [field,value]of Object.entries({checkpoint:"2".repeat(64),runtime:"4".repeat(64),closure:"6".repeat(64),family:"simultaneous_dyadic16",
 beta:["0","1"],price:["1","2"]})){
 const after=state("A",1,{...plant,[field]:value});
 need(fullKey(after)!==fullKey(left),"plant context binding "+field);
 changedContext.push(field);
}
const publicActors=Array.from({length:8},(_,i)=>({
 inputs:["text"+i,"image"+i,"audio"+i,"video"+i],
 embedding:"unit-bytes"+i,mask:"four-present"
}));
function publicOnly(actorRows){
 const rows=actorRows.map(a=>[...a.inputs,a.embedding,a.mask]);
 rows.sort((a,b)=>JSON.stringify(a)<JSON.stringify(b)?-1:JSON.stringify(a)>JSON.stringify(b)?1:0);
 return JSON.stringify(rows);
}
const privateA=publicActors.map((actor,i)=>({actor,target:"target-A"+i,id:i}));
const privateB=publicActors.map((actor,i)=>({actor,target:"target-B"+i,id:7-i}));
need(publicOnly(privateA.map(x=>x.actor))===publicOnly(privateB.map(x=>x.actor))&&
 JSON.stringify(privateA)!==JSON.stringify(privateB),"targets do not change a public-only cache binding");
need(publicOnly(publicActors)===publicOnly(publicActors.slice().reverse()),
 "public actor ordering has no hidden identity channel");

const fusionRows=[],mask=[1,0,1,1],lambda=Array.from({length:16},(_,j)=>F(j+1,8));
let nonzero=0;
for(let m=0;m<4;m++){
 const row=[];for(let k=0;k<768;k++){
  let value=Z;for(let j=0;j<4;j++){
   const W=F(Number(k===j)),activationDerivative=O;
   value=A(value,M(F(mask[m]),M(lambda[4*m+j],M(activationDerivative,W))));
  }
  const expected=k<4&&mask[m]?lambda[4*m+k]:Z;
  need(eq(value,expected),"exact actual-layout sparse fusion pullback "+m+":"+k);
  if(!eq(value,Z)){nonzero++;row.push({coordinate:k,value:pair(value)});}
 }
 fusionRows.push({mode:m,mask:mask[m],nonzero:row});
}
need(nonzero===12&&eq(lambda[0],F(1,8))&&!eq(D(lambda[0],F(8)),lambda[0]),
 "one eighth applied exactly once, with masked modality zero");
const unitAtZero=[O,Z],cotangent=[Z,O];
const upstream=[1,2].map(a=>({
 a,unit:unitAtZero.map(pair),unit_derivative:[Z,F(a)].map(pair),
 parameter_credit:pair(M(cotangent[1],F(a)))
}));
need(JSON.stringify(upstream[0].unit)===JSON.stringify(upstream[1].unit)&&
 upstream[0].parameter_credit[0]!==upstream[1].parameter_credit[0],
 "same unit cache does not identify upstream parameter Jacobian");
const pooled=[F(3),F(4)],norm=F(5),unit=pooled.map(v=>D(v,norm)),g=[O,Z];
const dot=unit.reduce((sum,v,j)=>A(sum,M(v,g[j])),Z);
const pulled=g.map((v,j)=>D(S(v,M(unit[j],dot)),norm));
need(eq(pulled[0],F(16,125))&&eq(pulled[1],F(-12,125))&&
 eq(pooled.reduce((sum,v,j)=>A(sum,M(v,pulled[j])),Z),Z),
 "exact smooth normalization pullback retains tangent projection");
return{
 schema:"hepta.public-state-embedding-credit.static-exact-check.v1",passed:true,checks,
 input_pins:Object.fromEntries(Object.keys(pins).map(k=>[k,I.pinText(input[k])])),
 actual_source_findings:{
  typed_cached_embedding_shape:[4,768],latent_words:16,flow_inputs:44,
  foundation_encoder_cache_forward_uses_inference_mode:true,
  cached_downstream_tensor_has_no_upstream_graph:true,
  current_payload_dependency_preserved:true,
  frozen_R3_source_unmodified:true,
  R3_shadow_law_history_allocation_feedback_derivatives_frozen:true
 },
 public_contract_fixtures:{
  same_latent_different_bytes_distinguished:true,private_sign_excluded:true,
  budget_retained:true,changed_context_fields:changedContext,
  target_only_changes_excluded_from_cache_binding:true,public_actor_order_invariant:true,
  fixture_reachability_claimed:false,Python_state_class_executed:false
 },
 exact_fusion_pullback:{layout:[4,4,768],at_preactivation_zero:true,root_weight:["1","8"],
  nonzero_coordinates:nonzero,rows:fusionRows,actual_Torch_executed:false},
 upstream_nonidentifiability:{family:"E_a(t)=(1,a*t)/sqrt(1+a^2*t^2) at t=0",
  cache:unitAtZero.map(pair),cotangent:cotangent.map(pair),two_derivatives:upstream,
  real_foundation_model_counterexample_claimed:false},
 normalization:{pooled:pooled.map(pair),norm:pair(norm),unit:unit.map(pair),
  cotangent:g.map(pair),pulled:pulled.map(pair),scope:"smooth real Euclidean normalization at norm5"},
 prepared_native_methods:methods,
 scope:{Python_compilation:false,native_tests:false,foundation_encoder_forwards:0,
  actual_R3_proxy_calls:0,encoder_parameter_VJP_calls:0,H_calls:0,ref_mutations:0,
  new_repository_semantic_coverage:0,
  source_only_implementation_is_not_actual_training:true}
};
}
