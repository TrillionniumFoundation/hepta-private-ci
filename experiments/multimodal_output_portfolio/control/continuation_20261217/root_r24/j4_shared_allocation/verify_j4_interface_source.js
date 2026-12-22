function verifyJ4InterfaceSource(input,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const pins={
source:"b3bc4f487cf3256f1013ea254d7a89b55850b57c",
contract:"55f032cfa007ade1fca2c9a10c30c62a00a8eece",
model:"281650ab9c84f747bf87d44b771c5837e12ae51b",
joint:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",
ndu:"496220f29ebef58f818ae9a0331ce38c8f664295",
math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f",
adapter:"aaf813a7d9b1ec985d93a74096bfc5412e8969cb",
gzip:"12e222b5b90ed8907c64b1f09ef0d65212f96904",
strongProtocol:"05795519c3895d17dd723b910126774c08bf0aa4",
strongReport:"eb74da9765b7d520d9241012c2b63c97df06e040"};
for(const [k,p] of Object.entries(pins))need(I.pinText(input[k]).git_blob===p,"complete fixed source "+k);
const p=JSON.parse(input.contract),s=input.source;
need(p.source.git_blob===pins.source&&p.total_parameter_words===827123&&p.new_parameter_words===0,"contract and unchanged parameter layout");
need(4*4*768+16===12304&&32*44+32+16*32+16===1968&&5*22+5===115&&
(16448+3072+16000+12288)*17===812736&&p.parameter_map.reduce((a,x)=>a+x.words,0)===827123,"exact parameter counts");
need(s.includes('return joint.control(model,h,a,observation,remaining,mask,counters,post=post)'),"vertex directly delegates frozen original operator");
need(s.includes('action_word=h.new_tensor([v/DENOMINATOR for v in k]+[0.0])')&&
s.includes('budget_word=h.new_tensor([int(i==remaining-1) for i in range(3)])')&&
s.includes('x=torch.cat((h,action_word,observation,budget_word,mask))'),"exact44 input assembly");
need(s.includes('drift=torch.tanh(model.linear("flow2",torch.tanh(model.linear("flow1",x))))')&&
s.includes('gain=h.new_tensor([0.25+3*k[j//4]/(4*DENOMINATOR) for j in range(16)])')&&
s.includes('result=torch.tanh(h+float(joint.CONTROL_STEP)*drift)'),"same nonlinear flow and exact pre gain");
need(s.includes('tag=a if a is not None else b"allocation-dyadic16-v1\\0"+b"".join(v.to_bytes(3,"big") for v in k)')&&
s.includes('return joint.public_key(previous,tag,raws)'),"full allocation and actual outputs in public history");
need(s.includes('set(packet)=={"inputs","embedding","mask"}')&&
s.includes('mask==1')&&s.includes('head=model.head(value,mode,sigma)')&&
s.includes('codec.decode(mode,raw)')&&s.includes('codec.emit(mode,tokens)'),"actual complete target-free joint pipeline");
need(s.includes('n=1<<60; quota=[n*v for v in p]')&&s.includes('"fine64_q":F(n+11*fine[4],1<<64)'),"correct original latent Hamilton precision and final64 denominator");
need(input.ndu.includes("FINE_N, FINE_DENOMINATOR, Q32, GRID = 1 << 60, 1 << 64, 1 << 32, 1 << 80"),"unchanged native law constants");
need(input.joint.includes('need(len(raw0)==4')&&input.joint.includes('len(leaves)==73')&&input.ndu.includes('need(len(nodes) == 9'),"explicit new7 versus old73 and3 versus9 boundary");
const width=p.control.input_word_offsets;
need(same(width.map(x=>[x.begin,x.end_exclusive]),[[0,16],[16,21],[21,37],[37,40],[40,44]]),"whole feature offsets");
const D=65536,cat=[];
for(let a=0;a<=4;a++)for(let b=0;b<=4-a;b++)for(let c=0;c<=4-a-b;c++)cat.push([a,b,c,4-a-b-c].map(v=>v*16384));
need(cat.length===35&&new Set(cat.map(JSON.stringify)).size===35,"quarter subset only");
for(const k of cat){
 need(k.every(v=>Number.isInteger(v)&&0<=v&&v<=D)&&k.reduce((a,b)=>a+b,0)===D,"legal allocation subset");
 const a=k.findIndex(v=>v===D),word=k.map(v=>v/D).concat(0),gain=k.map(v=>(D+3*v)/(4*D));
 need(word.reduce((x,y)=>x+y,0)===1&&gain.reduce((x,y)=>x+y,0)===1.75,"simplex and fixed coefficient budget");
 for(const v of word.concat(gain))need(Math.fround(v)===v,"exact F32 dyadic coefficients");
 if(a>=0)need(same(word,[0,1,2,3,4].map(m=>+(m===a)))&&same(gain,[0,1,2,3].map(m=>m===a?1:.25)),"vertex exact onehot and block gain");
}
need(4*D<=2**24,"every dyadic16 gain numerator fits exact F32 significand");
const legal=k=>Array.isArray(k)&&k.length===4&&k.every(v=>typeof v==="number"&&Number.isInteger(v)&&0<=v&&v<=D)&&k.reduce((a,b)=>a+b,0)===D;
const bad=[[-1,0,1,D],[0,0,0,4],[D,0,0],[D,0,0,0,0],[D-.5,.5,0,0],[true,D-1,0,0]];
for(const k of bad)need(!legal(k),"explicit invalid allocation");
const per={initial:1,policy:3,pre_flow:3,post_flow:6,head:24,emit:24,decode:28,feedback:28,model_methods:37};
need(same(p.per_context_calls,per),"one complete seven-leaf physical tree count");
for(const [name,n] of [["train8_per_arm_calls",8],["both_arms_train8_calls",16]])
 for(const [key,value] of Object.entries(per))need(p[name][key]===value*n,"complete arm budget "+name+" "+key);
need(1+2*(1+2)===7&&4+6*4===28&&1+3+3+6+24===37,"tree ledger arithmetic");
need(p.separate_four_vertex_diagnostic.both_arms_train8_pre_flow===3*4*16,"separate distinctness diagnostic cost");
const J=eval("("+input.adapter+")")(I,input.math),E=J.E;
const {R,F,P,add,sub,mul,div,cmp,eq,sum,Z,O}=E;
const decoded=eval("("+input.gzip+")")(input.legacyCohortBase64,2*1024*1024,I);
function pinBytes(v){const prefix=I.utf8("blob "+v.length+"\0"),all=new Uint8Array(prefix.length+v.length);all.set(prefix);all.set(v,prefix.length);return{bytes:v.length,sha256:I.sha256(v),git_blob:I.sha1(all)};}
const cohortPin=pinBytes(decoded.compressed);
need(cohortPin.git_blob==="5d290d246a577dc6b0f641e13b23afc344be54da","whole actual prior cohort gzip");
need(decoded.raw.every(x=>x<128),"prior canonical ASCII JSON");let text="";for(let i=0;i<decoded.raw.length;i++)text+=String.fromCharCode(decoded.raw[i]);
const bundle=JSON.parse(text);need(bundle.route==="identity"&&bundle.items.length===8,"actual prior identity cohort only");
function ham(v,N){const q=v.map(x=>mul(R(N),x)),k=q.map(x=>x[0]/x[1]),left=N-k.reduce((a,b)=>a+b,0n);
 need(0n<=left&&left<BigInt(v.length),"finite exact Hamilton residual");
 const order=k.map((_,j)=>j).sort((a,b)=>-cmp(sub(q[a],R(k[a])),sub(q[b],R(k[b])))||a-b);
 for(let j=0;j<Number(left);j++)k[order[j]]++;return k;
}
function collapsed(node){
 const v=node.normalized_represented_probabilities.map(F);
 need(v.length===5&&eq(sum(v),O),"actual normalized full five-word record");
 const old=ham(v,11n).map(x=>x+1n),fine=ham(v,1n<<60n);
 const stops={continuous_q:div(add(O,mul(R(11),v[4])),R(16)),
 fine64_q:R((1n<<60n)+11n*fine[4],1n<<64n),legacy_hamilton16:R(old[4],16)};
 const independently=E.laws(node);
 for(const law of E.L)need(eq(stops[law],independently[law][4]),"unchanged law then collapse, not binary refloor");
 return stops;
}
const rows=[],hist={coarse:{},fine:{},vertex:{}},allStops=[];
for(let c=0;c<8;c++)for(let j=0;j<9;j++){
 const node=bundle.items[c].nodes[j],stops=collapsed(node),v=node.normalized_represented_probabilities.map(F),z=sum(v.slice(0,4)),q=v.slice(0,4).map(x=>div(x,z));
 const coarse=ham(q,4n).map(Number),fine=ham(q,65536n).map(Number),a=[0,1,2,3].sort((i,j)=>-cmp(v[i],v[j])||i-j)[0];
 need(q.every(x=>cmp(x,R(1,8))>0&&cmp(x,R(3,8))<0)&&same(coarse,[1,1,1,1]),"all72 existing records coarse-cell collapse");
 need(legal(fine)&&fine.every((x,m)=>cmp(abs(sub(R(x,65536),q[m])),R(1,65536))<0),"fine Hamilton coordinate rounding bound");
 for(const [k,value] of [["coarse",JSON.stringify(coarse)],["fine",JSON.stringify(fine)],["vertex",String(a)]])hist[k][value]=(hist[k][value]||0)+1;
 rows.push({context:c,node:j,coarse,fine,vertex:a});allStops.push(stops);
}
for(let j=0;j<allStops.length;j+=3)for(const law of E.L){
 const t=allStops.slice(j,j+3).map(x=>x[law]),c0=sub(O,t[0]),masses=[t[0]];
 for(const s1 of t.slice(1))masses.push(div(mul(c0,s1),R(2)),div(mul(c0,sub(O,s1)),R(4)),div(mul(c0,sub(O,s1)),R(4)));
 need(masses.length===7&&masses.every(x=>cmp(x,Z)>0)&&eq(sum(masses),O),"complete seven-leaf algebra fixture; no new tree observation");
}
const current=decoded.unbase64(input.currentBase64,4*1024*1024),currentPin=pinBytes(current);
need(currentPin.git_blob==="6e23126d078e4eadb22154bd8598bcd25d83f877"&&current.length===3308492,"whole actual theta7 checkpoint");
const dv=new DataView(current.buffer,current.byteOffset,current.byteLength);
function fromWord(u){let sign=(u>>>31)?-1n:1n,e=(u>>>23)&255,m=BigInt(u&0x7fffff);need(e!==255,"finite F32 policy word");
 const power=e?e-150:-149;if(e)m+=1n<<23n;
 return power>=0?R(sign*(m<<BigInt(power))):R(sign*m,1n<<BigInt(-power));
}
const w=Array.from({length:115},(_,i)=>fromWord(dv.getUint32(4*(14272+i),true)));
function abs(x){return cmp(x,Z)<0?mul(R(-1),x):x;}
let max=Z;const bounds=[];
for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)for(const t of [R(1,2),O]){
 const d=Array.from({length:22},(_,m)=>sub(w[i*22+m],w[j*22+m]));
 const constant=add(add(mul(d[16],t),mul(d[17],sub(O,t))),add(sum(d.slice(18)),sub(w[110+i],w[110+j])));
 const bound=mul(R(3,2),add(sum(d.slice(0,16).map(abs)),abs(constant)));
 if(cmp(bound,max)>0)max=bound;bounds.push({i,j,t:P(t),logit_difference_upper:P(bound)});
}
need(same(P(max),["38013417","34359738368"])&&cmp(max,R(4,9))<0,"exact fixed-theta all-h logit span");
const lower=div(sub(O,max),sub(R(4),max)),upper=div(O,sub(R(4),mul(R(3),max)));
need(cmp(lower,R(1,8))>0&&cmp(upper,R(3,8))<0,"real-chart conditional probability band forces Hamilton4 uniform");
need(p.J3_countercontrol.jointly_selected_eta==="1/1"&&input.strongReport.includes("完全相同的代数表达式"),"preserved registered strong countercontrol; not recomputed here");
return{schema:"hepta.j4.interface-source-exact-check.v1",passed:true,checks,
input_pins:Object.fromEntries(Object.keys(pins).map(k=>[k,I.pinText(input[k])])),
actual_reused_inputs:{current:currentPin,legacy_cohort_gzip:cohortPin,legacy_cohort_decoded_sha256:decoded.payload_sha256},
parameters:827123,flow_features:44,quarter_subset:35,dyadic_denominator:65536,
per_context:per,both_train8:p.both_arms_train8_calls,separate_vertex_diagnostic:192,
old_record_algebra:{records:72,histogram:hist,rows,not_new_forward:true},
real_fixed_theta_coarse_collapse:{policy_offset_words:14272,policy_words:115,all_h_box:"[-1,1]^16",remaining:[1,2],pair_bounds:bounds,max_logit_span:P(max),conditional_probability_band:[P(lower),P(upper)],proof:"tanh is 1-Lipschitz; exp(D)<=1/(1-D); p_i lies in [(1-D)/(4-D),1/(4-3D)]; all four-unit Hamilton allocations equal [1,1,1,1].",uniform_native_F32_bridge_proved:false,old72_actual_records_checked_separately:true},
scope:{new_native_calls:0,new_model_calls:0,new_encoder_calls:0,new_neural_NDU_results:0,python_compile_run:false,original_studies_modified:false,actual_J4_dispatch_ready:false}};
}
