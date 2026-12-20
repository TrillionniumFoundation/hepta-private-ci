
function gcd(a,b){a=a<0n?-a:a;while(b){[a,b]=[b,a%b];}return a;}
function f(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive denominator");const g=gcd(n,d);return [n/g,d/g];}
function add(a,b){return f(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function mul(a,b){return f(a[0]*b[0],a[1]*b[1]);}
function eq(a,b){return a[0]===b[0]&&a[1]===b[1];}
function pair(a){return a.map(String);}
function stable(o){if(Array.isArray(o))return "["+o.map(stable).join(",")+"]";if(o&&typeof o==="object")return "{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+stable(o[k])).join(",")+"}";return JSON.stringify(o);}
function run(pub,raw,red,report){
const checks=[];function ck(name,v){if(!v)throw Error(name);checks.push({name,passed:true});}
ck("shapes",raw.variables.length===360&&raw.equalities.length===232&&raw.greater_equal_inequalities.length===392&&red.variables.length===200&&red.equalities.length===40&&red.greater_equal_inequalities.length===232);
for(const k of Object.keys(pub))if(k!=="schema"&&k!=="equalities")ck("raw preserves public "+k,stable(raw[k])===stable(pub[k]));
ck("raw public prefix",stable(raw.equalities.slice(0,112))===stable(pub.equalities));
const expected=[];for(let c=0;c<8;c++)for(let a=1;a<4;a++)for(let b=0;b<5;b++)expected.push({kind:"feature_alias",rhs:["0","1"],terms:[[45*c+5*(1+2*a)+b,"-1","1"],[45*c+5*(2+2*a)+b,"1","1"]]});
ck("exact extra120",stable(expected)===stable(raw.equalities.slice(112)));
const lift=[];for(let j=0;j<360;j++){const c=Math.floor(j/45),h=Math.floor(j%45/5),b=j%5;lift.push([25*c+(h?5*(1+Math.floor((h-1)/2)):0)+b,f(1,h?2:1)]);}
ck("lift360",red.original_to_reduced_lift.every((r,j)=>r[0]===j&&r[1]===lift[j][0]&&eq(f(r[2],r[3]),lift[j][1])));
function terms(rr){const map=new Map;for(const[j,n,d]of rr){const [k,s]=lift[j];map.set(k,add(map.get(k)||f(0),mul(f(n,d),s)));}return [...map.entries()].filter(x=>x[1][0]!==0n).sort((a,b)=>a[0]-b[0]).map(([j,v])=>[j,...pair(v)]);}
function scaleTerms(rr,s){return rr.map(([j,n,d])=>[j,...pair(mul(f(n,d),s))]);}
const rflows=red.equalities;
for(let i=0;i<raw.equalities.length;i++){const row=raw.equalities[i],ts=terms(row.terms);if(row.kind!=="flow"){ck("alias lift zero "+i,ts.length===0&&eq(f(...row.rhs),f(0)));continue;}
 const one=row.terms.find(r=>r[1]==="1"&&r[2]==="1")[0],c=Math.floor(one/45),h=Math.floor(one%45/5),rh=c*5+(h?1+Math.floor((h-1)/2):0),s=f(1,h?2:1);
 ck("flow lift "+i,stable(ts)===stable(scaleTerms(rflows[rh].terms,s))&&eq(f(...row.rhs),mul(f(...rflows[rh].rhs),s)));
}
const rquality=red.greater_equal_inequalities.filter(r=>r.kind==="quality");
const rmass=red.greater_equal_inequalities.filter(r=>r.kind==="minmass");
for(let i=0;i<raw.greater_equal_inequalities.length;i++){const row=raw.greater_equal_inequalities[i],ts=terms(row.terms);if(row.kind==="quality"){const rr=rquality.find(r=>r.context===row.context&&r.modality===row.modality);ck("quality lift "+i,stable(ts)===stable(rr.terms)&&stable(row.rhs)===stable(rr.rhs));}
else{const j=row.terms.find(r=>r[1]==="1"&&r[2]==="1")[0],[k,s]=lift[j],rr=rmass[k];ck("mass lift "+i,stable(ts)===stable(scaleTerms(rr.terms,s))&&eq(f(...row.rhs),mul(f(...rr.rhs),s)));}}
for(let j=0;j<360;j++){const[k,s]=lift[j];ck("baseline lift "+j,eq(f(...raw.baseline_occupancy[j]),mul(s,f(...red.baseline_occupancy[k]))));}
const objs=Array.from({length:200},()=>[]);
for(let j=0;j<360;j++){const[k,s]=lift[j];for(const[l,n,d]of raw.objective_terms_by_variable[j])objs[k].push([l,...pair(mul(f(n,d),s))]);}
for(let j=0;j<200;j++)ck("objective lift "+j,stable(objs[j])===stable(red.objective_terms_by_variable[j]));
for(let i=0;i<584;i++){const a=raw.leaves[i],b=red.leaves[i],[k,s]=lift[a.variable],expect={...a,variable:k,chance:pair(mul(f(...a.chance),s))};ck("leaf exact "+i,stable(expect)===stable(b));}
ck("author checks retained",report.check_count===3847&&report.checks.length===3847&&report.checks.every(x=>x.passed===true)&&report.all_passed===true);
ck("feature groups exact40",report.features.length===40&&new Set(report.features.map(x=>x.input_f32_hex)).size===40&&report.features.every(x=>x.input_f32_hex.length===176));
ck("public64,72occurrences",report.public_groups.length===64&&report.nodes.length===72&&report.features.reduce((s,x)=>s+x.occurrences.length,0)===72);
return {schema:"hepta.fixed677d.feature.root-algebra-review.v1",scope:"Pure integer sparse-matrix lifting and saved report checks; independent of author reader; no exp/log/model/solver execution",all_passed:true,check_count:checks.length,checks};
}
return run;
