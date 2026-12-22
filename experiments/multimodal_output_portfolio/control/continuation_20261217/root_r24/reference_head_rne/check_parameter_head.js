function verifyReferenceHeadFixedParameters(input) {
  "use strict";
  const O=eval("("+input.oracle_source+")")(),M=eval("("+input.implementation_source+")")(),B=eval("("+input.binary_codec_source+")")(),I=input.integrity;
  const bytes=B.decode(input.parameter_base64),words=B.words(bytes),pin=B.pin(bytes,I),F=O.F;
  let checks=0;function ok(v,label){checks++;if(!v)throw Error(label);}function eq(a,b,label){ok(JSON.stringify(a)===JSON.stringify(b),label);}
  eq(pin,input.extraction.head,"extracted head identity");ok(bytes.length===208896&&words.length===52224,"head exact extent");
  const delta=input.protocol.head.delta_words.map(x=>typeof x==="number"?x:parseInt(x,16));
  ok(delta.length===16,"delta extent");
  for(let i=0;i<16;i++){eq(delta[i],O.encode(F(2*i-15,240)),"frozen delta exact nearest-even:"+i);ok(O.cmp(O.abs(O.decode(delta[i])),F(1,16))<=0,"delta cube:"+i);}
  let maxW=F(0),maxRow=F(0),maxBias=F(0),biasSquare=F(0),nonzeroBias=0;
  for(let row=0;row<3072;row++){
    let s=F(0);
    for(let col=0;col<16;col++){const x=O.abs(O.decode(words[row*16+col]));ok(O.cmp(x,F(4))<=0,"parameter weight finite/range:"+row+":"+col);s=O.plus(s,x);}
    const b=O.abs(O.decode(words[49152+row]));ok(O.cmp(b,F(4))<=0,"bias finite/range:"+row);
    if(b.n!==0n)nonzeroBias++;biasSquare=O.plus(biasSquare,O.times(b,b));
    if(O.cmp(s,maxW)>0)maxW=s;
    if(O.cmp(b,maxBias)>0)maxBias=b;
    const total=O.plus(s,b);if(O.cmp(total,maxRow)>0)maxRow=total;
  }
  eq(O.pair(maxW),["977242829","2147483648"],"actual maximum W0 row L1");
  const boundBias=F(1263,16777216),S=F(2084700749,2147483648);
  ok(O.cmp(maxBias,boundBias)<=0,"actual bias max within prior bound");
  ok(O.cmp(biasSquare,O.times(boundBias,boundBias))<=0,"actual entire bias L2 within prior bound");
  ok(nonzeroBias>0,"nonzero bias retained");
  eq(O.pair(O.plus(O.plus(maxW,boundBias),F(33,64))),O.pair(S),"same augmented-row absolute sum bound");
  ok(O.cmp(F(17),O.times(F(33,8),F(33,8)))<0,"full ball augmented row edit bound");
  const cases=[{name:"zero_sigma_minus",h:Array(16).fill(0),sigma:-1},{name:"zero_sigma_zero",h:Array(16).fill(0),sigma:0},{name:"zero_sigma_plus",h:Array(16).fill(0),sigma:1},{name:"alternating_sigma_plus",h:Array.from({length:16},(_,i)=>i%2?0xbf800000:0x3f800000),sigma:1}];
  const outputs=[];
  for(const item of cases){
    const privateM=item.h.slice(),privateO=item.h.slice();
    for(let i=0;i<16;i++){if(item.sigma!==0){const d=(delta[i]^(item.sigma<0?0x80000000:0))>>>0;privateM[i]=M.rWord(M.binary("add",item.h[i],d));privateO[i]=O.rWord(O.binary("add",item.h[i],d));}eq(privateM[i],privateO[i],"inner private comparison:"+item.name+":"+i);ok(O.cmp(O.abs(O.decode(privateO[i])),F(1))<=0,"private finite cube:"+item.name+":"+i);}
    const actual=[],expected=[];
    for(let row=0;row<3072;row++){
      const w=words.slice(row*16,row*16+16),b=words[49152+row];
      const m=M.rWord(M.affine16(w,privateM,b)),o=O.rWord(O.affine16(w,privateO,b));
      eq(m,o,"whole fixed head exact independent oracle:"+item.name+":"+row);
      ok(O.cmp(O.abs(O.decode(o)),F(7,8))<0,"whole fixed head finite output:"+item.name+":"+row);
      actual.push(m);expected.push(o);
    }
    const payload=B.bytes(actual),response=new Uint8Array(4+payload.length);response.set([72,82,79,49]);response.set(payload,4);
    outputs.push({name:item.name,sigma:item.sigma,input_words:item.h.map(O.hex),private_words:privateO.map(O.hex),outputs:expected.length,response_pin:B.pin(response,I),response_base64:B.encode(response)});
  }
  return {schema:"hepta.reference-head.fixed-parameter-checks.v1",checks,head_pin:pin,parent_theta_pin:input.extraction.parent,parameter_facts:{max_W0_row_L1:O.pair(maxW),max_bias:O.pair(maxBias),bias_norm_squared:O.pair(biasSquare),nonzero_bias_rows:nonzeroBias,max_row_absolute_sum_including_bias:O.pair(maxRow),whole_ball_augmented_row_sum_bound:O.pair(S)},independent_complete_head_cases:4,independent_complete_head_output_words:12288,outputs,scope:"pure JS integer simulation versus independent exact rational nearest-even oracle on the actual fixed original image-head bytes; synthetic cube inputs, no encoder, training, native or historical MKL execution"};
}