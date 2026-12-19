
const A=load("linear_diag_Z_exact_analysis"),P=load("linear_diag_actual_precision_json"),I=load("linear_diag_input"),H=eval(load("data_hash_helpers_source"));
const checks=[];function ck(name,ok){checks.push({name,passed:ok===true});if(ok!==true)throw Error(name);}
function r([a,b]){return [BigInt(a),BigInt(b)];}
const targets=[];
for(let packet=0;packet<8;packet++){let reference=null;for(let sigma=0;sigma<3;sigma++){const rows=P.rows.filter(x=>x[1]===3*packet+sigma).sort((a,b)=>a[0]-b[0]);const expected=I.train_packets[packet].text_target;
ck("target slots "+packet+"/"+sigma,rows.length===expected.bytes+1&&rows.every((x,k)=>x[0]===k)&&rows.at(-1)[2]===256);
const bytes=rows.slice(0,-1).map(x=>x[2]);ck("target ascii "+packet+"/"+sigma,bytes.every(x=>Number.isInteger(x)&&x>=0&&x<128));ck("target SHA "+packet+"/"+sigma,H.sha256(bytes)===expected.sha256);
if(reference===null)reference=bytes;ck("targets identical three views "+packet+"/"+sigma,JSON.stringify(reference)===JSON.stringify(bytes));}
targets.push({packet,video_id:I.train_packets[packet].video_id,source_target:I.train_packets[packet].text_target,utf8_text:String.fromCharCode(...reference),target_bytes:reference});}
const summaries={};
for(const[k,v]of Object.entries(A.sets)){for(const row of v.row_statistics){const[n,d]=r(row.bias_fraction_of_norm_squared);ck(k+" bias fraction >= 9682/10000 "+row.view,n*10000n>=d*9682n);ck(k+" bias fraction <= 9955/10000 "+row.view,n*10000n<=d*9955n);}
const gram=v.gram_numerators_in_units_2pow_minus298.map(row=>row.map(BigInt));let positive=0;
for(const p of v.pairs){const dot=gram[p.i][p.j],ni=gram[p.i][p.i],nk=gram[p.j][p.j];ck(k+" cosine > 95/100 "+p.i+"/"+p.j,dot>0n&&dot*dot*10000n>9025n*ni*nk);ck(k+" cosine < 9999/10000 "+p.i+"/"+p.j,dot*dot*100000000n<99980001n*ni*nk);positive++;}
summaries[k]={pair_count:positive,exact_cosine_open_interval:["95/100","9999/10000"],exact_bias_fraction_closed_interval:["9682/10000","9955/10000"]};}
const soft=A.sets.soft,pairmap=new Map(soft.pairs.map(p=>[p.i+","+p.j,p])),positions=[];
for(let position=0;position<25;position++){const rows=P.rows.filter(x=>x[0]===position),pairs=[];for(let a=0;a<rows.length;a++)for(let b=a+1;b<rows.length;b++){const ra=rows[a],rb=rows[b];if(ra[2]===rb[2])continue;const i=Math.min(ra[1],rb[1]),j=Math.max(ra[1],rb[1]),p=pairmap.get(i+","+j),[n,d]=r(p.L1_difference);
ck("same-slot targets mutually legal "+position+"/"+i+"/"+j,(ra[2]<128||position>0&&ra[2]===256)&&(rb[2]<128||position>0&&rb[2]===256));
ck("necessary final box test passes "+position+"/"+i+"/"+j,8n*n*128n>=d);
pairs.push({i,j,targets:[ra[2],rb[2]],distance_point:p.distance_point,cosine_point:p.cosine_point,box_necessary_condition_met:true});}
positions.push({position,active_groups:rows.length,opposed_target_pairs:pairs.length,closest_opposed_pair:pairs.length?pairs.reduce((a,b)=>a.distance_point<b.distance_point?a:b):null});}
const result={schema:"hepta.linear-diagnostic.feature-coupling-data.v1",input_wrapper:A.source_wrapper,targets_recovered_only_from_saved_train_target_columns:true,targets,feature_exact_bounds:summaries,slot_conflict_shape:positions,opposed_target_pairs_total:positions.reduce((n,p)=>n+p.opposed_target_pairs,0),statement:"For two mutually legal opposite target/rival constraints, normal cosine is minus the feature cosine. This is exact geometry of saved affine features. It is not a saved step trace, and box/ball-clipped path effects are not reconstructed.",radius_lower_bound_relative_to_soft:null,pending:"raw soft parameters required; full logits/parameters still pending",checks};
store("linear_diag_Z_coupling_analysis",result);store("linear_diag_Z_coupling_analysis_raw",JSON.stringify(result,null,2)+"\n");text({check_count:checks.length,targets:targets.map(x=>({video_id:x.video_id,text:x.utf8_text})),exact_bounds:summaries,opposed_target_pairs_total:result.opposed_target_pairs_total,slot_conflict_shape:positions});
