function checkJ1ImageHeadBall(inputs,I){
"use strict";
let checks=0;const need=(v,s)=>{checks++;if(!v)throw Error(s);};
const pp=I.pinText(inputs.protocol);
need(pp.git_blob==="5f874e5bbc50144f40973ba7bab6b7bbfc30cebc","fixed whole-ball image bound protocol");
const cfg=JSON.parse(inputs.protocol),sourcePins={};
for(const name of ["model","codec","core","assessment","caller","registration","decoder"]){
 const pin=I.pinText(inputs[name]);need(pin.git_blob===cfg.sources[name],"whole source "+name);sourcePins[name]=pin;
}
const decoder=new Function(inputs.decoder+";return makeJ1ImageInputDecoder;")()(I);
const origin=decoder.decodeBase64(inputs.originBase64,cfg.binary_inputs.origin.bytes),bank=decoder.decodeBase64(inputs.bankBase64,cfg.binary_inputs.bank.bytes);
const binaryPins={origin:decoder.pinBytes(origin),bank:decoder.pinBytes(bank)};
for(const name of ["origin","bank"]){
 const p=cfg.binary_inputs[name];need(binaryPins[name].bytes===p.bytes&&binaryPins[name].sha256===p.sha256&&binaryPins[name].git_blob===p.git_blob,"entire original binary "+name);
}
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b]}return a;}
function R(a,b=1n){a=BigInt(a);b=BigInt(b);need(b!==0n,"nonzero denominator");if(b<0n){a=-a;b=-b;}const g=gcd(a,b);return[a/g,b/g];}
const Z=R(0),O=R(1),add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),
 sub=(a,b)=>R(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),
 div=(a,b)=>R(a[0]*b[1],a[1]*b[0]),sq=a=>mul(a,a),
 cmp=(a,b)=>{const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0;},
 max=(...xs)=>xs.reduce((a,b)=>cmp(a,b)>=0?a:b),P=x=>x.map(String),q=p=>R(p[0],p[1]);
function isqrt(n){need(n>=0n,"nonnegative square-root input");if(n<2n)return n;let x=1n<<BigInt(Math.ceil(n.toString(2).length/2));while(true){const y=(x+n/x)>>1n;if(y>=x)return x;x=y;}}
function sqrtBox(v){
 need(cmp(v,Z)>=0,"positive real square root");const scale=1n<<24n,floor=isqrt((v[0]*scale*scale)/v[1]);
 const lo=R(floor,scale),hi=floor*floor*v[1]===v[0]*scale*scale?lo:R(floor+1n,scale);
 need(cmp(sq(lo),v)<=0&&cmp(sq(hi),v)>=0,"exact 24-bit square-root enclosure");return[lo,hi];
}
const shapes=[["adapter_w",[4,4,768]],["adapter_b",[4,4]],["flow1_w",[32,44]],["flow1_b",[32]],
 ["flow2_w",[16,32]],["flow2_b",[16]],["policy_w",[5,22]],["policy_b",[5]]];
for(const [m,d] of [16448,3072,16000,12288].entries()){shapes.push(["head"+m+"_w",[d,16]],["head"+m+"_b",[d]]);}
let byteOffset=0;const layout=[];
for(const[name,shape]of shapes){const size=4*shape.reduce((a,b)=>a*b,1);layout.push({name,shape,offset:byteOffset,bytes:size});byteOffset+=size;}
need(byteOffset===3308492&&byteOffset===827123*4&&origin.length===byteOffset,"complete original 16-block F32 layout");
const view=new DataView(origin.buffer,origin.byteOffset,origin.byteLength);
let finiteWords=0;for(let i=0;i<827123;i++){const word=view.getUint32(4*i,true),abs=word&0x7fffffff;
 if(((word>>>23)&255)===255||abs>0x40800000)throw Error("nonfinite/out-of-box original word");
 finiteWords++;
}
need(finiteWords===827123,"all original checkpoint coordinates finite and <=4");
const w=layout.find(x=>x.name==="head1_w"),b=layout.find(x=>x.name==="head1_b");
need(w.bytes===4*3072*16&&b.bytes===4*3072,"actual image head dimensions");
function dyad(word){
 const e=(word>>>23)&255,m=word&0x7fffff,sign=(word>>>31)?-1n:1n;
 return e===0?{n:sign*BigInt(m),e:-149}:{n:sign*BigInt(0x800000|m),e:e-150};
}
const parts=[];let exponent=0;
for(let j=0;j<3072*16;j++){const d=dyad(view.getUint32(w.offset+4*j,true));parts.push(d);if(d.n!==0n)exponent=Math.min(exponent,d.e);}
const den=1n<<BigInt(-exponent),weights=parts.map(d=>d.n===0n?0n:d.n<<BigInt(d.e-exponent));
need(weights.length===49152&&exponent<=0,"exact common dyadic image coefficients");
const biasParts=[];let biasExponent=0,biasNonzeroWords=0;
for(let j=0;j<3072;j++){const part=dyad(view.getUint32(b.offset+4*j,true));biasParts.push(part);if(part.n!==0n){biasNonzeroWords++;biasExponent=Math.min(biasExponent,part.e);}}
const biasDen=1n<<BigInt(-biasExponent),biasIntegers=biasParts.map(v=>v.n===0n?0n:v.n<<BigInt(v.e-biasExponent)),
 biasSquared=R(biasIntegers.reduce((n,v)=>n+v*v,0n),biasDen*biasDen),biasNormBox=sqrtBox(biasSquared),biasNormUpper=biasNormBox[1];
const gram=Array.from({length:16},()=>Array(16).fill(0n));let maxRowL1=0n;
for(let j=0;j<3072;j++){
 const row=weights.slice(j*16,j*16+16);let l1=0n;for(const x of row)l1+=x<0n?-x:x;if(l1>maxRowL1)maxRowL1=l1;
 for(let a=0;a<16;a++)for(let c=a;c<16;c++)gram[a][c]+=row[a]*row[c];
}
for(let a=0;a<16;a++)for(let c=0;c<a;c++)gram[a][c]=gram[c][a];
let lower=null,upper=0n;const rowBounds=[];
for(let a=0;a<16;a++){let off=0n;for(let c=0;c<16;c++)if(a!==c)off+=gram[a][c]<0n?-gram[a][c]:gram[a][c];
 const lo=gram[a][a]-off,hi=gram[a][a]+off;lower=lower===null||lo<lower?lo:lower;if(hi>upper)upper=hi;rowBounds.push([lo.toString(),hi.toString()]);}
const lambdaUpper=R(upper,den*den),lambdaLower=R(lower,den*den),l1=R(maxRowL1,den);
const operatorBox=sqrtBox(lambdaUpper),baseOutputNorm=mul(R(4),operatorBox[1]),
 radius=R(1,8),sqrt17Upper=R(33,8),headEditNorm=mul(radius,sqrt17Upper),
 nonlinearityNorm=div(mul(sq(l1),baseOutputNorm),R(3)),
 sqrtDimension=R(56),codecError=add(R(1,255),R(1,1n<<44n)),kernelError=R(1,1024),
 codecL2=mul(sqrtDimension,codecError),kernelL2=mul(sqrtDimension,kernelError);
need(cmp(sq(sqrt17Upper),R(17))>=0&&cmp(sq(sqrtDimension),R(3072))>=0,"rational dimension roots are upper bounds");
need(cmp(codecError,q(cfg.serialization.rgb_codec_error_upper))===0,"declared serialization error");
const tar=decoder.gunzip(bank,3*1024*1024),files=decoder.untar(tar),manifestRaw=files.get("BANK_MANIFEST.json"),manifestPin=decoder.pinBytes(manifestRaw);
need(JSON.stringify(manifestPin)===JSON.stringify(cfg.binary_inputs.manifest),"whole original manifest");
const manifest=JSON.parse(decoder.ascii(manifestRaw)),expectedFiles=new Set(["BANK_MANIFEST.json"]),inventory=[{name:"BANK_MANIFEST.json",...manifestPin}];
need(manifest.schema==="epic16-neural-media-bank-v1"&&manifest.packets.length===16,"original sixteen-record bank");
function originalFile(item){
 need(item&&Object.keys(item).sort().join(",")==="bytes,name,sha256"&&files.has(item.name)&&!expectedFiles.has(item.name),"one original input member");
 const raw=files.get(item.name),pin=decoder.pinBytes(raw);need(pin.bytes===item.bytes&&pin.sha256===item.sha256,"complete original file identity");
 expectedFiles.add(item.name);inventory.push({name:item.name,...pin});return raw;
}
const originals=[];
for(const p of manifest.packets){
 need(p.inputs.length===4&&p.targets.length===4&&p.mask.join(",")==="1,1,1,1","four original typed inputs and targets");
 const rows={packet:p,inputs:p.inputs.map(originalFile),targets:p.targets.map(originalFile),embedding:originalFile(p.embedding)};originals.push(rows);
}
need(expectedFiles.size===145&&[...files.keys()].every(n=>expectedFiles.has(n))&&inventory.reduce((n,p)=>n+p.bytes,0)===1789527,"exact original145 inventory without omissions");
const train=originals.filter(p=>p.packet.split==="train");
need(JSON.stringify(train.map(x=>x.packet.video_id))===JSON.stringify(cfg.scope.ids),"entire fixed TRAIN8 image set, no evaluation selection");
const records=[];
for(const item of train){
 const input=decoder.image(item.inputs[1]),target=decoder.image(item.targets[1]),t=Array.from(target,x=>BigInt(2*x-255));
 let targetSq=0n,sse=0n,maskMatches=true;const dots=Array(16).fill(0n);
 for(let j=0;j<3072;j++){
  const y=Math.floor(Math.floor(j/3)/32),x=Math.floor(j/3)%32,masked=y>=8&&y<24&&x>=8&&x<24;
  if(input[j]!== (masked?128:target[j]))maskMatches=false;
  targetSq+=t[j]*t[j];const e=BigInt(input[j])-BigInt(target[j]);sse+=e*e;
  for(let k=0;k<16;k++)dots[k]+=weights[j*16+k]*t[j];
 }
 need(maskMatches,"exact original central16x16 corruption "+item.packet.video_id);
 const targetNorm2=R(targetSq,255*255),targetNormBox=sqrtBox(targetNorm2),rawError2=R(4n*sse,255*255),rawErrorBox=sqrtBox(rawError2);
 const rawQuality=sub(O,R(sse,3072*255*255));
 let projectionUpper=null,orthogonal2=null,orthogonalBox=null,projectionBeforeEdit=null;
 if(lower>0n){
  const dotSq=dots.reduce((a,x)=>a+x*x,0n);projectionUpper=R(dotSq,lower*255n*255n);
  orthogonal2=max(Z,sub(targetNorm2,projectionUpper));orthogonalBox=sqrtBox(orthogonal2);
  projectionBeforeEdit=sub(sub(orthogonalBox[0],nonlinearityNorm),biasNormUpper);
 }
 const normBeforeEdit=sub(sub(targetNormBox[0],baseOutputNorm),biasNormUpper),bestBeforeEdit=max(normBeforeEdit,projectionBeforeEdit||Z),
 idealResidual=max(Z,sub(bestBeforeEdit,headEditNorm)),serializedResidual=max(Z,sub(idealResidual,codecL2)),
 conditionalResidual=max(Z,sub(serializedResidual,kernelL2));
 const quality=residual=>sub(O,div(sq(residual),R(4*3072)));
 const idealQuality=quality(idealResidual),serializedQuality=quality(serializedResidual),conditionalQuality=quality(conditionalResidual);
 need([rawQuality,idealQuality,serializedQuality,conditionalQuality].every(v=>cmp(v,Z)>=0&&cmp(v,O)<=0),"real quality bound range");
 const idealGap=sub(rawQuality,idealQuality),serializedGap=sub(rawQuality,serializedQuality),conditionalGap=sub(rawQuality,conditionalQuality),
 conditionalExpectedUpper=cmp(conditionalGap,Z)>=0?sub(rawQuality,div(conditionalGap,R(4))):null,
 sufficientHeadError=div(sub(sub(idealResidual,codecL2),rawErrorBox[1]),sqrtDimension),
 necessaryRadius=div(max(Z,sub(sub(sub(bestBeforeEdit,codecL2),kernelL2),rawErrorBox[1])),sqrt17Upper);
 records.push({video_id:item.packet.video_id,split:"train",mode:1,input_manifest_pin:item.packet.inputs[1],target_manifest_pin:item.packet.targets[1],
  input_rgb_pin:decoder.pinBytes(input),target_rgb_pin:decoder.pinBytes(target),masked_pixels:256,decoded_coordinates:3072,
  target_normalized_square_sum:P(targetNorm2),target_norm_interval:targetNormBox.map(P),
  raw_sse_integer:sse.toString(),raw_normalized_error_square_sum:P(rawError2),raw_error_interval:rawErrorBox.map(P),raw_quality:P(rawQuality),
  origin_weight_target_dot_common_integer:dots.map(String),dot_denominator:(den*255n).toString(),
  projection_squared_upper:projectionUpper===null?null:P(projectionUpper),
  orthogonal_distance_squared_lower:orthogonal2===null?null:P(orthogonal2),
  orthogonal_lower_bound_sqrt_interval:orthogonalBox===null?null:orthogonalBox.map(P),
  residual_method_before_parameter_edit:{norm:P(normBeforeEdit),subspace:projectionBeforeEdit===null?null:P(projectionBeforeEdit),selected:projectionBeforeEdit!==null&&cmp(projectionBeforeEdit,normBeforeEdit)>0?"subspace":"norm"},
  ideal_head_error_norm_lower:P(idealResidual),serialized_real_head_error_norm_lower:P(serializedResidual),conditional_F32_error_norm_lower:P(conditionalResidual),
  ideal_real_head_quality_upper:P(idealQuality),serialized_real_head_quality_upper:P(serializedQuality),conditional_F32_quality_upper:P(conditionalQuality),
  raw_floor_minus_ideal_quality_upper:P(idealGap),raw_floor_minus_serialized_quality_upper:P(serializedGap),raw_floor_minus_conditional_quality_upper:P(conditionalGap),
  real_relaxation_excluded:cmp(serializedGap,Z)>0,conditional_F32_excluded:cmp(conditionalGap,Z)>0,
  conditional_expected_quality_upper_with_root_floor:conditionalExpectedUpper===null?null:P(conditionalExpectedUpper),
  uniform_head_error_strictly_below_this_is_sufficient:P(sufficientHeadError),
  necessary_image_head_edit_radius_lower_conditional:P(necessaryRadius),necessary_squared_radius_lower_conditional:P(sq(necessaryRadius)),
  raw_floor_native_claim:"Exact quality of the pinned original RGB arrays under the actual source formula, computed in JS; no Torch or new native codec execution."});
}
need(records.length===8,"all eight fixed training image bounds, including inconclusive rows");
const realExcluded=records.filter(r=>r.real_relaxation_excluded).map(r=>r.video_id),
 conditionalExcluded=records.filter(r=>r.conditional_F32_excluded).map(r=>r.video_id);
const maximumNecessary=records.map(r=>q(r.necessary_image_head_edit_radius_lower_conditional)).reduce((a,b)=>max(a,b),Z);
return{schema:"hepta.j1.full-ball-image-head.bound-result.v2",
 status:"EXACT_ORIGIN_AND_TARGET_BOUNDS; ACTUAL_F32_INFEASIBILITY_REMAINS_CONDITIONAL",
 input_pins:{protocol:pp,sources:sourcePins,binaries:binaryPins,manifest:manifestPin},
 input_recovery:{ref:cfg.binary_inputs.ref,prefix:cfg.binary_inputs.prefix,archive_uncompressed_bytes:tar.length,
  original_files:inventory.length,original_file_bytes:1789527,whole_original_inventory:inventory,
  training_images_decoded:16,heldout_images_decoded:0,original_checkpoint_words_checked:finiteWords},
 geometry:{global_parameters:827123,global_radius_squared:["1","64"],relaxed_latent_cube_dimension:16,
  image_head_weight_layout:w,image_head_bias_layout:b,origin_image_bias_exact_zero:biasNonzeroWords===0,
  origin_image_bias_nonzero_words:biasNonzeroWords,origin_image_bias_common_power_of_two:biasExponent,
  origin_image_bias_squared_norm:P(biasSquared),origin_image_bias_norm_interval:biasNormBox.map(P),
  image_weight_common_power_of_two:exponent,gram_common_denominator:(den*den).toString(),
  gram_integer:gram.map(row=>row.map(String)),gershgorin_integer_row_intervals:rowBounds,
  lambda_lower:P(lambdaLower),lambda_upper:P(lambdaUpper),positive_lower_bound:lower>0n,
  spectral_norm_upper_sqrt_interval:operatorBox.map(P),max_origin_row_l1:P(l1),
  origin_head_linear_output_l2_upper:P(baseOutputNorm),origin_head_affine_output_l2_upper:P(add(baseOutputNorm,biasNormUpper)),joint_head_parameter_edit_l2_upper:P(headEditNorm),
  origin_tanh_remainder_l2_upper:P(nonlinearityNorm),codec_linf_error_upper:P(codecError),
  codec_l2_error_upper:P(codecL2),conditional_head_linf_error_upper:P(kernelError),
  conditional_head_l2_error_upper:P(kernelL2)},
 rows:records,
 conclusions:{real_head_with_bounded_codec_error_excluded_contexts:realExcluded,
  real_relaxation_has_no_J1_quality_eligible_theta:realExcluded.length>0,
  conditional_F32_excluded_contexts:conditionalExcluded,
  conditional_F32_has_no_J1_quality_eligible_theta:conditionalExcluded.length>0,
  actual_pytorch_uniform_kernel_error_bridge_proved:false,
  unconditional_actual_F32_infeasibility_established:false,
  conditional_necessary_image_head_radius_lower:P(maximumNecessary),
  conditional_necessary_global_squared_radius_lower:P(sq(maximumNecessary)),
  all_three_policy_laws_have_productive_root_mass_at_least:["1","4"],
  price_scope:"The unchanged fidelity gate is independent of all three registered fee scales.",
  radius_scope:"Original total squared radius1/64 only; shared flow/adapter/policy changes were over-approximated by an arbitrary private latent in the whole cube.",
  route_scope:"J1 replaces all four payloads at every productive event. Identity/residual or changed decoder routes need their own proof."},
 proof_lemmas:[
  "Any head1 weight-and-bias subblock edit has Frobenius norm <= total theta edit norm1/8; [u;1] norm <=sqrt17.",
  "Exact-real tanh is1-Lipschitz and |tanh(x)-x|<=|x|^3/3. The actual nonzero b0 contributes its entire L2 norm; no bias is set to zero and no h is frozen.",
  "The full exact Gram's symmetric Gershgorin bounds certify both operator upper and, when positive, projection inverse upper.",
  "For t=(2pixel-255)/255, codec quality is exactly1-||decoded_normalized-t||^2/(4d).",
  "RGB serialization error is <=1/255+2^-44 for admitted represented head values and binary64 arithmetic/nearest integer codec.",
  "Any strictly positive raw_floor-minus-uniform-generated-quality gap forces expected-image-quality failure because productive root mass>=1/4."
 ],
 floating_point_bridge:cfg.floating_point_bridge,
 preserved_failed_zero_bias_premise:cfg.supersedes,
 interpretation:"The rows are exact arithmetic bounds for actual original coefficient/target bytes. Native PyTorch kernel uniform error remains an explicit separate condition, not inferred from sample checks, observed HOLDs or compiler/runtime availability.",
 checks,execution:{pure_javascript:true,real_model_calls:0,native_calls:0,H_calls:0,refs_changed:0,new_fixed22e9_semantic_coverage:0},
 preservation:"Original J1/J2/J3 code, targets, registration, results and parameter radius unchanged."};
}
