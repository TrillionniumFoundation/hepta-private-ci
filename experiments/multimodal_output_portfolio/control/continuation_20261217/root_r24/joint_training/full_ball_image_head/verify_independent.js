function independentlyVerifyJ1ImageHeadBall(inputs,resultText,I){
"use strict";
let checks=0;
function assert(v,label){checks++;if(!v)throw Error(label);}
function equal(a,b,label){assert(JSON.stringify(a)===JSON.stringify(b),label);}
const report=JSON.parse(resultText),cfg=JSON.parse(inputs.protocol);
assert(I.pinText(resultText).git_blob==="8e87f712047ddf7d8a67b8ea3bd501a7ec0b3d61","fixed actual v2 bound result");
assert(I.pinText(inputs.protocol).git_blob==="5f874e5bbc50144f40973ba7bab6b7bbfc30cebc","fixed affine protocol");
assert(report.schema==="hepta.j1.full-ball-image-head.bound-result.v2","actual schema");
equal(report.input_pins.protocol,I.pinText(inputs.protocol),"protocol whole pin");
for(const name of ["model","codec","core","assessment","caller","registration","decoder"]){
 const pin=I.pinText(inputs[name]);assert(pin.git_blob===cfg.sources[name],"source "+name);
 equal(report.input_pins.sources[name],pin,"saved source pin "+name);
}
const D=new Function(inputs.decoder+";return makeJ1ImageInputDecoder;")()(I);
const bytes=D.decodeBase64(inputs.originBase64,3308492),compressed=D.decodeBase64(inputs.bankBase64,1197506);
equal(D.pinBytes(bytes),report.input_pins.binaries.origin,"whole origin bytes");
equal(D.pinBytes(compressed),report.input_pins.binaries.bank,"whole bank bytes");
for(const name of ["origin","bank"]){
 const expected=cfg.binary_inputs[name],actual=report.input_pins.binaries[name];
 equal(actual,{bytes:expected.bytes,sha256:expected.sha256,git_blob:expected.git_blob},"registered "+name+" identity");
}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b!==0n){const r=a%b;a=b;b=r;}return a;}
function fraction(n,d=1n){
 n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero divisor");if(d<0n){n=-n;d=-d;}
 const g=gcd(n,d);return[n/g,d/g];
}
function plus(a,b){return fraction(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function minus(a,b){return fraction(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);}
function times(a,b){return fraction(a[0]*b[0],a[1]*b[1]);}
function divide(a,b){return fraction(a[0]*b[1],a[1]*b[0]);}
function compare(a,b){const k=a[0]*b[1]-b[0]*a[1];return k<0n?-1:k>0n?1:0;}
function square(a){return times(a,a);}
const zero=fraction(0),one=fraction(1);
const maximum=(a,b)=>compare(a,b)>=0?a:b;
const show=a=>a.map(String);
function sameR(actual,saved,label){equal(show(actual),saved,label);}
function rootInterval(a){
 if(a[0]<0n)throw Error("negative root");
 const scale=1n<<24n,N=a[0]*scale*scale;
 let lo=0n,hi=1n;
 while(hi*hi*a[1]<=N)hi*=2n;
 while(hi-lo>1n){const middle=(lo+hi)/2n;if(middle*middle*a[1]<=N)lo=middle;else hi=middle;}
 const exact=lo*lo*a[1]===N;
 const out=[fraction(lo,scale),fraction(exact?lo:hi,scale)];
 assert(compare(square(out[0]),a)<=0&&compare(square(out[1]),a)>=0,"binary-search rational root enclosure");
 return out;
}
function sameRoot(actual,saved,label){equal(actual.map(show),saved,label);}
const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),U=1n<<149n,U2=U*U;
let originalFinite=0;
for(let i=0;i<827123;i++){
 const word=view.getUint32(i*4,true);
 if(((word>>>23)&255)===255||(word&0x7fffffff)>0x40800000)throw Error("original coordinate is nonfinite or outside box");
 originalFinite++;
}
assert(originalFinite===827123,"all original parameter words checked");
function f32Units(byteOffset){
 const word=view.getUint32(byteOffset,true),e=(word>>>23)&255,m=word&0x7fffff;
 if(e===255)throw Error("nonfinite F32");
 const magnitude=e===0?BigInt(m):BigInt(m+8388608)<<BigInt(e-1);
 return word>>>31?-magnitude:magnitude;
}
const weightOffset=(4*4*768+4*4+32*44+32+16*32+16+5*22+5+16448*16+16448)*4;
const biasOffset=weightOffset+3072*16*4;
assert(weightOffset===1176012&&biasOffset===1372620,"independently summed actual image layout");
const geometry=report.geometry;
equal(geometry.image_head_weight_layout,{name:"head1_w",shape:[3072,16],offset:weightOffset,bytes:196608},"weight layout");
equal(geometry.image_head_bias_layout,{name:"head1_b",shape:[3072],offset:biasOffset,bytes:12288},"bias layout");
assert(geometry.global_parameters===827123&&geometry.relaxed_latent_cube_dimension===16,"whole ball and full cube dimensions");
equal(geometry.global_radius_squared,["1","64"],"unchanged original radius");
const weights=Array.from({length:3072},(_,r)=>Array.from({length:16},(_,c)=>f32Units(weightOffset+4*(r*16+c))));
const biases=Array.from({length:3072},(_,r)=>f32Units(biasOffset+4*r));
const biasNonzero=biases.filter(x=>x!==0n).length;
assert(biasNonzero===3072&&geometry.origin_image_bias_nonzero_words===biasNonzero&&!geometry.origin_image_bias_exact_zero,"actual nonzero affine bias");
const biasSquared=fraction(biases.reduce((s,x)=>s+x*x,0n),U2),biasRoots=rootInterval(biasSquared);
sameR(biasSquared,geometry.origin_image_bias_squared_norm,"full exact affine bias norm squared");
sameRoot(biasRoots,geometry.origin_image_bias_norm_interval,"bias root interval");
const gram=Array.from({length:16},()=>Array(16).fill(0n));
let maxRow=0n;
for(const row of weights){
 const l1=row.reduce((s,x)=>s+abs(x),0n);if(l1>maxRow)maxRow=l1;
 for(let a=0;a<16;a++)for(let b=0;b<16;b++)gram[a][b]+=row[a]*row[b];
}
const savedGramDen=BigInt(geometry.gram_common_denominator);
assert(U2%savedGramDen===0n,"different exact dyadic Gram representations");
for(let a=0;a<16;a++)for(let b=0;b<16;b++)
 assert(gram[a][b]===BigInt(geometry.gram_integer[a][b])*(U2/savedGramDen),"independent Gram cell "+a+","+b);
let lower=null,upper=null;
for(let a=0;a<16;a++){
 const off=gram[a].reduce((s,x,b)=>s+(a===b?0n:abs(x)),0n),lo=gram[a][a]-off,hi=gram[a][a]+off;
 lower=lower===null||lo<lower?lo:lower;upper=upper===null||hi>upper?hi:upper;
 const saved=geometry.gershgorin_integer_row_intervals[a];
 assert(lo===BigInt(saved[0])*(U2/savedGramDen)&&hi===BigInt(saved[1])*(U2/savedGramDen),"Gershgorin row "+a);
}
assert(lower>0n&&geometry.positive_lower_bound===true,"positive definite origin image Gram");
const lmin=fraction(lower,U2),lmax=fraction(upper,U2),operator=rootInterval(lmax),maxRowL1=fraction(maxRow,U);
sameR(lmin,geometry.lambda_lower,"Gram lower eigenvalue bound");
sameR(lmax,geometry.lambda_upper,"Gram upper eigenvalue bound");
sameRoot(operator,geometry.spectral_norm_upper_sqrt_interval,"operator root interval");
sameR(maxRowL1,geometry.max_origin_row_l1,"maximum original row l1");
const biasUpper=biasRoots[1],linearBound=times(fraction(4),operator[1]),affineBound=plus(linearBound,biasUpper);
const deltaBound=fraction(33,64),nonlinearBound=divide(times(square(maxRowL1),linearBound),fraction(3));
const codecOne=plus(fraction(1,255),fraction(1,1n<<44n)),codecL2=times(fraction(56),codecOne),kernelOne=fraction(1,1024),kernelL2=fraction(7,128);
assert(compare(square(fraction(33,8)),fraction(17))>0&&compare(square(fraction(56)),fraction(3072))>0,"conservative dimension roots");
for(const[k,v]of Object.entries({
 origin_head_linear_output_l2_upper:linearBound,origin_head_affine_output_l2_upper:affineBound,
 joint_head_parameter_edit_l2_upper:deltaBound,origin_tanh_remainder_l2_upper:nonlinearBound,
 codec_linf_error_upper:codecOne,codec_l2_error_upper:codecL2,
 conditional_head_linf_error_upper:kernelOne,conditional_head_l2_error_upper:kernelL2
}))sameR(v,geometry[k],k);

const tar=D.gunzip(compressed,3*1024*1024),files=D.untar(tar),manifestRaw=files.get("BANK_MANIFEST.json");
const manifest=JSON.parse(D.ascii(manifestRaw));
equal(D.pinBytes(manifestRaw),report.input_pins.manifest,"actual complete bank manifest");
assert(manifest.packets.length===16&&manifest.schema==="epic16-neural-media-bank-v1","actual sixteen-record original bank");
const inventory=[{name:"BANK_MANIFEST.json",...D.pinBytes(manifestRaw)}],names=new Set(["BANK_MANIFEST.json"]);
for(const packet of manifest.packets){
 assert(packet.inputs.length===4&&packet.targets.length===4&&packet.mask.join(",")==="1,1,1,1","four typed original inputs and targets");
 for(const item of [...packet.inputs,...packet.targets,packet.embedding]){
  assert(files.has(item.name)&&!names.has(item.name),"one complete original member");
  const pin=D.pinBytes(files.get(item.name));
  assert(pin.bytes===item.bytes&&pin.sha256===item.sha256,"actual original member pin");
  inventory.push({name:item.name,...pin});names.add(item.name);
 }
}
assert(names.size===145&&files.size===145&&[...files.keys()].every(n=>names.has(n)),"no missing or unexpected original members");
assert(inventory.reduce((s,x)=>s+x.bytes,0)===1789527,"complete original inventory bytes");
equal(report.input_recovery.whole_original_inventory,inventory,"all145 full original file identities");
assert(tar.length===1914880&&report.input_recovery.archive_uncompressed_bytes===tar.length,"complete original uncompressed archive");
assert(report.input_recovery.training_images_decoded===16&&report.input_recovery.heldout_images_decoded===0,"TRAIN-only semantic images");
const train=manifest.packets.filter(p=>p.split==="train"),ids=train.map(p=>p.video_id);
equal(ids,["P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"],"fixed original TRAIN8 order");
equal(cfg.scope.ids,ids,"registered entire TRAIN8, no post hoc selection");
equal(report.rows.map(r=>r.video_id),ids,"all saved TRAIN8 rows");
function pngStored(raw){
 assert(raw.length===3172,"fixed original PNG size");
 equal(Array.from(raw.subarray(0,8)),[137,80,78,71,13,10,26,10],"PNG signature");
 const dv=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),chunks=[];
 let pos=8;
 while(pos<raw.length){
  const n=dv.getUint32(pos),name=String.fromCharCode(...raw.subarray(pos+4,pos+8));
  assert(pos+12+n<=raw.length&&chunks.length<3,"complete exact PNG framing");
  let crc=0xffffffff;
  for(const b of raw.subarray(pos+4,pos+8+n)){
   crc^=b;
   for(let bit=0;bit<8;bit++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
  }
  assert(((crc^0xffffffff)>>>0)===dv.getUint32(pos+8+n),"independent bitwise PNG CRC");
  chunks.push({name,body:raw.subarray(pos+8,pos+8+n)});pos+=n+12;
 }
 equal(chunks.map(x=>x.name),["IHDR","IDAT","IEND"],"three actual canonical PNG chunks");
 equal(Array.from(chunks[0].body),[0,0,0,32,0,0,0,32,8,2,0,0,0],"exact32RGB header");
 assert(chunks[2].body.length===0&&pos===raw.length,"complete PNG end");
 const z=chunks[1].body;
 assert(z.length===3115&&z[0]===120&&z[1]===1,"canonical original level0 zlib");
 assert(z[2]===1,"single final byte-aligned stored DEFLATE block");
 const n=z[3]+256*z[4],complement=z[5]+256*z[6];
 assert(n===3104&&((n^complement)===65535)&&n+11===z.length,"stored block length and complement");
 const scan=z.subarray(7,7+n),out=new Uint8Array(3072);
 let aa=1,bb=0;
 for(const b of scan){aa=(aa+b)%65521;bb=(bb+aa)%65521;}
 const zd=new DataView(z.buffer,z.byteOffset,z.byteLength);
 assert(((bb*65536+aa)>>>0)===zd.getUint32(z.length-4),"independent zlib Adler");
 for(let row=0;row<32;row++){
  assert(scan[row*97]===0,"original zero row filter");
  for(let column=0;column<96;column++)out[row*96+column]=scan[row*97+column+1];
 }
 return out;
}
const rows=[],realExcluded=[],conditionalExcluded=[];
let largestNecessary=zero;
for(let i=0;i<train.length;i++){
 const packet=train[i],saved=report.rows[i],input=pngStored(files.get(packet.inputs[1].name)),target=pngStored(files.get(packet.targets[1].name));
 equal(D.pinBytes(input),saved.input_rgb_pin,"independent input pixels "+packet.video_id);
 equal(D.pinBytes(target),saved.target_rgb_pin,"independent target pixels "+packet.video_id);
 equal(saved.input_manifest_pin,packet.inputs[1],"input manifest binding");
 equal(saved.target_manifest_pin,packet.targets[1],"target manifest binding");
 assert(saved.split==="train"&&saved.mode===1&&saved.masked_pixels===256&&saved.decoded_coordinates===3072,"saved row scope");
 const targetNumerators=Array.from(target,b=>BigInt(2*b-255));
 let targetSquare=0n,sse=0n,maskedCoordinates=0;
 const dot=Array(16).fill(0n);
 for(let p=0;p<3072;p++){
  const pixel=Math.floor(p/3),y=Math.floor(pixel/32),x=pixel%32,masked=y>=8&&y<24&&x>=8&&x<24;
  if(masked)maskedCoordinates++;
  if(input[p]!== (masked?128:target[p]))throw Error("actual input differs from original stated corruption");
  const error=BigInt(input[p])-BigInt(target[p]),t=targetNumerators[p];
  sse+=error*error;targetSquare+=t*t;
  for(let c=0;c<16;c++)dot[c]+=weights[p][c]*t;
 }
 assert(maskedCoordinates===768,"actual central16x16 allRGB mask");
 const targetNorm2=fraction(targetSquare,65025),rawNorm2=fraction(4n*sse,65025),rawQuality=minus(one,fraction(sse,199756800));
 const targetRoots=rootInterval(targetNorm2),rawRoots=rootInterval(rawNorm2);
 sameR(targetNorm2,saved.target_normalized_square_sum,"target norm exact "+packet.video_id);
 sameRoot(targetRoots,saved.target_norm_interval,"target root interval");
 assert(sse.toString()===saved.raw_sse_integer,"actual raw byte SSE");
 sameR(rawNorm2,saved.raw_normalized_error_square_sum,"raw normalized SSE");
 sameRoot(rawRoots,saved.raw_error_interval,"raw error root interval");
 sameR(rawQuality,saved.raw_quality,"raw quality exact");
 const savedDotDen=BigInt(saved.dot_denominator);
 for(let c=0;c<16;c++)assert(dot[c]*savedDotDen===BigInt(saved.origin_weight_target_dot_common_integer[c])*U*255n,"independent target dot "+c);
 const projectionUpper=fraction(dot.reduce((s,x)=>s+x*x,0n),lower*65025n),orthogonal2=maximum(zero,minus(targetNorm2,projectionUpper)),orthogonalRoots=rootInterval(orthogonal2);
 sameR(projectionUpper,saved.projection_squared_upper,"projection upper");
 sameR(orthogonal2,saved.orthogonal_distance_squared_lower,"orthogonal squared-distance lower");
 sameRoot(orthogonalRoots,saved.orthogonal_lower_bound_sqrt_interval,"root of distance LOWER bound");
 const normBefore=minus(minus(targetRoots[0],linearBound),biasUpper),subspaceBefore=minus(minus(orthogonalRoots[0],nonlinearBound),biasUpper),
  best=maximum(normBefore,subspaceBefore),ideal=maximum(zero,minus(best,deltaBound)),
  serialized=maximum(zero,minus(ideal,codecL2)),conditional=maximum(zero,minus(serialized,kernelL2));
 equal(saved.residual_method_before_parameter_edit,{norm:show(normBefore),subspace:show(subspaceBefore),selected:compare(subspaceBefore,normBefore)>0?"subspace":"norm"},"both valid residual methods");
 const quality=r=>minus(one,divide(square(r),fraction(12288)));
 const qi=quality(ideal),qs=quality(serialized),qc=quality(conditional),gi=minus(rawQuality,qi),gs=minus(rawQuality,qs),gc=minus(rawQuality,qc);
 const threshold=divide(minus(serialized,rawRoots[1]),fraction(56)),
  necessary=divide(maximum(zero,minus(minus(minus(best,codecL2),kernelL2),rawRoots[1])),fraction(33,8));
 const fields={
  ideal_head_error_norm_lower:ideal,serialized_real_head_error_norm_lower:serialized,conditional_F32_error_norm_lower:conditional,
  ideal_real_head_quality_upper:qi,serialized_real_head_quality_upper:qs,conditional_F32_quality_upper:qc,
  raw_floor_minus_ideal_quality_upper:gi,raw_floor_minus_serialized_quality_upper:gs,raw_floor_minus_conditional_quality_upper:gc,
  conditional_expected_quality_upper_with_root_floor:minus(rawQuality,divide(gc,fraction(4))),
  uniform_head_error_strictly_below_this_is_sufficient:threshold,
  necessary_image_head_edit_radius_lower_conditional:necessary,necessary_squared_radius_lower_conditional:square(necessary)
 };
 for(const [key,value]of Object.entries(fields))sameR(value,saved[key],key+" "+packet.video_id);
 assert(compare(gs,zero)>0&&compare(gc,zero)>0,"both strict real and conditional exclusions");
 assert(saved.real_relaxation_excluded===true&&saved.conditional_F32_excluded===true,"saved explicit exclusion flags");
 realExcluded.push(packet.video_id);conditionalExcluded.push(packet.video_id);largestNecessary=maximum(largestNecessary,necessary);
 const looseEpsilon=fraction(1,8),looseResidual=maximum(zero,minus(serialized,times(fraction(56),looseEpsilon))),
  looseQuality=quality(looseResidual),looseGap=minus(rawQuality,looseQuality);
 assert(compare(threshold,looseEpsilon)>0&&compare(looseGap,zero)>0,"conditional one-eighth bridge still sufficient");
 rows.push({video_id:packet.video_id,raw_quality:show(rawQuality),serialized_real_quality_upper:show(qs),
  conditional_quality_upper_at_epsilon_1_over_1024:show(qc),
  sufficient_strict_uniform_head_error_threshold:show(threshold),
  supplementary_conditional_epsilon:show(looseEpsilon),supplementary_conditional_quality_upper:show(looseQuality),
  supplementary_conditional_raw_floor_gap:show(looseGap),
  supplementary_conditional_expected_quality_upper:show(minus(rawQuality,divide(looseGap,fraction(4)))),
  actual_F32_uniform_error_bridge_proved:false});
}
equal(report.conclusions.real_head_with_bounded_codec_error_excluded_contexts,realExcluded,"all real-excluded rows");
equal(report.conclusions.conditional_F32_excluded_contexts,conditionalExcluded,"all conditional-excluded rows");
sameR(largestNecessary,report.conclusions.conditional_necessary_image_head_radius_lower,"maximum necessary head radius lower");
sameR(square(largestNecessary),report.conclusions.conditional_necessary_global_squared_radius_lower,"necessary full radius squared lower");
assert(report.conclusions.real_relaxation_has_no_J1_quality_eligible_theta===true&&report.conclusions.conditional_F32_has_no_J1_quality_eligible_theta===true,"precise conditional scopes");
assert(report.conclusions.actual_pytorch_uniform_kernel_error_bridge_proved===false&&report.conclusions.unconditional_actual_F32_infeasibility_established===false,"actual F32 bridge remains OPEN");
equal(report.conclusions.all_three_policy_laws_have_productive_root_mass_at_least,["1","4"],"productive-root lower");
equal(report.floating_point_bridge,cfg.floating_point_bridge,"all floating-point caveats preserved");
equal(report.preserved_failed_zero_bias_premise,cfg.supersedes,"original failed zero-bias premise preserved");
equal(report.execution,{pure_javascript:true,real_model_calls:0,native_calls:0,H_calls:0,refs_changed:0,new_fixed22e9_semantic_coverage:0},"no model/native/new coverage claim");
return{
 schema:"hepta.j1.full-ball-image-head.independent-arithmetic.v1",status:"PASS_WITH_EXPLICIT_UNPROVED_ACTUAL_F32_BRIDGE",
 input_pins:{bound_result:I.pinText(resultText),protocol:I.pinText(inputs.protocol),sources:report.input_pins.sources,
  binaries:report.input_pins.binaries,manifest:report.input_pins.manifest},
 checks,independent_methods:{
  f32:"Every image weight and bias converted independently to integer units2^-149; all256 Gram cells and128 target dots recomputed and cross-multiplied against the different original dyadic representation.",
  root:"Separate monotone binary-search rational brackets, no floating-point sqrt.",
  png:"Separate actual stored-DEFLATE PNG parser; independent bitwise CRC and Adler; onlyTRAIN16 PNGs decoded.",
  shared_components:"Same authored original archive/base64/gzip decoder and integrity primitives. This is a second implementation by the same author, not an external peer review.",
  targets:"All fixedTRAIN8 image inputs/targets; no heldout pixel decoding, no fitting or selection."
 },
 rows,conclusions:{
  real_relaxation_excluded:true,
  conditional_epsilon_one_over_1024_excluded:true,
  supplementary_conditional_epsilon_one_over_8_excluded:true,
  actual_uniform_kernel_error_bound_proved:false,
  actual_F32_ball_infeasibility_proved:false,
  necessary_radius_is_not_sufficient_or_recommended:true
 },
 execution:{pure_javascript:true,model_calls:0,H_calls:0,native_calls:0,refs_changed:0},
 scope:"Finite original J1 all-four full-replacement image head and original theta ball only. The one-eighth calculation is a conditional algebraic corollary, not a measured or certified Torch error."
};
}
