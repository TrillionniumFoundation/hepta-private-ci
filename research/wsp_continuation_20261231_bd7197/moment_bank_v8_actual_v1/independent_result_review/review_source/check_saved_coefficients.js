function checkSavedCoefficients(pack,raw,H){
const{need,rat,error,larger,show,qeq,exact32}=H,D=64000n;let maxError=[0n,1n];
function cmp(a,b){const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;}
function midpoint(a,b){return rat(a[0]*b[1]+b[0]*a[1],2n*a[1]*b[1]);}
const out={saved_root_moment_pairs_recovered_by_algebra:0,saved_cross_law_moment_consistency_checks:0,weight_words_checked:0,weight_nearest_f32_checks:0,exact_coefficient_error_checks:0,tree_levels_checked:0,stored_tree_nodes_checked:0};
const counts=[2,6,38,1446],levels=pack.treeBank.levels;
need(levels.length===4,'tree depth');for(let h=0;h<4;h++){need(levels[h].length===counts[h],'tree bank count');for(let i=0;i<levels[h].length;i++){const n=levels[h][i];need(n.length===3,'node width');if(i<2)need(n[0]===i&&n[1]===-1&&n[2]===-1,'stopping action');else{need(h>0,'horizon zero continue');const prev=counts[h-1];need(n[0]===2&&n[1]===Math.floor((i-2)/prev)&&n[2]===(i-2)%prev,'complete deterministic tree index');}out.stored_tree_nodes_checked++;}out.tree_levels_checked++;}
need(raw.length===69408,'weight byte length');let wi=0;
for(let i=0;i<1446;i++){
const a=pack.cases[0][i],b=pack.cases[1][i],am=BigInt(a.mean_numerator),bm=BigInt(b.mean_numerator),aq=BigInt(a.second_moment_numerator),bq=BigInt(b.second_moment_numerator);
need(am%2n===0n&&aq%2n===0n,'moment inversion divisibility');
const sd=am/2n,td=bm+800n*D;need((td-sd)%2n===0n,'d inversion divisibility');
const d1=(td-sd)/2n,d0=sd-d1,sf=aq/2n,tf=bq-160000n*D+400n*td;need((tf-sf)%2n===0n,'f inversion divisibility');
const f1=(tf-sf)/2n,f0=sf-f1,ds=[d0,d1],fs=[f0,f1];
for(let z=0;z<2;z++){need(ds[z]<=0n&&ds[z]>=-103n*D,'conditional mean support');need(fs[z]>=0n&&fs[z]<=10609n*D&&fs[z]*D>=ds[z]*ds[z],'conditional second moment support');}
out.saved_root_moment_pairs_recovered_by_algebra++;
for(let li=0;li<4;li++){const law=pack.config.laws[li];let m=0n,q=0n;for(let z=0;z<2;z++){const p=BigInt(law.p[z]),r=BigInt(law.r[z]);m+=p*(r*D+ds[z]);q+=p*(r*r*D+2n*r*ds[z]+fs[z]);}need(m===BigInt(pack.cases[li][i].mean_numerator)&&q===BigInt(pack.cases[li][i].second_moment_numerator),'cross-law saved moment compatibility');out.saved_cross_law_moment_consistency_checks++;}
const expected=[rat(d0,100n*D),rat(d1,100n*D),[1n,1n],[1n,1n],[0n,1n],[0n,1n],rat(f0,10000n*D),rat(f1,10000n*D),rat(2n*d0,100n*D),rat(2n*d1,100n*D),[1n,1n],[1n,1n]];
for(const q of expected){const j=4*wi,w=(raw[j]+raw[j+1]*256+raw[j+2]*65536+raw[j+3]*16777216)>>>0,v=exact32(w);out.weight_words_checked++;
if(q[0]===0n){need(w===0,'exact positive zero coefficient');}else{const negative=(w>>>31)!==0;need((w&0x7fffffff)!==0,'unexpected rounded zero');const low=exact32(negative?w+1:w-1),high=exact32(negative?w-1:w+1);const cl=cmp(q,midpoint(low,v)),ch=cmp(q,midpoint(v,high));need((cl>0||(cl===0&&(w&1)===0))&&(ch<0||(ch===0&&(w&1)===0)),'nearest even F32 certificate');}out.weight_nearest_f32_checks++;
maxError=larger(maxError,error(v,q));out.exact_coefficient_error_checks++;wi++;}
}
need(wi===17352,'coefficient coverage');need(JSON.stringify(show(maxError))===JSON.stringify(pack.result.maximum_coefficient_error_exact),'maximum coefficient error');
out.maximum_coefficient_error_exact=show(maxError);out.pass=true;
out.method='Algebraic inversion of two already-saved joint-law moment tables and consistency across four saved laws; no dynamic-programming backup, path enumeration, dot product, or policy execution.';
out.new_head_calls=0;out.new_environment_references=0;out.new_dynamic_programming_backups=0;
return out;
}
