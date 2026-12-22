function freezeR3Outer(registrationText,templateText,callerText,coreText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);},sort=v=>Array.isArray(v)?v.map(sort):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v,canon=v=>JSON.stringify(sort(v))+"\n";
need(I.pinText(templateText).git_blob==="1cab565bfea496a7478361c6aa6058418a1073ca"&&
 I.pinText(callerText).git_blob==="8353e6e02519ed20360930ea549d5424b5757c9e"&&
 I.pinText(coreText).git_blob==="27a83e4f1de683f6315143cc554983ebfd31b722",
 "whole final independent R3 caller/core and undispatchable transport template");
const reg=JSON.parse(registrationText),pin=I.pinText(registrationText);
need(canon(reg)===registrationText&&pin.bytes>0&&pin.bytes<=8192&&
 reg.schema==="hepta.r3.value-anchored-repair-registration.v1"&&reg.family_id==="R3_integer_anchored_audio_repair_v1"&&
 canon(reg.sources.caller)===canon(I.pinText(callerText))&&canon(reg.sources.extra["r1_core.py"])===canon(I.pinText(coreText))&&
 reg.common_checkpoint_sha256==="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"&&
 reg.expansion_checkpoint_sha256==="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",
 "full separately frozen registration and both checkpoint identities");
const inputs={"neural_media_codecs.py":[11489,"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"],"neural_media_model.py":[42699,"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"],"actual_ndu_assessment.py":[21617,"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d"],"joint_core.py":[34123,"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b"],"ENCODER_ACTUAL.json":[51958,"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346"],"THETA0.f32":[3308492,"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"],"CURRENT.f32":[3308492,"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"],"BANK_ORIGINALS.tar.gz":[1197506,"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52"],"J1_LOADER.py":[29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548"],"j4_allocation.py":[10682,"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96"],"j4_seven_assessment.py":[32310,"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd"],"r1_native_residual.py":[7673,"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d"],"r1_core.py":[71983,"b20ac3ad7059118974705e0fdfe45cf441af43636ca343f0594a085afae27e16"],"R3_REGISTRATION.json":[5142,"60322d89ff1d2221935720fbd83277b39e9a836d6f49aa8bea4e1b226f1a47c1"]};
inputs["CURRENT.f32"]=[3308492,reg.expansion_checkpoint_sha256];
inputs["r1_core.py"]=[I.pinText(coreText).bytes,I.pinText(coreText).sha256];
inputs["R3_REGISTRATION.json"]=[pin.bytes,pin.sha256];
const tokens=[["__R3_FINAL_REG_PIN_LITERAL__",JSON.stringify(pin)],["__R3_FINAL_ALL_INPUTS_LITERAL__",JSON.stringify(inputs)]];
let source=templateText;
for(const [token,value] of tokens){
 need(source.split(token).length===2,"one exact finalization marker");
 source=source.replace(token,"json.loads("+JSON.stringify(value)+")");
}
need(!source.includes("__R3_FINAL_"),"no pending registration marker may reach an actual request");
return{source_text:source,source_pin:I.pinText(source),registration_pin:pin,template_pin:I.pinText(templateText),
 metadata_only_finalization:true,native_execution_performed:false};
}