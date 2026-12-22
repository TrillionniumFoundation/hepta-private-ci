function checkFiniteJointReceiver(input,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("finite joint receiver selfcheck: "+m);};
const R=eval("("+input.receiver+")")(I),pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
const c=JSON.parse(input.input),req=JSON.parse(input.request);
need(I.pinText(input.input).git_blob==="21d978330609508417bc52b1c2c5fbbb76034b0f"&&I.pinText(input.request).git_blob==="bb841e87c09ec84cdd972dc8cee426d42456d76a","unique packet");
need(req.args[3]===input.carrier&&req.stdin===input.input,"exact executable request");
const accepted=[],rejected=[];
function yes(name,f){f();accepted.push(name);}
function no(name,f,part){let got;try{f();}catch(e){got=String(e.message);}need(typeof got==="string"&&(!part||got.includes(part)),name+" refused");rejected.push({name,error:got});}
for(const [b64,bytes]of [["",[]],["AA==",[0]],["/w==",[255]],["AAA=",[0,0]],["AQID",[1,2,3]],["AP8BAg==",[0,255,1,2]]])
 yes("base64 "+b64,()=>need(JSON.stringify([...R.boundedFileBytes({encoding:"base64",content:b64})])===JSON.stringify(bytes),"full canonical base64 exact bytes"));
for(const b64 of ["A","AA","AAA","A===","AA=A","AA==\n","AA== ","AB==","AAB=","====","!!=="])
 no("bad base64 "+JSON.stringify(b64),()=>R.boundedFileBytes({encoding:"base64",content:b64}));
for(const s of ["","ASCII\n","反向概率","😀","é","a\0b"])
 yes("UTF8 "+JSON.stringify(s),()=>need(R.strictUTF8(I.utf8(s))===s,"independent UTF8 roundtrip"));
for(const a of [[0x80],[0xc0,0x80],[0xe0,0x80,0x80],[0xed,0xa0,0x80],[0xf4,0x90,0x80,0x80],[0xe2,0x82],[0xf0,0x90,0x80],[0xe2,0x41,0xa1]])
 no("bad UTF8 "+a.join(","),()=>R.strictUTF8(Uint8Array.from(a)));
const known=Object.create(null),add=(p,s)=>{need(!(p in known),"independent unique known path");known[p]=s;};
add("INPUT.json",input.input);add("CARRIER.py",input.carrier);add("WORKER.py",c.worker.content);add("NEGATIVE_CONTROL_DELTA.json",c.negative_control_delta.content);
for(const r of [...c.baseline_sources,...c.support,...c.payloads])add("original/"+r.path,r.content);
add("original/synthetic_negative_control.py",c.negative_control.content);
for(const r of c.expected_sources.control){const src=r.path===c.payloads[0].path?c.negative_control.content:[...c.baseline_sources,...c.payloads].find(x=>x.path===r.path).content;add("control/"+r.path,src);}
for(const r of [...c.baseline_sources,...c.payloads,...c.support])add("after/"+r.path,r.content);
for(const r of c.expected_sources.after){const src=[...c.baseline_sources,...c.payloads].find(x=>x.path===r.path).content;add("formatted/"+r.path,src);add("diffs/"+r.path+".diff","");}
need(Object.keys(known).length===50,"fifty exact known-copy paths, no synthetic actual logs");
const synthResult=JSON.stringify({fixture_only:true,native_execution_accepted:false})+"\n";
const files=[...Object.entries(known).map(([path,s])=>({path,...I.pinText(s)})),{path:"RESULT.json",...I.pinText(synthResult)},{path:"fixture_after/catalogue_a.txt",...I.pinText("not actual media")}].sort((a,b)=>a.path.localeCompare(b.path,"en",{sensitivity:"variant"}));
files.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
const mf={schema:"hepta.finite-joint-gradient.native-manifest.v1",files,output_total_bytes:files.reduce((a,r)=>a+r.bytes,0)};
const data={input:input.input,request:input.request,manifest:JSON.stringify(mf)};
const plan=R.plan(data);
yes("synthetic plan is only a retrieval plan",()=>need(plan.native_execution_accepted===false&&plan.known_copies.length===50&&plan.actual_required.length===2&&plan.files===52,"independent exact plan counts"));
for(const p of plan.known_copies)need(known[p.path]!==undefined&&p.git_blob===I.pinText(known[p.path]).git_blob,"exact reconstructed copy provenance");
no("modified frozen input",()=>R.plan({...data,input:input.input+"\n"}),"unique frozen INPUT");
no("modified frozen request",()=>R.plan({...data,request:input.request+"\n"}),"unique frozen INPUT");
function change(name,f){const x=JSON.parse(JSON.stringify(mf));f(x);no(name,()=>R.plan({...data,manifest:JSON.stringify(x)}));}
change("manifest duplicate",x=>{x.files.push(x.files[0]);x.output_total_bytes+=x.files[0].bytes;});
change("manifest unsorted",x=>x.files.reverse());
change("manifest traversal",x=>x.files[0].path="../escape");
change("manifest absolute",x=>x.files[0].path="/escape");
change("manifest Git private object",x=>x.files[0].path="after/.git/config");
change("manifest wrong total",x=>x.output_total_bytes++);
change("manifest over file cap",x=>{x.files[0].bytes=2097153;x.output_total_bytes=x.files.reduce((a,r)=>a+r.bytes,0);});
const preserve=R.preserveFailure({input:input.input,request:input.request,files:{"partial.log":{encoding:"utf-8",content:"preserved failure\n",provenance:"actual_H_whole_file"},"broken.bin":{encoding:"base64",content:"AB==",provenance:"actual_H_whole_file"}}},"explicit synthetic partial-reception regression; no actual job");
yes("partial retention never accepts",()=>need(preserve.native_execution_accepted===false&&preserve.automatic_retry_or_replacement===false&&preserve.available_files.length===1&&preserve.unverified_or_invalid_files.length===1&&preserve.absent_metadata.length===5,"bounded partial result cannot authorize retry or success"));
const old={input:input.input,request:input.request,launch:input.oldLaunch,status:input.oldStatus,output:input.oldOutput,result:input.oldResult,manifest:input.oldManifest,files:{}};
no("actual other-family manifest cannot substitute",()=>R.verify(old),"bounded manifest");
no("actual other job cannot substitute even with current-family plan",()=>R.verify({...old,manifest:data.manifest}),"actual original job/code/key identity");
const witness='test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")',bad='self.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")';
need(input.tests.split(witness).length===2&&input.carrier.includes("'"+witness+"' in event[\"traceback\"]"),"carrier exact traceback witness equals real helper");
need(input.oldCarrier.includes("'"+bad+"' in event[\"traceback\"]")&&!input.oldCarrier.includes("'"+witness+"' in event[\"traceback\"]"),"historical unexecuted bad witness caught");
need(input.oldCarrier.replace("'"+bad+"'","'"+witness+"'")===input.carrier,"one exact corrective source edit");
return{schema:"hepta.finite-joint-gradient-receiver-selfcheck.v1",passed:true,checks,input_pins:pins,positive_cases:accepted,negative_cases:rejected,synthetic_plan:{file_count:plan.files,known_copy_count:50,required_actual_count:2,native_execution_accepted:false},partial_retention:preserve,
scope:"Pure JavaScript parser/plan/source/rejection checks only. Synthetic manifest and partial files are not native evidence. The complete success path remains subject to the actual original job and full reception.",H_calls:0,Python_execution:false,native_execution_accepted:false};
}
