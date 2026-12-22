function buildR1Registration(texts,originalScience,I){
"use strict";
const need=(x,m)=>{if(!x)throw Error(m);};
const canon=x=>JSON.stringify((function walk(v){if(Array.isArray(v))return v.map(walk);if(v&&typeof v==="object"){const o={};for(const k of Object.keys(v).sort())o[k]=walk(v[k]);return o;}return v;})(x))+"\n";
const names=["caller","loader","j4_allocation.py","j4_seven_assessment.py","r1_native_residual.py","r1_core.py"];
const pins=["f22c7825bd2e4e6753271b16e225f2340cc3f984","ca73850f68c5376e256ae06c2db56c0aa76d4ce4","b3bc4f487cf3256f1013ea254d7a89b55850b57c","5adbfcbce4319044168a6b88d31a0bca19af472b","5c5dededd9cb54b53b25ddd78bf700f76c816127","9a480465de6b758b134d53975068468d779428ab"];
need(Object.keys(texts).sort().join("|")===names.slice().sort().join("|"),"six whole scientific texts");
const p={};names.forEach((n,i)=>{p[n]=I.pinText(texts[n]);need(p[n].git_blob===pins[i],"exact source "+n);});
need(canon(originalScience)===canon({
"neural_media_codecs.py":{bytes:11489,sha256:"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"},
"neural_media_model.py":{bytes:42699,sha256:"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"},
"actual_ndu_assessment.py":{bytes:21617,sha256:"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d"},
"joint_core.py":{bytes:34123,sha256:"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b"}}),"old four source identities");
const s=texts.caller,start=s.indexOf("def registration_expected("),end=s.indexOf("\n\ndef science(",start);
need(start>=0&&end>start,"unique exact known function");
let literal=s.slice(start,end).slice(s.slice(start,end).indexOf("return ")+7).trim();
const comprehension='{name:{"bytes":v[0],"sha256":v[1]} for name,v in support.SOURCES.items()}';
need(literal.split(comprehension).length===2,"one known dictionary comprehension");
literal=literal.replace(comprehension,"originalScience").replace("list(j1.TRAIN_IDS)","TRAIN_IDS").replace(/\bTrue\b/g,"true").replace(/\bFalse\b/g,"false");
const constants={};for(const n of ["FAMILY_ID","FAMILIES","PRICE_GRID","GATES","RUNTIME","TORCH_CONFIG","COMMON","ORIGIN"]){
const m=s.match(new RegExp("^"+n+"=(.+)$","m"));need(m,"known JSON-valued constant "+n);constants[n]=JSON.parse(m[1]);}
const args={...constants,TRAIN_IDS:["P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"],
self_pin:p.caller,loader_pin:p.loader,extra_pins:Object.fromEntries(names.slice(2).map(n=>[n,p[n]])),originalScience};
const registration=new Function(...Object.keys(args),"return ("+literal+");")(...Object.values(args));
const registration_text=canon(registration),registration_pin=I.pinText(registration_text);
need(registration_pin.bytes<=8192,"registration cap");
const requests=constants.FAMILIES.map(allocation_family=>{
const request={schema:"hepta.r1.science-request.v1",family_id:constants.FAMILY_ID,phase:"baseline_train",allocation_family,
task_kind:"restoration_epic16_known_damage_v1",split:"train",runtime:constants.RUNTIME,price_grid:constants.PRICE_GRID,
scale:constants.PRICE_GRID[0],arm:null,step:null,current_sha256:constants.COMMON,beta:constants.GATES[0],
baseline:null,prior_steps:[],pool_origin:null,registration_sha256:registration_pin.sha256};
const text=canon(request);need(I.pinText(text).bytes<=4096,"request cap");return{family:allocation_family,text,pin:I.pinText(text)};
});
return{registration,registration_text,registration_pin,requests,known_python_literal_translation_only:true,actual_execution_claimed:false};
}