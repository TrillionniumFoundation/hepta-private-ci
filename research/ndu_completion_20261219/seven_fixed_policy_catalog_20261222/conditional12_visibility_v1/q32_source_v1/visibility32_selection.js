"use strict";
// This selector consumes public x bytes, never an ID, target, label, encoder or model output.
function makeVisibility32Selector(fullCount,bundleText,xBytes){
  if(!Number.isSafeInteger(fullCount)||fullCount<=0||fullCount>=4294967296)throw Error("visibility32_selector_count");
  if(typeof bundleText!=="string"||bundleText.length>32768||!/^[\x00-\x7f]*$/.test(bundleText))throw Error("visibility32_selector_bundle_cap");
  const bundles=JSON.parse(bundleText);
  if(!Array.isArray(bundles.policies)||bundles.policies.length!==2
    ||bundles.policies[0].name!=="mean600"||bundles.policies[1].name!=="full_root600")throw Error("visibility32_whole_policy_names");
  if(!ArrayBuffer.isView(xBytes)||Object.getPrototypeOf(xBytes)!==Uint8Array.prototype
    ||!(xBytes.buffer instanceof ArrayBuffer)||xBytes.byteLength!==512)throw Error("visibility32_public_x_bytes");
  const copy=new Uint8Array(xBytes),word=new DataView(copy.buffer).getUint32(256,true);
  if(word!==0&&word!==0x80000000&&word!==0x3f800000)throw Error("visibility32_public_bit");
  const bit=word===0x3f800000?1:0;
  function freeze(o){if(o&&typeof o==="object"){for(const v of Object.values(o))freeze(v);Object.freeze(o);}return o;}
  freeze(bundles);
  const payload=freeze({schema:"hepta.public-x128-f32le.v1",x_bytes:Array.from(copy),
    sha256:sha256(copy),visibility_bit:bit,column_zero_based:64});
  let used=false,state="unused",selected=null,error=null,calls=0,tickets=0;
  const status=()=>({state,used,selected,first_error:error,visibility_bit:bit,
    external_tickets_consumed:tickets,whole_policy_calls:calls,denominator:4294967296,
    state0_mean_count:4294967296,state1_full_count:fullCount,state1_mean_count:4294967296-fullCount,
    input_sha256:payload.sha256,public_bytes_copied:512,feature_bytes_inspected:4,
    input_hash_bytes:512,bundle_bytes_copied:bundleText.length,
    selector_encoder_calls:0,internal_RNG_calls:0,physical_dispatcher_verified:false});
  return Object.freeze({
    dispatch(ticket,wholePolicy){
      if(used)throw Error("visibility32_request_consumed");
      used=true;state="validating";
      try{
        if(typeof wholePolicy!=="function")throw Error("visibility32_whole_continuation");
        if(bit===0){
          if(ticket!==null)throw Error("visibility32_state0_no_ticket");
          selected="mean600";
        }else{
          if(!Number.isSafeInteger(ticket)||ticket<0||ticket>=4294967296)throw Error("visibility32_ticket_range");
          tickets=1;selected=ticket<fullCount?"full_root600":"mean600";
        }
        state="selected";calls=1;
        const returned=wholePolicy(bundles.policies[selected==="mean600"?0:1],payload);
        state="continuation_returned";return returned;
      }catch(e){
        state=calls===0?"request_rejected":"continuation_threw";
        error=String(e&&e.message||e);throw e;
      }
    },status
  });
}
function visibility32ParseCertificate(o,w,record){
  w.need(o&&Object.keys(o).sort().join("|")==="D|M|N|basis","visibility32_certificate_keys");
  w.need(Array.isArray(o.N)&&o.N.length===12&&Array.isArray(o.M)&&o.M.length===12,"visibility32_certificate_arrays");
  record.fields=0;record.decimal_characters=0;
  function integer(s){
    w.need(typeof s==="string"&&s.length<=8000&&/^(0|-?[1-9][0-9]*)$/.test(s),"visibility32_canonical_certificate_integer");
    record.fields++;record.decimal_characters+=s.length;
    w.need(record.fields<=25&&record.decimal_characters<=200000,"visibility32_certificate_parse_cap");
    w.tick("integer_ops");return w.ck(BigInt(s),w.state.limits.certificate_bits);
  }
  return {basis:o.basis,D:integer(o.D),N:o.N.map(integer),M:o.M.map(integer)};
}
function verifyVisibility32ThreePoints(p,storedCertificate,deadline,progress){
  const rows=6*p.contexts+14;
  const originalWork=makeConditional12Work({},deadline);progress.original_work=originalWork.state;
  progress.certificate_parse={};
  const cert=visibility32ParseCertificate(storedCertificate,originalWork,progress.certificate_parse);
  const original=verifyConditional12Certificate(p,cert,originalWork);progress.original=original;
  originalWork.need(original.optimality==="exact_conditional_matrix_optimum"
    &&original.candidate_improves_P_and_passes_saved_gates&&original.strict_same_mu_root_gain,"visibility32_original_optimum_and_gates");
  originalWork.need(cert.N[0]===cert.D&&cert.N.slice(1,6).every(v=>v===0n)
    &&originalWork.add(cert.N[6],cert.N[7])===cert.D&&cert.N.slice(8).every(v=>v===0n),"visibility32_fixed_support");
  const numerator=36989144014054156088n,denominator=207114912879008836611n;
  originalWork.need(originalWork.mul(cert.N[7],denominator)===originalWork.mul(cert.D,numerator),"visibility32_actual_ratio");
  originalWork.need(originalWork.state.counts.exact_rows===rows,"visibility32_original_complete_rows");
  originalWork.checkpoint();
  const meanWork=makeConditional12Work({},deadline);progress.mean_work=meanWork.state;
  const meanWeights=visibility32Weights(1n,0n,meanWork);
  const mean=verifyConditional12Weights(p,meanWeights,meanWork);progress.all_mean=mean;
  meanWork.need(mean.all_four_metrics_and_raw_MAC_feasible,"visibility32_all_mean_feasible");
  meanWork.need(meanWork.state.counts.exact_rows===rows,"visibility32_mean_complete_rows");
  const roundedWork=makeConditional12Work({},deadline);progress.rounded_work=roundedWork.state;
  const c=visibility32Floor(numerator,denominator,roundedWork);
  progress.floor={denominator:String(c.D),full_count:String(c.q),mean_count:String(roundedWork.sub(c.D,c.q)),
    remainder:String(c.remainder),divisor:String(denominator),alpha:roundedWork.fraction(c.alphaN,c.alphaD)};
  const roundedWeights=visibility32Weights(c.D,c.q,roundedWork);
  const rounded=verifyConditional12Weights(p,roundedWeights,roundedWork);progress.rounded=rounded;
  roundedWork.need(rounded.candidate_improves_P_and_passes_saved_gates&&rounded.strict_same_mu_root_gain,"visibility32_rounded_feasible_gain");
  roundedWork.need(c.q>0n&&c.q<c.D,"visibility32_nontrivial_state1");
  const originalW=[[0n,...cert.N.slice(0,6)],[0n,...cert.N.slice(6)]];
  progress.convex_coordinate_checks=0;
  for(let r=0;r<2;r++)for(let a=0;a<7;a++){
    const lhs=roundedWork.mul(roundedWork.mul(roundedWeights.numerators[r][a],c.alphaD),cert.D);
    const rhs=roundedWork.mul(c.D,roundedWork.add(roundedWork.mul(c.alphaN,originalW[r][a]),
      roundedWork.mul(roundedWork.mul(roundedWork.sub(c.alphaD,c.alphaN),cert.D),meanWeights.numerators[r][a])));
    roundedWork.need(roundedWork.cmp(lhs,rhs)===0,"visibility32_coordinate_convex_identity");
    progress.convex_coordinate_checks++;
  }
  roundedWork.need(roundedWork.state.counts.exact_rows===rows&&progress.convex_coordinate_checks===14,"visibility32_all_rounding_rows");
  roundedWork.checkpoint();progress.completed=true;
  return {fullCount:Number(c.q),denominator:4294967296};
}
