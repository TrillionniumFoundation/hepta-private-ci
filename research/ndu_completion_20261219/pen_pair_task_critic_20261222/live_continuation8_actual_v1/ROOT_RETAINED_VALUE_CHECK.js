const verifyLive8RetainedValues = function(request,rows,rawLines,record,codec){
 const need=(ok,why)=>{if(!ok)throw Error(why);},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const add=(a,b)=>a.map((v,j)=>v+b[j]),sub=(a,b)=>a.map((v,j)=>v-b[j]);
 const zeros=Array(15).fill(0),emit=[0,0,0,0,0,0,0,0,0,480,24,0,0,0,0],limit=[24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152];
 const tags=["LL","LR","RL","RR"],ends=[[8,4],[6,6],[6,6],[4,8]],teacher=request.teacher_rows.map(codec.parse);
 need(rows.length===129&&rawLines.length===129&&request.inputs.length===2&&teacher.length===4,"complete fixed streams");
 need(eq(request.fit_pair_indices,[0,1])&&!Object.keys(request).some(k=>/label/i.test(k)),"inference request");
 for(let k=0;k<4;k++){need(codec.sha(codec.enc(request.teacher_rows[k]))===request.teacher_row_sha256[k],"original teacher row hash");need(teacher[k].receipt.done&&teacher[k].receipt.first_error===null&&eq(teacher[k].receipt.completed.map(x=>x.stop),[4,6,8]),"original paid teacher");}
 const groups=new Map(),pins=new Map(record.live.comparison.snapshots.map(s=>[s.pair+":"+s.route+":"+s.index,s.pin]));
 let snapshots=0,conservation=0,privateConservation=0,refines=0,emits=0,paused=0,teacherComparisons=0,teacherWords=0,paidLogitWords=0;
 for(let n=0;n<rows.length;n++){const row=rows[n];if(row.schema!=="hepta.pen-continuation.snapshot.v1")continue;snapshots++;const key=row.pair+":"+row.route;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(row);const p=pins.get(key+":"+row.index),b=codec.enc(rawLines[n]);need(p&&p.bytes===b.length&&p.sha256===codec.sha(b),"snapshot raw pin "+key+":"+row.index);}
 need(snapshots===120&&groups.size===8,"120 snapshots");
 const routes=[],totals=zeros.slice();
 for(let pair=0;pair<2;pair++)for(let route=0;route<4;route++){
  const g=groups.get(pair+":"+route),base=g[0].view,privateLimits=base.children.map(ch=>add(ch.used,ch.remaining));
  const actions=[null,...Array.from({length:8},(_,i)=>"Refine("+(i%2)+")"),...tags[route].split("").flatMap(x=>["Refine("+(x==="L"?0:1)+")","Refine("+(x==="L"?0:1)+")"]),"Emit(0)","Emit(1)"];
  need(g.length===15&&eq(base.limit,limit),"fixed shared budget");
  for(let i=0;i<15;i++){
   const row=g[i],v=row.view;need(row.index===i&&row.route_name===tags[route]&&row.action===actions[i],"exact route");
   need(eq(v.limit,limit)&&eq(v.held,zeros)&&eq(add(add(v.used,v.remaining),v.held),v.limit),"shared conservation");conservation+=15;
   need(eq(add(v.children[0].used,v.children[1].used),v.used),"shared debit equals children");
   need(v.last_error===null&&v.children.every(z=>z.last_error===null&&z.state.active_cell===null),"complete boundary");
   need(eq(v.admitted_actions.slice(0,i),actions.slice(1,i+1))&&v.admitted_actions.slice(i).every(x=>x===null),"full action prefix");
   need(v.control.attempts===i&&v.control.admitted===i&&v.control.settled===i&&v.control.child_begins===2&&v.control.child_refines===Math.min(i,12)&&v.control.child_emits===Math.max(i-12,0),"no controller replay");
   need(v.paid_mask===(i<13?0:i===13?1:3)&&v.mode===(i===14?"Complete":"Ready"),"paid once");
   for(let child=0;child<2;child++){
    const ch=v.children[child],k=ch.state.completed_points;
    need(eq(add(ch.used,ch.remaining),privateLimits[child])&&eq(ch.state.raw_points,request.inputs[pair][child]),"private cap and input");privateConservation+=15;
    for(const name of ["voltage","filtered","sum","last"])need(ch.state[name].length===24&&ch.state[name].every(x=>Number.isInteger(x)&&x>=0&&x<=4294967295),"full F32 words");
    const t=teacher[2*pair+child].receipt.completed.find(x=>x.stop===k);
    if(t){
     const tv=t.final_view;for(const name of ["voltage","filtered","sum","last"]){need(eq(ch.state[name],tv.state[name]),"teacher state words");teacherWords+=24;}
     need(ch.decay_word===tv.decay_word&&ch.model_delta_word===tv.model_delta_word&&ch.spike_count===tv.spike_count,"teacher scalar words");
     if(ch.state.mode==="Ready")need(eq(add(ch.used,emit),tv.used)&&eq(ch.remaining,add(tv.remaining,emit))&&ch.attempted_logits===null,"Emit remains unpaid");
     else{need(ch.state.mode==="Emitted"&&eq(ch.used,tv.used)&&eq(ch.remaining,tv.remaining)&&eq(ch.attempted_logits,t.logits)&&eq(v.output_words[child],t.logits),"paid output equality");paidLogitWords+=10;}
     teacherComparisons++;
    }
   }
   if(i){
    const prev=g[i-1].view,a=actions[i],child=Number(a.match(/\((\d)\)/)[1]),other=1-child,delta=sub(v.used,prev.used);
    need(eq(v.children[other],prev.children[other]),"untouched child full state");paused++;
    if(a.startsWith("Refine")){
     const k=v.children[child].spike_count-prev.children[child].spike_count;
     need(Number.isInteger(k)&&k>=0&&k<=24&&eq(delta,[2,0,24,48,48,24,k,k,k,0,0,24,24,1,96]),"exact point cost");
     need(v.children[child].state.completed_points===prev.children[child].state.completed_points+1&&v.children[child].state.mode==="Ready","one point");refines++;
    }else{
     need(eq(delta,emit),"one Emit cost");for(const name of ["voltage","filtered","sum","last"])need(eq(v.children[child].state[name],prev.children[child].state[name]),"Emit forward words");
     need(v.children[child].state.completed_points===prev.children[child].state.completed_points&&v.children[child].state.mode==="Emitted","closed paid session");emits++;
    }
   }
  }
  const last=g[14].view;need(eq(last.children.map(x=>x.state.completed_points),ends[route]),"terminal stop");last.used.forEach((v,j)=>totals[j]+=v);
  routes.push({pair,route:tags[route],snapshots:15,terminal_points:ends[route],paid_mask:last.paid_mask,known_used:last.used});
 }
 let commutationChildren=0;for(let pair=0;pair<2;pair++)for(const i of [12,14]){const lr=groups.get(pair+":1")[i].view,rl=groups.get(pair+":2")[i].view;need(!eq(lr.admitted_actions,rl.admitted_actions),"different histories");need(eq(lr.children,rl.children)&&eq(lr.used,rl.used)&&eq(lr.remaining,rl.remaining)&&eq(lr.output_words,rl.output_words),"child-state commutation");commutationChildren+=2;}
 const batch=rows[128];need(eq(batch,record.live.comparison.batch)&&eq(totals,batch.known_used)&&refines===96&&emits===16&&batch.model_load_calls===1,"finite actual totals");
 return{schema:"hepta.root.live8-retained-value-review.v1",accepted:true,snapshots,shared_resource_coordinates:conservation,private_resource_coordinates:privateConservation,observed_refines:refines,observed_paid_emits:emits,untouched_child_full_views:paused,teacher_comparisons:teacherComparisons,teacher_state_word_comparisons:teacherWords,paid_logit_word_comparisons:paidLogitWords,commutation_child_views:commutationChildren,routes,known_used:totals,full_histories_retained:true,model_replays:0,scope:"Independent checks over original retained live/teacher bytes; no new forward or training. Child commutation does not identify all filtrations or utilities.",new_quality_gain:null,physical_price:null};
};
