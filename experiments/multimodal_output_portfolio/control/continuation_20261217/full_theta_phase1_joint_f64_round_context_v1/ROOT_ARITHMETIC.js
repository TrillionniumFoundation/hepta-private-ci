function inspectRound2(input){
 let checks=0;function ok(c,m){checks++;if(!c)throw Error(m);}
 function gcd(a,b){a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;}
 function q(v){ok(Array.isArray(v)&&v.length===2,"pair");let a=BigInt(v[0]),b=BigInt(v[1]);ok(b>0n,"denominator");const g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>q([a[0]*b[1]+b[0]*a[1],a[1]*b[1]]),sub=(a,b)=>add(a,[-b[0],b[1]]),mul=(a,b)=>q([a[0]*b[0],a[1]*b[1]]),cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0,eq=(a,b)=>cmp(a,b)===0,pair=a=>a.map(String),zero=[0n,1n];
 function assess(qual){let H=zero,S=zero,pass=0,nonreg=0,seen=new Set(),byMode={},byLaw={},worst=[];
 ok(qual.rows.length===96,"all96");
 for(const r of qual.rows){ok(r.available===true,"available");const k=r.law+":"+r.context+":"+r.modality;ok(!seen.has(k),"unique");seen.add(k);
 const y=q(r.quality),kap=q(r.kappa),margin=sub(y,kap),base=sub(y,q(r.q0)),def=margin[0]<0n?[-margin[0],margin[1]]:zero;
 ok(eq(margin,q(r.kappa_margin))&&eq(margin,q(r.target_margin))&&eq(def,q(r.deficit))&&eq(base,q(r.baseline_nonregression_margin)),"full exact row");
 ok(eq(kap,q(r.target))&&r.original_kappa_pass===(margin[0]>=0n)&&r.baseline_nonregression_pass===(base[0]>=0n),"flags");
 pass+=margin[0]>=0n?1:0;nonreg+=base[0]>=0n?1:0;
 if(cmp(def,H)>0){H=def;worst=[k];}else if(eq(def,H)&&def[0]>0n)worst.push(k);S=add(S,def);
 (byMode[r.modality]??={pass:0,total:0}).total++;byMode[r.modality].pass+=margin[0]>=0n?1:0;
 (byLaw[r.law]??={pass:0,total:0}).total++;byLaw[r.law].pass+=margin[0]>=0n?1:0;
 }
 ok(eq(H,q(qual.max_deficit))&&eq(S,q(qual.sum_deficit)),"H S");
 return {H,S,pass,nonreg,byMode,byLaw,worst};
 }
 const a=assess(input.anchor.actual_quality);ok(a.pass===80,"retained80");const eta=[1n,16n],hb=mul(a.H,[15n,16n]),sb=sub(a.S,mul(eta,a.H));
 ok(eq(a.H,q(input.decision.anchor_residual[0]))&&eq(a.S,q(input.decision.anchor_residual[1]))&&eq(hb,q(input.decision.filter_H_bound))&&eq(sb,q(input.decision.filter_S_bound)),"filter origin");
 const cm=new Map(input.cold.all_three.map(x=>[x.label,x])),pm=new Map(input.producerManifest.files.map(x=>[x.name,x])),km=new Map(input.coldManifest.files.map(x=>[x.name,x]));let out=[];
 for(const [label,e]of Object.entries(input.endpoints)){const v=assess(e.quality),d=input.decision.candidates.find(x=>x.label===label),c=cm.get(label);
 const noInc=cmp(v.H,a.H)<=0,h=cmp(v.H,hb)<=0,s=cmp(v.S,sb)<=0,filter=noInc&&(h||s);
 ok(d.filter_H_not_increased===noInc&&d.filter_H_fraction_reduction===h&&d.filter_S_absolute_reduction===s&&d.fixed_exact_filter_pass===filter&&!filter,"fixed rejection");
 ok(eq(v.H,q(d.quality_residual[0]))&&eq(v.S,q(d.quality_residual[1])),"decision quality");
 ok(JSON.stringify(c.independent_actual_edit)===JSON.stringify(e.edit),"whole cold edit receipt");
 const ed=e.edit,units=ed.blocks.reduce((sum,b)=>sum+BigInt(b.squared_edit_units_2pow_minus298),0n);ok(units===BigInt(ed.squared_edit_units_2pow_minus298)&&BigInt(ed.squared_edit_denominator)===(1n<<298n),"block units");
 const norm=q(ed.actual_L2_squared);ok(eq(norm,q([units,1n<<298n]))&&cmp(norm,[1n,64n])<=0&&ed.protected_parameter_words===291920&&ed.free_parameter_words===535203,"norm origin radius");
 ok(ed.blocks.length===16&&ed.blocks.reduce((s,x)=>s+x.parameter_words,0)===827123,"all words");
 for(const name of ["adapter_w","adapter_b","head0_w","head0_b"]){const b=ed.blocks.find(x=>x.name===name);ok(b.changed_words===0&&BigInt(b.squared_edit_units_2pow_minus298)===0n,"protected block");}
 ok(c.all_complete_producer_bytes_equal&&c.all8_complete_archives.length===8,"cold full eight");
 for(const p of [c.full_endpoint,c.full_assessment,c.full_structure,...c.all8_complete_archives.map(x=>x.archive)]){ok(JSON.stringify(pm.get(p.name))===JSON.stringify(p)&&JSON.stringify(km.get(p.name))===JSON.stringify(p),"producer cold complete pin");}
 const cell=e.structure.contexts.reduce((s,x)=>s+x.changed_Hamilton16_nodes.length,0);
 out.push({label,pass:v.pass,total:96,baseline_nonregression_pass:v.nonreg,H:pair(v.H),S:pair(v.S),H_decimal:Number(v.H[0])/Number(v.H[1]),S_decimal:Number(v.S[0])/Number(v.S[1]),by_modality:v.byMode,by_law:v.byLaw,worst:v.worst,filter_pass:filter,total_original_radius_squared:pair(norm),L2_decimal:Math.sqrt(Number(norm[0])/Number(norm[1])),changed_Hamilton16_nodes:cell,algorithm_cell_status:e.structure.algorithm_cell_status,partition_status:e.structure.algorithm_partition_status});
 }
 ok(input.decision.selected_restoration_label===null&&input.decision.thetaF_label===null&&input.decision.restoration_status==="NO_ACCEPTED_RESTORATION_DIRECTION","no adoption");
 return {schema:"ROOT-independent-round2-receipt-arithmetic.v1",normal:true,checks,quality_rows_checked:384,new_model_solver_VJP_calls:0,candidates:out,retained_checkpoint:"5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22",retained_pass:80,thetaF:null,cold_data_proof_scope:"Same pinned codec and assessor clean-process reconstruction; ROOT independently checked received full rational row arithmetic and norm receipt sums. No claim to independently reprove full raw gradients, VJP, Gram or candidate F32 RNE.",all_r2_candidates_rejected:true};
}
