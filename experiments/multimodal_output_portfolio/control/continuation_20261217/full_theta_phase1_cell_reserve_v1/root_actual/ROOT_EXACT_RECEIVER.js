function verifyR3(data) {
 let checks=0;function need(ok,label){checks++;if(!ok)throw Error(label);}
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
 const R=(n,d=1n)=>{const g=gcd(n,d);return[n/g,d/g];};
 function rat(x){need(Array.isArray(x)&&x.length===2&&x.every(z=>typeof z==="string"&&/^-?[0-9]+$/.test(z)),"rational encoding");let n=BigInt(x[0]),d=BigInt(x[1]);need(d>0n,"positive denominator");return R(n,d);}
 const add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>R(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;};
 const pair=x=>x.map(String),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const zero=R(0n),anchor=data.decision.anchor_residual.map(rat),hb=mul(anchor[0],R(15n,16n)),sb=sub(anchor[1],mul(anchor[0],R(1n,16n)));
 need(cmp(hb,rat(data.decision.filter_H_bound))===0&&cmp(sb,rat(data.decision.filter_S_bound))===0,"unchanged filter bounds");
 need(eq(data.decision.filter_fraction,["1","16"]),"unchanged filter fraction");
 const summaries=[],eligible=[];
 function rawLaw(hex){
  need(typeof hex==="string"&&/^[0-9a-f]{40}$/.test(hex),"five F32 words");
  const bytes=hex.match(/../g).map(x=>parseInt(x,16)),units=[];
  for(let i=0;i<5;i++){const k=4*i,b=(bytes[k]|bytes[k+1]<<8|bytes[k+2]<<16|bytes[k+3]<<24)>>>0,e=(b>>>23)&255,f=b&8388607;
   need((b>>>31)===0&&e<255&&(e!==0||f!==0),"positive finite F32");units.push(e===0?BigInt(f):BigInt(8388608+f)<<BigInt(e-1));}
  const total=units.reduce((a,b)=>a+b,0n),floors=units.map(v=>11n*v/total),remainders=units.map((v,i)=>11n*v-floors[i]*total);
  const leftover=11-Number(floors.reduce((a,b)=>a+b,0n));need(leftover>=0&&leftover<5,"Hamilton leftover");
  const order=[0,1,2,3,4].sort((i,j)=>remainders[i]===remainders[j]?i-j:remainders[i]>remainders[j]?-1:1),winners=order.slice(0,leftover),counts=floors.map((v,i)=>1+Number(v)+(winners.includes(i)?1:0));
  need(counts.reduce((a,b)=>a+b,0)===16,"all16 units");return{units,total,floors,leftover,order,winners,counts};
 }
 for(let order=0;order<data.labels.length;order++){
  const label=data.labels[order],e=data.endpoints[label],cells=data.cells[label],q=e.quality;
  need(q.rows.length===96&&q.all_laws_available,"complete96");
  let H=zero,S=zero,passed=0,nonreg=0;const seen=new Set(),bylaw={},failed=[];
  for(const row of q.rows){
   const key=[row.law,row.context,row.modality].join("/");need(!seen.has(key),"distinct quality key");seen.add(key);
   need(data.laws.includes(row.law)&&Number.isInteger(row.context)&&row.context>=0&&row.context<8&&Number.isInteger(row.modality)&&row.modality>=0&&row.modality<4&&row.available,"original index menu");
   const k=rat(data.floors.floors[row.context][row.modality]),quality=rat(row.quality),margin=sub(quality,k),def=cmp(margin,zero)<0?R(-margin[0],margin[1]):zero;
   need(cmp(k,rat(row.kappa))===0&&cmp(k,rat(row.target))===0,"original kappa unchanged");
   need(cmp(margin,rat(row.kappa_margin))===0&&cmp(margin,rat(row.target_margin))===0&&cmp(def,rat(row.deficit))===0,"exact deficit");
   const pass=cmp(margin,zero)>=0;need(pass===row.original_kappa_pass,"exact quality boolean");passed+=pass?1:0;bylaw[row.law]=(bylaw[row.law]||0)+(pass?1:0);
   const nrm=sub(quality,rat(row.q0));need(cmp(nrm,rat(row.baseline_nonregression_margin))===0&&(cmp(nrm,zero)>=0)===row.baseline_nonregression_pass,"diagnostic baseline");nonreg+=cmp(nrm,zero)>=0?1:0;
   if(cmp(def,H)>0)H=def;S=add(S,def);if(!pass)failed.push({law:row.law,context:row.context,modality:row.modality,deficit:pair(def)});
  }
  need(cmp(H,rat(q.max_deficit))===0&&cmp(S,rat(q.sum_deficit))===0,"exact H and S");
  need((passed===96)===q.all96_original_kappa_pass&&(nonreg===96)===q.all96_baseline_nonregression_pass,"whole quality flags");
  let countsChanged=0,cellFailures=0,integerRows=0;const cn=new Set();
  need(cells.nodes.length===72&&cells.all_nodes_available,"complete72cells");
  for(const n of cells.nodes){
   const key=n.context+"/"+n.node;need(!cn.has(key)&&Number.isInteger(n.context)&&n.context>=0&&n.context<8&&Number.isInteger(n.node)&&n.node>=0&&n.node<9&&n.available,"cell index");cn.add(key);
   const a=rawLaw(n.anchor_raw_f32_hex),b=rawLaw(n.candidate_raw_f32_hex),cert=n.certificate;
   for(const [state,saved]of [[a,cert.reference],[b,cert.candidate]]){need(eq(state.counts,saved.counts)&&eq(state.floors.map(Number),saved.floors)&&state.leftover===saved.leftover&&eq(state.order,saved.order)&&eq(state.winners,saved.winners),"reconstructed exact Hamilton law");}
   const rows=[];
   for(let i=0;i<5;i++){rows.push({name:"floor_lower_"+i,v:11n*b.units[i]-a.floors[i]*b.total,m:0n});rows.push({name:"floor_upper_"+i,v:(a.floors[i]+1n)*b.total-11n*b.units[i],m:1n});}
   for(const i of a.winners)for(let j=0;j<5;j++)if(!a.winners.includes(j))rows.push({name:"winner_loser_"+i+"_"+j,v:11n*(b.units[i]-b.units[j])-(a.floors[i]-a.floors[j])*b.total,m:i>j?1n:0n});
   need(cert.rows.length===rows.length,"complete cell rows");let cellPass=true;
   for(const row of rows){const saved=cert.rows.find(x=>x.name===row.name);need(saved&&BigInt(saved.value_integer)===row.v&&BigInt(saved.minimum_integer)===row.m&&saved.passed===(row.v>=row.m),"exact integer cell relation");cellPass=cellPass&&row.v>=row.m;integerRows++;}
   const same=eq(a.counts,b.counts);need(same===n.counts_equal&&same===cert.counts_equal&&cellPass===n.exact_cell_pass&&cellPass===cert.exact_cell_pass,"cell status");countsChanged+=same?0:1;cellFailures+=cellPass?0:1;
  }
  need(cells.same_counts===(countsChanged===0)&&cells.all_exact_cells_pass===(cellFailures===0),"whole cell flags");
  const valid=e.comparison.complete_candidate&&e.comparison.domain_valid_candidate&&e.structure.contexts.every(c=>c.all73_actual_text_qualities_one&&c.all19_actual_text_bytes_equal&&c.all_five_actions)&&e.edit.actual_L2_at_most_one_eighth&&e.edit.protected_parameter_blocks_byte_identical;
  const filter=cmp(H,anchor[0])<=0&&(cmp(H,hb)<=0||cmp(S,sb)<=0),row=data.decision.candidates.find(c=>c.label===label);
  need(row&&row.eligible_actual_restoration_point===(valid&&filter)&&row.fixed_exact_filter_pass===filter&&row.new_PhaseI_common_original_kappa_gate_pass===(valid&&passed===96),"exact original selection flags");
  if(valid&&filter)eligible.push({label,H,S,norm:BigInt(e.edit.squared_edit_units_2pow_minus298),order});
  summaries.push({label,passed,total:96,passed_by_law:bylaw,H:pair(H),S:pair(S),actual_valid:valid,filter_pass:filter,changed_Hamilton_counts:countsChanged,failed_cells:cellFailures,integer_cell_rows:integerRows,failed_quality_rows:failed});
 }
 eligible.sort((a,b)=>cmp(a.H,b.H)||cmp(a.S,b.S)||(a.norm<b.norm?-1:a.norm>b.norm?1:0)||a.order-b.order);
 need(eq(eligible.map(x=>x.label),data.decision.eligible_labels),"eligible exact order");
 const selected=eligible[0]?.label||null;need(selected===data.decision.selected_restoration_label,"selected label");
 need(data.cold.all24_complete_archives_byte_identical&&data.cold.all3_entire_endpoint_records_byte_identical&&data.cold.all3_entire_rational_assessments_byte_identical&&data.cold.all3_actual_F32_cell_reports_byte_identical&&data.cold.available_quality_positions===288&&data.cold.actual_cell_node_positions===216,"independent cold complete");
 return{schema:"ROOT-R3-independent-exact-quality-and-F32-cell-receiver-v1",checks,quality_positions:288,cell_node_positions:216,raw_F32_words_rederived:2160,integer_cell_rows:summaries.reduce((a,x)=>a+x.integer_cell_rows,0),summaries,selected_restoration_label:selected,restoration_status:data.decision.restoration_status,thetaF_label:null,all96_common_feasible:false,receiver_does_not_execute_model_or_gradient:true,large_saved_JSON_numeric_units_not_used:true,actual_F32_hex_and_integer_strings_used:true,original_theta0_radius_unchanged:true};
}
