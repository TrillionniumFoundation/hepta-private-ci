// Exact factor-path diagnostics for represented finite binary32 parameters.
// This does not execute a model or emulate a CUDA/ROCm kernel.
import { Q, word32 } from "../wsp_laya_real_margin_20261130/exact_margin.mjs";
const z=()=>new Q(0n);
const abs=q=>q.n<0n?q.neg():q;
const total=xs=>xs.reduce((s,v)=>s.add(v),z());
export function factorPath(A,B) {
  if(!Array.isArray(A)||!Array.isArray(B)||A.length<1||A.length>8||B.length<1||B.length>128)
    throw new RangeError("bounded nonempty factor matrices");
  const rank=A.length,width=A[0]?.length;
  if(!Number.isInteger(width)||width<1||width>4096||B.length*rank*width>1048576||
      A.some(r=>!Array.isArray(r)||r.length!==width)||
      B.some(r=>!Array.isArray(r)||r.length!==rank))throw new RangeError("factor rectangle");
  for(const row of [...A,...B])for(const value of row)word32(value);
  const a=A.map(row=>row.map(Q.from)),b=B.map(row=>row.map(Q.from));
  let effective2=z(),path2=z(),cancelled=0,zeroEffectiveNonzeroPath=0,maxRatio=null;
  const rowPaths=[],rowEffects=[];
  for(let row=0;row<b.length;row++) {
    let rp=z(),re=z();
    for(let col=0;col<width;col++) {
      const terms=b[row].map((v,k)=>v.mul(a[k][col]));
      const effective=total(terms),path=total(terms.map(abs));
      const e2=effective.sq(),p2=path.sq();re=re.add(e2);rp=rp.add(p2);
      if(path.cmp(abs(effective))>0)cancelled++;
      if(effective.n===0n) { if(path.n!==0n)zeroEffectiveNonzeroPath++; }
      else { const ratio=p2.div(e2);if(maxRatio===null||ratio.cmp(maxRatio)>0)maxRatio=ratio; }
    }
    rowPaths.push(rp);rowEffects.push(re);path2=path2.add(rp);effective2=effective2.add(re);
  }
  // Conservative scalar dot model: at most two RN-even operations per term,
  // binary32 at every step, gradual underflow, and no intermediate overflow.
  const u=new Q(1n,1n<<24n),eta=new Q(1n,1n<<150n),one=new Q(1n);
  function factors(count) {
    const c=new Q(BigInt(count)),den=one.sub(c.mul(u));
    if(den.cmp(0)<=0)throw new RangeError("rounding count bound");
    return {gamma:c.mul(u).div(den),additive:c.mul(eta).div(den)};
  }
  const inner=factors(2*width),outer=factors(2*rank);
  const alpha=one.add(inner.gamma).mul(one.add(outer.gamma)).sub(one);
  const beta=b.map(row=>one.add(outer.gamma).mul(inner.additive)
    .mul(total(row.map(abs))).add(outer.additive));
  return {
    schema:"hepta-exact-factor-path-v1",rows:b.length,rank,input_width:width,
    exact_scalar_weight_products:b.length*rank*width,coordinates:b.length*width,
    effective_frobenius_squared:effective2.toJSON(),absolute_path_frobenius_squared:path2.toJSON(),
    squared_path_amplification:effective2.n===0n?null:path2.div(effective2).toJSON(),
    cancelling_coordinates:cancelled,zero_effective_nonzero_path_coordinates:zeroEffectiveNonzeroPath,
    maximum_finite_coordinate_squared_amplification:maxRatio===null?null:maxRatio.toJSON(),
    row_effective_squared:rowEffects.map(q=>q.toJSON()),row_path_squared:rowPaths.map(q=>q.toJSON()),
    scalar_rounding_envelope:{
      alpha:alpha.toJSON(),beta_squared_norm:total(beta.map(q=>q.sq())).toJSON(),
      alpha_squared_path_norm:alpha.sq().mul(path2).toJSON(),
      formula:"||fl(B fl(A x))-BAx||_2 <= alpha || |B||A| ||_F ||x||_2 + ||beta||_2",
      assumptions:["finite represented binary32 inputs and factors","each scalar term uses at most one product and one addition",
        "every rounded operation is binary32 RN-even","gradual underflow","no intermediate overflow"],
      cuda_rocm_kernel_certified:false,full_base_plus_adapter_forward_certified:false
    },
    model_forwards:0,gradient_steps:0,parameter_writes:0
  };
}
export function readOriginalAdapter(bytes,decodeUtf8,kind) {
  if(!(bytes instanceof Uint8Array)||bytes.length>1048576||bytes.length<8||typeof decodeUtf8!=="function")
    throw new TypeError("bounded original bytes and strict UTF8 decoder");
  const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),headerSize=Number(v.getBigUint64(0,true));
  if(!Number.isSafeInteger(headerSize)||headerSize<2||headerSize>65536||8+headerSize>bytes.length)
    throw new RangeError("safetensors header extent");
  const header=JSON.parse(decodeUtf8(bytes.slice(8,8+headerSize)));
  const shapes={"model.scorer.1.A":[2,768],"model.scorer.1.B":[4,2],
    "model.scorer.3.A":[1,768],"model.scorer.3.B":[1,1]};
  if(kind==="current")Object.assign(shapes,{"model.act_head.2.A":[1,64],"model.act_head.2.B":[2,1]});
  else if(kind!=="parent")throw new RangeError("declared original adapter role");
  if(JSON.stringify(Object.keys(header).sort())!==JSON.stringify(Object.keys(shapes).sort()))
    throw new RangeError("complete original tensor name set");
  const intervals=[],tensors={};
  for(const name of Object.keys(shapes).sort()) {
    const item=header[name],shape=shapes[name],offsets=item?.data_offsets;
    if(item?.dtype!=="F32"||JSON.stringify(item.shape)!==JSON.stringify(shape)||
        !Array.isArray(offsets)||offsets.length!==2||offsets.some(x=>!Number.isSafeInteger(x)||x<0)||
        offsets[0]%4!==0||offsets[1]-offsets[0]!==4*shape[0]*shape[1]||
        8+headerSize+offsets[1]>bytes.length)throw new RangeError("original F32 tensor declaration");
    intervals.push(offsets);const values=[];
    for(let row=0;row<shape[0];row++){const r=[];for(let col=0;col<shape[1];col++){
      const value=v.getFloat32(8+headerSize+offsets[0]+4*(row*shape[1]+col),true);word32(value);r.push(value);
    }values.push(r);}tensors[name]=values;
  }
  intervals.sort((a,b)=>a[0]-b[0]);let end=0;
  for(const range of intervals){if(range[0]!==end)throw new RangeError("complete nonoverlapping payload");end=range[1];}
  if(8+headerSize+end!==bytes.length)throw new RangeError("unaccounted original payload");
  return {header_size:headerSize,payload_bytes:end,tensors};
}
