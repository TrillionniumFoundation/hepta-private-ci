function checkGlobalNduHiaSavedEvidence(blobs,I){
 const pins={"3bdbe5f050caf00f3e983054a29713d5910c85d9":{"bytes":17590,"sha256":"0e8de7b32effea70c0ab5fc1eb43a448a12de32f86d6ec3e8215b5b1b55af2a3","git_blob":"3bdbe5f050caf00f3e983054a29713d5910c85d9"},"5882949ae4d54bb80c8c9fc39a74b8bb2f8a6988":{"bytes":1002,"sha256":"62f9b14424caae595824f03ddec1eb7a8d46143949e1738b2d4780a5510209ba","git_blob":"5882949ae4d54bb80c8c9fc39a74b8bb2f8a6988"},"ef463fe38f06de1a6948a4f3ce639ca1f5f065ef":{"bytes":1790,"sha256":"fe8bd5abd9049231f1a1a267a79e374b8e38cd34c555a304488764ddd5938e8d","git_blob":"ef463fe38f06de1a6948a4f3ce639ca1f5f065ef"},"c96958690855af4155d88eac808f7df4d9cb6d85":{"bytes":764,"sha256":"cfeb63e1e7fd0ce8cbcf2aea916262abb50f177f110fa7a0097d48ed6b1000bd","git_blob":"c96958690855af4155d88eac808f7df4d9cb6d85"},"308850084d524b544c53c11ecdc86eaa48e5dad6":{"bytes":6534,"sha256":"55dcc87dd5c04fe1bea0ed5b92066318e6008398ee5ba5851ddfec92f729d29d","git_blob":"308850084d524b544c53c11ecdc86eaa48e5dad6"},"a4bdc4d5232e4a7a0a5354c5e575006ff0203614":{"bytes":310,"sha256":"b905dcc04c3a13e7063a9680a2cedd3825cbf0049fac52759ece42c6033568b0","git_blob":"a4bdc4d5232e4a7a0a5354c5e575006ff0203614"},"24943c4f948d20d1fccae6af0a1c36543ab07737":{"bytes":2984,"sha256":"b334be2875dafa082863a89402f36dad892f373048ed33e02a50cf076e417007","git_blob":"24943c4f948d20d1fccae6af0a1c36543ab07737"},"d2a118fbe79b8105f0ef35db37bf8eedde216e2e":{"bytes":850,"sha256":"dd0e96ba5d85a14b3a0d251141b2d96c09327b5230bdb4d872527d613019e542","git_blob":"d2a118fbe79b8105f0ef35db37bf8eedde216e2e"},"7a4cb02ddac0cbb93b821f7ba4092c0f0239ac22":{"bytes":784,"sha256":"b19d93e0c4573473d60238ee3df5c75262c596759c4e7ed5ad380cdedba2c785","git_blob":"7a4cb02ddac0cbb93b821f7ba4092c0f0239ac22"},"3a42dff69ac06a2566987f1a89cc6ecc4e18ee18":{"bytes":316,"sha256":"fa7aa97e0c7ee90ac436826f219afd7488fa2883d7cc33bd06fecffa2894a073","git_blob":"3a42dff69ac06a2566987f1a89cc6ecc4e18ee18"},"fddcd4d07fd98707dd3e74a96aa2e7321dda330a":{"bytes":22721,"sha256":"e16038600480410663eb1f6cbeb27401dd1df569c21c703bf1095a7c61edd086","git_blob":"fddcd4d07fd98707dd3e74a96aa2e7321dda330a"},"9a0474d29fb356c27c5fbd0159ec2fa802cd2d00":{"bytes":14700,"sha256":"ad708313e923f4c04a87d071328631382dec05831d9c877857e692f6f18d44a7","git_blob":"9a0474d29fb356c27c5fbd0159ec2fa802cd2d00"},"c123ab4db60c347fbbecb7bb6258eaac07a124a2":{"bytes":188,"sha256":"4d4163dce701abe840ffbddafe5926809f71476a9276b55f9c0d80e432a1f93f","git_blob":"c123ab4db60c347fbbecb7bb6258eaac07a124a2"},"03a7abe41c601c3a9ecfde5e313bf863fa47272a":{"bytes":898,"sha256":"8841001197906fd6847fe40fce464d95886f41f1155d65cb97476791aa5ba588","git_blob":"03a7abe41c601c3a9ecfde5e313bf863fa47272a"},"c368165d483d3b5453c40dc820347470ec53acb3":{"bytes":1820,"sha256":"726c85a681422422e782c3ee09185dc4051c0943dcb0c482fd0f29ed7090c0b5","git_blob":"c368165d483d3b5453c40dc820347470ec53acb3"},"cd144e8516357a8b302e090d1b7c9e652b2d5b68":{"bytes":244,"sha256":"4cbede83c4ca67e1c71b3683f9163d70f69c969dcd4c70a71a51a619b6ccc40f","git_blob":"cd144e8516357a8b302e090d1b7c9e652b2d5b68"},"7a6fed27236ee39209f6cae4d3dd6cd912fbb408":{"bytes":23222,"sha256":"7ee82e6f31c178a4bbe6b120895468db7f21b1d46a55df6944cb8b56eb87a953","git_blob":"7a6fed27236ee39209f6cae4d3dd6cd912fbb408"},"522856e3d3df6ae61f904448ac1d640ddee10d79":{"bytes":14493,"sha256":"30de1383206245d75ffd815e06ba2dbbe2183e34a70fc699ef92922c33c669d0","git_blob":"522856e3d3df6ae61f904448ac1d640ddee10d79"},"8743d5959366d9c44f2fabf4b9e7d3efc75a95c8":{"bytes":3314,"sha256":"597b4a2c8479c7f5bed53794c44f083c26d3ae7f440842e630a823792af99156","git_blob":"8743d5959366d9c44f2fabf4b9e7d3efc75a95c8"},"6b488d546d52b3754d2693a79e4441eb896c9c6d":{"bytes":2569,"sha256":"3e7877a37e2ad47ff1d7d634cda9053244ded136a0991bb1fa8ed269cea4d02e","git_blob":"6b488d546d52b3754d2693a79e4441eb896c9c6d"},"b13416de3f0f6524ce1365c2ce3c77cfbc966ba6":{"bytes":1370,"sha256":"c743b75f857a4ec0170bd0bfaff95257c91658b1f3aaa296c1c40bc8165f8649","git_blob":"b13416de3f0f6524ce1365c2ce3c77cfbc966ba6"},"0aa6571538ca78854a6e294464ae9ea453748178":{"bytes":3513,"sha256":"87a3e34958ac8944f08905cd0b842bc55a352efc9dfe27d5882998ae1791e137","git_blob":"0aa6571538ca78854a6e294464ae9ea453748178"},"0dac6c18311a36330ac6689b1d8d7897b18de882":{"bytes":2166,"sha256":"c72b02d48ac66078a7563bafae0cf95067f5f85552bec68b5cef02ff1bede99a","git_blob":"0dac6c18311a36330ac6689b1d8d7897b18de882"},"be738075fd7b1968a96db5a495338b9e7c65ecaf":{"bytes":1938,"sha256":"22b81b69a9baaf9f548b3e0a205fa5b01b1ef989a641786cc5358ea2be06f5e4","git_blob":"be738075fd7b1968a96db5a495338b9e7c65ecaf"},"1131bca6fff1bc8712ebad1c2e648db083ca8cba":{"bytes":27752,"sha256":"37123939db756ea345c21450c6bfcbb150e18248ac560b5517bdc1248bb7dc27","git_blob":"1131bca6fff1bc8712ebad1c2e648db083ca8cba"},"40969ce46faacd63d32bf55a5b4c69d0b23d62e5":{"bytes":18122,"sha256":"8f352ebcfc4ae7820103115ace1f864dcfb0ad4e5134ba868c813b6e2cab1771","git_blob":"40969ce46faacd63d32bf55a5b4c69d0b23d62e5"},"08bfee7a527e8e4ff548ab1e71b5e9a3693ceb0d":{"bytes":18124,"sha256":"3ff4427b1f3bf5355348aa924315c877558f855580357912d70f29bfd515f201","git_blob":"08bfee7a527e8e4ff548ab1e71b5e9a3693ceb0d"},"6ff10cd13c8e1fe6a76aafc0b80f960ee7ae3da2":{"bytes":18125,"sha256":"53ffccddefe4ffbb3096305ebf1df3ba191e1ba523112dd6cb9898db1b730937","git_blob":"6ff10cd13c8e1fe6a76aafc0b80f960ee7ae3da2"},"010c96ca85476492bfc6c112eb22d31a81e2a1b4":{"bytes":3528,"sha256":"0ab00a6b1c51efda4e3709e7ad3e142b70a063bdea9a35ec151eae035b5ac289","git_blob":"010c96ca85476492bfc6c112eb22d31a81e2a1b4"},"01b70574f197797c7639e8abc83f5d3362cf72b3":{"bytes":5149,"sha256":"2437d4dae7d02c7c7ed663fd05d1c6a1e5ececbf48ece41aef7e4ec1ce156ba4","git_blob":"01b70574f197797c7639e8abc83f5d3362cf72b3"},"2de85745b270bcd551fba84bd5223b747fe0a4a1":{"bytes":3883,"sha256":"79e8e4998f3ff3727f1afb802460c3114cdefefdb2b1130833f3fd87c55f9858","git_blob":"2de85745b270bcd551fba84bd5223b747fe0a4a1"},"bd1b5f30540f9519375053ba02ba3ccb82d80b03":{"bytes":3427,"sha256":"64a124591a0f17dc5c044e0011f55bd37adfd6692eb59e6822d734c73f55a2b7","git_blob":"bd1b5f30540f9519375053ba02ba3ccb82d80b03"},"1b47d452c48e7304b43af4ccae45bd2d6e859597":{"bytes":3398,"sha256":"eb4b4b1e6c1cb6d42cee99a633c50db9f9bd0d05f3674c1edf6a39d7c44ba234","git_blob":"1b47d452c48e7304b43af4ccae45bd2d6e859597"},"185e36399a66eaf0d705feda4f353511144e0ddb":{"bytes":10675,"sha256":"fd170e498c14140ad2f435fc752053334476b06672d86090a92b055e562f1c40","git_blob":"185e36399a66eaf0d705feda4f353511144e0ddb"},"ec778837e7b4e73cc553dc84265c269f73347258":{"bytes":8671,"sha256":"40afee8d9702821db37917d2678599223c5d10c5267908ff317f7f57e80fa834","git_blob":"ec778837e7b4e73cc553dc84265c269f73347258"},"030906db8d33afabf28f64550f7baa3fcde3ec92":{"bytes":5280,"sha256":"cd2fa1dba9c462fa16bbbd062a4e04e00821f76222e9ecd8a34e13374637d29b","git_blob":"030906db8d33afabf28f64550f7baa3fcde3ec92"},"d3d90348d916432095f24c9580157c145b28bb15":{"bytes":1542,"sha256":"7107b27be39baa62a46d3ab4d324063a24eb54cfed4b0ebc0d8797559fcf6535","git_blob":"d3d90348d916432095f24c9580157c145b28bb15"},"04a5c844536758e882fa9bf7a3bf9d9f1a25ed8c":{"bytes":9177,"sha256":"7a9140573f9ef8a40b1075f6b03aa0e22a6f13122b399fa3a490e981e9bf1a3e","git_blob":"04a5c844536758e882fa9bf7a3bf9d9f1a25ed8c"},"d1e9c193438b0382dbcbf79e6eadf2284efe5090":{"bytes":2788,"sha256":"651eed719f8588332072b4ef951ccb62ea5f4823712968c0810e644d3de996f6","git_blob":"d1e9c193438b0382dbcbf79e6eadf2284efe5090"},"fc059f5f47c5fb93bd3a2b51bd045dfff2dc4cc1":{"bytes":7010,"sha256":"82195f443f17f1de72a7c8d11ea6e0fcc55874682d106e69f7a3382d9a5b0194","git_blob":"fc059f5f47c5fb93bd3a2b51bd045dfff2dc4cc1"},"67e9c692aefd017057ba7d417f5dac35fb041868":{"bytes":7364,"sha256":"7c9f00b2794e8a4c842d62046b76ae3c19cdcdad57da97176019eae89d3ee513","git_blob":"67e9c692aefd017057ba7d417f5dac35fb041868"},"cdd27202e5c0dd84954bcebd80b9ea6cb65a7d3c":{"bytes":2033,"sha256":"cb01e8588748cdd1da9a25320ba53548236f058d47fce34479438a20aabfa234","git_blob":"cdd27202e5c0dd84954bcebd80b9ea6cb65a7d3c"},"33de0259592b987fdb5e779632fbcc86cac39c6b":{"bytes":1551,"sha256":"7162798f83667ab86f9b349d62609309db2d62283a3ebe407a23154bbdd13a3d","git_blob":"33de0259592b987fdb5e779632fbcc86cac39c6b"}};
 let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
 function stable(x){if(x===null||typeof x!=="object")return JSON.stringify(x);if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";}
 const same=(a,b,m)=>need(stable(a)===stable(b),m);
 for(const [id,p]of Object.entries(pins)){need(typeof blobs[id]==="string","complete pinned input "+id);same(I.pinText(blobs[id]),p,"exact input "+id);}
 const J=id=>JSON.parse(blobs[id]);
 function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const c=a%b;a=b;b=c;}return a;}
 function rat(a,b=1n){a=BigInt(a);b=BigInt(b);if(!b)throw Error("zero denominator");if(b<0n){a=-a;b=-b;}const g=gcd(a,b);return [a/g,b/g];}
 function r(x){if(Array.isArray(x))return x;if(typeof x==="number"){if(!Number.isSafeInteger(x))throw Error("not exact integer");return rat(x);}if(typeof x==="bigint")return rat(x);if(!/^-?\d+(?:\/[1-9]\d*)?$/.test(x))throw Error("bad rational");const [a,b="1"]=x.split("/");return rat(a,b);}
 const add=(a,b)=>{a=r(a);b=r(b);return rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);};
 const neg=a=>{a=r(a);return [-a[0],a[1]];},sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>{a=r(a);b=r(b);return rat(a[0]*b[0],a[1]*b[1]);},div=(a,b)=>{b=r(b);if(!b[0])throw Error("zero divide");return mul(a,[b[1],b[0]]);};
 const cmp=(a,b)=>{a=r(a);b=r(b);const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;};
 const q=a=>{a=r(a);return String(a[0])+(a[1]===1n?"":"/"+a[1]);},eq=(a,b,m)=>need(cmp(a,b)===0,m);
 const sum=xs=>xs.reduce(add,r(0)),pos=a=>cmp(a,0)>0?r(a):r(0);
 function pmf(rows){const m=new Map();for(const [l,p]of rows){need(cmp(p,0)>=0,"nonnegative saved law mass");const k=q(l);m.set(k,add(m.get(k)||r(0),p));}eq(sum([...m.values()]),1,"full saved law normalized");return [...m.entries()].filter(([,p])=>cmp(p,0)>0).map(([l,p])=>[r(l),p]);}
 function tail(law,tau){need(cmp(tau,0)>0&&cmp(tau,1)<=0,"valid saved tail probability");let left=r(tau),total=r(0);for(const [l,p]of [...law].sort((a,b)=>-cmp(a[0],b[0]))){const take=cmp(left,p)<0?left:p;total=add(total,mul(take,l));left=sub(left,take);if(cmp(left,0)===0)break;}eq(left,0,"sorted saved tail fully consumed");return div(total,tau);}
 const mean=law=>neg(sum(law.map(([l,p])=>mul(l,p)))),hinge=(law,eta)=>sum(law.map(([l,p])=>mul(p,pos(sub(l,eta)))));
 const gPrefix="research/wsp_global_ndu_risk_construction_20261221_0b80/";
 const globalFiles={
  "EVENTS.jsonl":"3bdbe5f050caf00f3e983054a29713d5910c85d9","EXECUTION_RECEIPT.json":"5882949ae4d54bb80c8c9fc39a74b8bb2f8a6988",
  "MATHEMATICS.zh.md":"308850084d524b544c53c11ecdc86eaa48e5dad6","MATHEMATICS_REVIEWED.zh.md":"67e9c692aefd017057ba7d417f5dac35fb041868",
  "MATH_REVIEW_REVISION.json":"c96958690855af4155d88eac808f7df4d9cb6d85","PEER_INPUT_PIN.json":"a4bdc4d5232e4a7a0a5354c5e575006ff0203614",
  "PEER_REVIEW.zh.md":"24943c4f948d20d1fccae6af0a1c36543ab07737","PROTOCOL_FROZEN.json":"d2a118fbe79b8105f0ef35db37bf8eedde216e2e",
  "README.zh.md":"010c96ca85476492bfc6c112eb22d31a81e2a1b4","RESULT.json":"7a4cb02ddac0cbb93b821f7ba4092c0f0239ac22","check_exact_fixtures.py":"fc059f5f47c5fb93bd3a2b51bd045dfff2dc4cc1"};
 const bind=(value,id,label)=>{need(!!pins[id],"available actual pinned body "+label);need(value.bytes===pins[id].bytes&&value.sha256===pins[id].sha256,"retained path-byte identity "+label);};
 const manifest=J("ef463fe38f06de1a6948a4f3ce639ca1f5f065ef"),result=J(globalFiles["RESULT.json"]),protocol=J(globalFiles["PROTOCOL_FROZEN.json"]),receipt=J(globalFiles["EXECUTION_RECEIPT.json"]);
 need(manifest.scientific_execution_count===1&&manifest.files.length===11,"one historical finite fixture execution,11 files");
 same(manifest.files.map(x=>x.name).sort(),Object.keys(globalFiles).sort(),"complete11 global manifest names");
 for(const e of manifest.files)bind(e,globalFiles[e.name],gPrefix+e.name);
 for(const [name,p]of Object.entries(protocol.pins))bind(p,globalFiles[name],"global protocol "+name);
 for(const [name,p]of Object.entries(J(globalFiles["MATH_REVIEW_REVISION.json"]).pins))bind(p,globalFiles[name],"math revision "+name);
 bind(J(globalFiles["PEER_INPUT_PIN.json"]),globalFiles["MATHEMATICS.zh.md"],"math peer original preimage");
 need(protocol.status==="FROZEN_NOT_EXECUTED"&&protocol.all_inputs_synthetic_and_fixed===true,"historical frozen synthetic scope");
 same([protocol.objective_cases,protocol.vertex_evaluations,protocol.quarter_grid_checks,protocol.analytic_band_structures],[108,648,125,48],"declared finite scope");
 need(result.status==="PASS"&&receipt.exit_code===0&&receipt.output===blobs[globalFiles["RESULT.json"]]+"\n","whole historical result/receipt binding");
 same([result.finite_objective_cases,result.exhaustive_deterministic_reference_evaluations,result.quarter_grid_mixture_checks,result.analytic_band_structures],[108,648,125,48],"archived counts,not rerun here");
 for(const k of ["real_model_forwards","real_worlds_or_graphs","real_PMF_or_DP","native_or_VM","external_solver_calls","gradient_or_fitting_steps"])need(result[k]===0,"historical zero "+k);
 const fixtures=[
  [["1","3/4","1/10","1",false]],
  [["1/2","51/100","0","0",false],["1/3","3/4","17/100","1",false],["1/6","9/10","8/25","2",false]],
  [["1/4","1/2","1/4","1",false],["1/4","1","1/20","2",false],["1/4","1/4","2/5","1",true],["1/4","3/4","1/10","0",false]]
 ];
 const events=blobs[globalFiles["EVENTS.jsonl"]].trimEnd().split("\n").map(JSON.parse);
 need(events.length===108,"108 retained choices");const evidenceRows=[];let nonzeroRisk=0,tieStops=0,selectedEvaluations=0;
 for(let i=0;i<events.length;i++){
  const e=events[i],caseId=Math.floor(i/36),local=i%36;
  need(e.case===caseId&&e.c===["0","1/50","1/5"][Math.floor(local/12)]&&e.kappa===["0","1/20","1/5","1"][Math.floor(local%12/3)]&&e.tau===["1","1/5","1/20"][local%3],"exact event axis "+i);
  const rows=fixtures[e.case],xs=e.keep.map(r);need(xs.length===rows.length&&xs.every(x=>cmp(x,0)===0||cmp(x,1)===0),"fixed eligible binary selected control");
  const atoms=[];let calls=r(2);const eta=r(e.eta),lam=div(e.kappa,e.tau);
  for(let j=0;j<rows.length;j++){
   const [w,qj,f,n,locked]=rows[j],x=xs[j];need(!locked||cmp(x,0)===0,"locked STOP respected");
   atoms.push([r(f),mul(w,sub(1,x))],[sub(f,1),mul(mul(w,x),qj)],[add(f,1),mul(mul(w,x),sub(1,qj))]);
   calls=add(calls,mul(mul(w,n),x));
   const d=sub(add(mul(qj,pos(sub(sub(f,1),eta))),mul(sub(1,qj),pos(sub(add(f,1),eta)))),pos(sub(f,eta)));
   const gain=sub(sub(sub(mul(2,qj),1),mul(e.c,n)),mul(lam,d));
   const selected=cmp(w,0)>0&&!locked&&cmp(gain,0)>0?1:0;eq(x,selected,"recorded-eta coordinate gain and frozen STOP tie "+i+"/"+j);
   if(!locked&&cmp(gain,0)===0&&cmp(x,0)===0)tieStops++;
  }
  const support=[...new Set(rows.flatMap(row=>[-1,0,1].map(z=>q(add(row[2],z)))))];
  need(e.knots===support.length&&support.includes(e.eta),"complete possible loss knots and recorded eta");
  const law=pmf(atoms),mu=mean(law),cv=tail(law,e.tau),value=sub(sub(sub(mu,mul(e.c,calls)),"3/100"),mul(e.kappa,cv));
  eq(value,e.optimal_value,"selected objective independently sorted-tail evaluated "+i);
  const surrogate=sub(sub(sub(sub(mu,mul(e.c,calls)),"3/100"),mul(e.kappa,eta)),mul(lam,hinge(law,eta)));
  eq(surrogate,value,"recorded eta gives same complete scalar objective "+i);
  if(cmp(e.kappa,0)>0){nonzeroRisk++;const above=sum(law.filter(([l])=>cmp(l,eta)>0).map(([,p])=>p)),atOrAbove=sum(law.filter(([l])=>cmp(l,eta)>=0).map(([,p])=>p));need(cmp(above,e.tau)<=0&&cmp(e.tau,atOrAbove)<=0,"exact mass quantile at selected positive-risk eta "+i);}
  need(e.vertex_reference_equal===true,"historical reference flag retained,not recomputed search");
  evidenceRows.push({event_index:i,case:e.case,c:e.c,kappa:e.kappa,tau:e.tau,eta:e.eta,keep:e.keep,mean:q(mu),CVaR:q(cv),expected_calls:q(calls),selected_objective:q(value),recorded_eta_surrogate:q(surrogate)});
  selectedEvaluations++;
 }
 // Independent exact integration of the fixed two-world counterexample, not a real world/model.
 const p1=pmf([[r(0),r(1)]]),p2=pmf([[r("1/10"),r(1)]]),c1=pmf([[r(1),r("1/100")],[r("-1/4"),r("99/100")]]);
 const pool=(a,b)=>pmf([...a,...b].map(([l,p])=>[l,div(p,2)])),pp=pool(p1,p2),pc=pool(c1,p2),tau=r("1/20");
 eq(tail(p1,tau),0,"world1 parent");eq(tail(c1,tau),0,"world1 child");eq(tail(pp,tau),"1/10","mixed parent");eq(tail(pc,tau),"19/100","mixed child");
 const gain=sub(mean(pc),mean(pp)),riskGain=sub(tail(pc,tau),tail(pp,tau));
 eq(gain,"19/160","global mean gain");eq(riskGain,"9/100","global risk increase");eq(div(gain,riskGain),"95/72","exact kappa break-even");eq(hinge(pc,"1/10"),"9/2000","shared-parent-eta candidate hinge");
 same(result.counterexample,{per_world_risk_pass:true,mixture_parent_CVaR:"1/10",mixture_child_CVaR:"19/100",mean_gain:"19/160",kappa_break_even:"95/72",shared_eta0:"1/10",child_hinge:"9/2000"},"archived counterexample all fields");
 // Saved HIA workload/reference checks. No Core interpreter, native, VM or SMT execution.
 const hProtocol=J("0aa6571538ca78854a6e294464ae9ea453748178"),summary=J("1131bca6fff1bc8712ebad1c2e648db083ca8cba");
 const hFiles={
  "DESIGN_HISTORY.zh.md":"03a7abe41c601c3a9ecfde5e313bf863fa47272a","MATHEMATICS.zh.md":"ec778837e7b4e73cc553dc84265c269f73347258",
  "bound.core.json":"01b70574f197797c7639e8abc83f5d3362cf72b3","bound.expected.json":"fddcd4d07fd98707dd3e74a96aa2e7321dda330a","bound.hia":"cdd27202e5c0dd84954bcebd80b9ea6cb65a7d3c","bound.workload.json":"9a0474d29fb356c27c5fbd0159ec2fa802cd2d00",
  "build_inputs.py":"185e36399a66eaf0d705feda4f353511144e0ddb","cost_policy.json":"c123ab4db60c347fbbecb7bb6258eaac07a124a2","objective.json":"cd144e8516357a8b302e090d1b7c9e652b2d5b68",
  "odd.core.json":"2de85745b270bcd551fba84bd5223b747fe0a4a1","odd.expected.json":"7a6fed27236ee39209f6cae4d3dd6cd912fbb408","odd.hia":"33de0259592b987fdb5e779632fbcc86cac39c6b","odd.workload.json":"522856e3d3df6ae61f904448ac1d640ddee10d79"
 };
 need(Object.keys(hProtocol.source_pins).length===18&&Object.keys(hFiles).length===13,"18 historical source pins;13 available current inputs");
 for(const [name,id]of Object.entries(hFiles))bind(hProtocol.source_pins[name],id,"HIA available raw input "+name);
 need(hProtocol.expected_native_calls===444&&hProtocol.expected_vm_calls===444&&hProtocol.adoption_requested===false&&hProtocol.baseline_equals_candidate===true,"original planned counts,no adoption");
 const C=1n<<20n,BIAS=1n<<52n,INVALID=(1n<<53n)-1n;const workloadRows=[];
 for(const cfg of hProtocol.configurations){
  const ex=J(hFiles[cfg.label+".expected.json"]),work=J(hFiles[cfg.label+".workload.json"]);
  need(ex.length===111&&work.cases.length===111&&cfg.cases===111&&work.repetitions===1&&work.warmup_iterations===0,"exact111 workload and provenance");
  need(work.schema==="hepta.hia.agent.workload.v1","workload schema");let valid=0,invalid=0,minValue=null,maxValue=null;
  for(let i=0;i<111;i++){
   const e=ex[i],w=work.cases[i],a=e.arguments;
   same(w.arguments,a,"paired original arguments");need(a.length===3&&a.every(z=>Number.isSafeInteger(z)&&z>=0&&z<=4294967295),"typed u32 arguments");
   need(w.function==="wsp_risk_atom_"+cfg.label+"_v1"&&w.expected.status==="returned"&&w.expected.values.length===1,"fixed scalar expected function");
   const [lc,fee,ec]=a.map(BigInt),ok=lc<=2n*C&&fee<=C&&ec<=2n*C;
   if(!ok){invalid++;same(e.reference,{kind:"invalid_domain",returned_sentinel:Number(INVALID)},"invalid domain reference");need(BigInt(w.expected.values[0])===INVALID,"invalid domain expected sentinel");continue;}
   valid++;const loss=lc-C,eta=ec-C,reward=rat(-(fee+loss),97n),physicalEta=rat(eta,97n),lambda=rat(cfg.n,cfg.d),utility=sub(reward,mul(lambda,pos(sub(neg(reward),physicalEta))));
   const corrected=mul(mul(cfg.p,mul(cfg.d,97)),add(utility,rat(fee,97n)));
   need(corrected[1]===1n,"independent realized utility gives exact integer");
   const atom=-BigInt(cfg.p)*(BigInt(cfg.d)*loss+BigInt(cfg.n)*(fee+loss-eta>0n?fee+loss-eta:0n));
   need(atom===corrected[0]&&atom>=-BIAS&&atom<=1n<<50n,"signed atom/common-fee cancellation and exact bounds");
   same(e.reference,{corrected_integer:Number(atom),eta:q(physicalEta),fee:q(rat(fee,97n)),kind:"exact_realized_utility",lambda:q(lambda),probability:q(rat(cfg.p,C)),reward:q(reward),utility:q(utility)},"all exact reference fields");
   need(Number.isSafeInteger(w.expected.values[0])&&BigInt(w.expected.values[0])===BIAS+atom&&BIAS+atom<INVALID,"whole exact encoded output");
   if(minValue===null||atom<minValue)minValue=atom;if(maxValue===null||atom>maxValue)maxValue=atom;
  }
  need(valid===98&&invalid===13&&cfg.valid_cases===98,"exact valid/invalid domain counts");
  workloadRows.push({label:cfg.label,saved_cases:111,valid,invalid,minimum_corrected_integer:String(minValue),maximum_corrected_integer:String(maxValue),new_machine_execution:false});
 }
 const proofs=["core_admission","behavior_equivalence","encoding_check","lowering_refinement"];
 same(hProtocol.required_proofs,proofs,"original required proof gate");same(J(hFiles["objective.json"]).required_claims,proofs,"objective proof gate");
 const cost=J(hFiles["cost_policy.json"]);need(cost.expected_invocations==="0"&&cost.external_costs_complete===false&&Object.values(cost.external_costs).every(x=>x===null),"unknown full cost,zero future invocation assumption");
 const eIds=["40969ce46faacd63d32bf55a5b4c69d0b23d62e5","08bfee7a527e8e4ff548ab1e71b5e9a3693ceb0d","6ff10cd13c8e1fe6a76aafc0b80f960ee7ae3da2"];
 const pIds=["0aa6571538ca78854a6e294464ae9ea453748178","0dac6c18311a36330ac6689b1d8d7897b18de882","be738075fd7b1968a96db5a495338b9e7c65ecaf"];
 const coreIds=["2de85745b270bcd551fba84bd5223b747fe0a4a1","bd1b5f30540f9519375053ba02ba3ccb82d80b03","1b47d452c48e7304b43af4ccae45bd2d6e859597"];
 const outcomeRows=[];need(summary.odd_revisions.length===3,"three preserved attempts");
 const namedObligations=["caller_contract_nonvacuous","machine_memory_access_bounds","sysv_stack_alignment_and_preservation","all_inputs_reach_a_terminal_model_outcome","core_to_final_image_return_abort_and_caller_bytes"];
 for(let i=0;i<3;i++){
  const e=J(eIds[i]),v=e.validation,p=e.proof_binding,s=summary.odd_revisions[i],protocolI=J(pIds[i]),core=J(coreIds[i]);
  need(e.outcome==="unknown"&&p.status==="unknown"&&v.status==="unknown"&&v.complete===false&&v.ok===false,"three required-refinement unknown outcomes");
  need(p.claim==="lowering_refinement"&&p.execution_authority_granted===false&&p.global_safety_proved===false,"proof does not confer authority or global safety");
  need(p.unproved_obligations.some(x=>x.id==="requested_property"),"requested property explicitly unproved");
  need(p.subject.base_program.sha256===pins[coreIds[i]].sha256,"exact raw Core input not canonical hash");
  need(p.subject.candidate_core_sha256===v.core_sha256&&v.core_sha256===e.artifact_binding.candidate_core_sha256&&v.core_sha256===p.subject.candidate.sha256,"retained canonical Core identity agrees");
  need(v.core_sha256!==pins[coreIds[i]].sha256,"do not substitute raw JSON SHA for canonical Core SHA");
  same(e.artifact_binding.native_artifact,p.subject.native_artifact,"exact final artifact subject");
  need(e.artifact_binding.final_image_sha256===v.image_binding.final_image_sha256&&v.subject.final_image_sha256===v.image_binding.final_image_sha256,"exact final ELF binding");
  need(e.artifact_binding.object_sha256===v.image_binding.object_sha256&&v.subject.object_sha256===v.image_binding.object_sha256,"exact object binding");
  same(v.obligations.map(x=>x.name),namedObligations,"all five named obligations");
  same(v.obligations.map(x=>x.expected),["sat","unsat","unsat","unsat","unsat"],"expected nonvacuity/violation polarity");
  same(v.obligations.map(x=>x.result),["sat","unsat","unsat","unsat","unknown"],"four discharged obligations and one UNKNOWN");
  need(Object.keys(v.claims).length===0&&v.elapsed_seconds>=60&&v.elapsed_seconds<61,"incomplete claim set,recorded deadline time");
  need(e.queries.length===5,"all query identities retained");
  for(let j=0;j<5;j++){need(e.queries[j].name===v.obligations[j].query_file&&e.queries[j].sha256===v.obligations[j].query_sha256&&e.queries[j].artifact.sha256===e.queries[j].sha256,"query-result exact binding");}
  bind(s.protocol,pIds[i],"summary actual protocol");bind(s.actual_evidence,eIds[i],"summary actual independent evidence");need(s.actual_evidence.artifact.sha256===pins[eIds[i]].sha256,"summary evidence artifact identity");
  const mappings={native_binding:e.artifact_binding,candidate_core_sha256:v.core_sha256,model_counts:v.model_counts,checker_elapsed_seconds:v.elapsed_seconds,obligations:v.obligations,checker_source_identity:e.source_identity,solver:e.solver,scope:v.property,assumptions:v.assumptions,query_artifacts:e.queries};
  for(const [k,value]of Object.entries(mappings))same(s[k],value,"summary whole original field "+k);
  need(s.label==="odd_v"+(i+1)&&s.operations===[38,33,28][i]&&s.operations===core.functions[0].blocks.reduce((n,b)=>n+b.ops.length,0),"actual Core operations/count label");
  need(core.functions.length===1&&core.functions[0].name==="wsp_risk_atom_odd_v1"&&core.functions[0].blocks.length===[1,1,3][i],"exact one scalar function and CFG counts");
  need(s.native_evaluate_requested===false&&s.new_native_calls===0&&s.new_VM_calls===0&&s.required_proof_satisfied===false&&s.query_raw_bytes_recovered===false,"no accepted machine execution/query raw recovery");
  same(protocolI.required_proofs,proofs,"revision cannot relax proof gate");
  if(i){same(protocolI.per_context_budget,hProtocol.per_context_budget,"unchanged revision resources");need(protocolI.expected_native_calls===222&&protocolI.expected_vm_calls===222&&protocolI.adoption_requested===false&&protocolI.no_budget_or_acceptance_relaxation===true,"revision planned calls remain plan only");}
  outcomeRows.push({label:s.label,raw_core_sha256:p.subject.base_program.sha256,canonical_core_sha256:v.core_sha256,final_image_sha256:e.artifact_binding.final_image_sha256,operations:s.operations,model_counts:v.model_counts,obligations:v.obligations.map(o=>({name:o.name,result:o.result,expected:o.expected})),required_refinement:"unknown",recorded_checker_seconds:v.elapsed_seconds,new_native_calls:0,new_VM_calls:0});
 }
 for(const k of ["total_new_native_calls","total_new_VM_calls","total_new_model_forwards","total_new_fit_or_DP","production_adoptions"])need(summary[k]===0,"summary zero actual "+k);
 need(summary.bound_context.status==="operational_unknown"&&summary.bound_context.replacement_allocated===false&&summary.bound_context.candidate_or_emit_or_evaluate_requested===false,"bound allocation unknown,no rerun");
 need(summary.external_costs_complete===false&&summary.full_search_cost_complete===false,"no amortized value conclusion");
 // Metadata records document packaging, not retrieval of the original private ZIP or fresh execution.
 const archive=J("3a42dff69ac06a2566987f1a89cc6ecc4e18ee18"),library=J("c368165d483d3b5453c40dc820347470ec53acb3");
 need(archive.bytes===244752&&archive.members===183&&archive.logical_payload_bytes===871507&&archive.all_members_read_back===true,"original archive receipt claims preserved");
 need(library.isError===false&&library.structuredContent.results.length===2&&library.structuredContent.results.every(x=>x.status==="succeeded"),"historical storage receipts,not verification claims");
 need(library.structuredContent.results.find(x=>x.file_name.endsWith(".zip")).file_size_bytes===archive.bytes,"archive/storage size agreement only");
 const priorFixed=J("d1e9c193438b0382dbcbf79e6eadf2284efe5090");
 need(priorFixed.prepared_case_axis===305&&priorFixed.c10_retained_verifier.cases===16&&priorFixed.c10_retained_verifier.outcomes.OPTIMAL===16,"prior exact fixed-C scope");
 need(priorFixed.c10_retained_verifier.global_seal_not_created===true&&priorFixed.c10_retained_verifier.independent_law_not_released===true,"prior fixed-C prefix not global quality closure");
 return {schema:"hepta.R23.global-NDU-HIA.saved-evidence-check.v1",checks,passed:true,complete_pinned_inputs:Object.keys(pins).length,
  selected_saved_objective_evaluations:selectedEvaluations,positive_risk_selected_quantiles:nonzeroRisk,observed_zero_gain_STOP_coordinates:tieStops,
  selected_saved_rows:evidenceRows,other_candidates_or_etas_searched:0,historical_reference_counts:{vertices:648,quarter_grid:125,analytic_bands:48,rerun_by_this_checker:false},
  counterexample:{world1_parent_CVaR:"0",world1_child_CVaR:"0",mixed_parent_CVaR:"1/10",mixed_child_CVaR:"19/100",global_mean_gain:"19/160",risk_increase:"9/100",kappa_break_even:"95/72",child_at_parent_shared_eta_hinge:"9/2000"},
  HIA_saved_reference_rows:workloadRows,HIA_original_machine_evidence:outcomeRows,HIA_machine_or_Core_execution:0,
  HIA_original_source_pins_available_here:13,HIA_original_source_pins_claimed_by_archive:18,HIA_full_original_archive_retrieved:false,
  fixed_C_scope:{prepared_axis:305,prior_c10_OPTIMAL_cases:16,global_NDU_or_shared_parameter_optimality_implied:false,construction_seal_implies_all_optimal:false},
  new_model_forwards:0,new_worlds_or_real_PMF_or_DP:0,new_solver_calls:0,new_native_or_VM_calls:0,Python_execution:false,H_calls:0,refs_changed:false,
  limits:["Selected saved controls were exactly evaluated; no fresh optimizer/all-eta/vertex search or 305 execution.",
   "A mathematical fixed-C free-box scalar optimum does not imply shared-encoder/parameter-family or multiple-law/hard-constraint optimality.",
   "HIA obligations are original stored receipts; raw SMT queries, object and final ELF bytes were not newly retrieved, solved or executed.",
   "Historical archive/storage claims are bounded metadata review, not a new readback of the 183-member private ZIP.",
   "Prior fixed-C construction sealing and c10 statuses are preserved separately from global NDU and production/runtime qualification."],
  all_repository_audit_complete:false};
}
