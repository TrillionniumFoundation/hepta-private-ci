function aggregate(input){
function need(v,m){if(!v)throw Error(m)}
function gcd(a,b){a=a<0n?-a:a;while(b){[a,b]=[b,a%b]}return a}
function frac(n,d){if(d<0n){n=-n;d=-d}const g=gcd(n,d);return[n/g,d/g]}
function plus(a,b){return frac(a[0]*b[1]+b[0]*a[1],a[1]*b[1])}
function record(a){return{numerator:String(a[0]),denominator:String(a[1])}}
const rows=input.raw.supported_rows,c=input.cert;need(rows.length===99&&c.positive_weights.length===99&&c.positive_indices.length===99,"99");
const sign=a=>a===4?-1:a===5?1:0,states=new Map();let withTerminal=0,total=[0n,1n];
for(let i=0;i<99;i++){
 const r=rows[i],p=c.positive_weights[i],w=frac(BigInt(p.numerator),BigInt(p.denominator));
 need(w[0]>0n&&r.comparison_index===c.positive_indices[i],"positive index");
 need(r.winner!==r.competitor&&[r.winner,r.competitor].some(a=>a>=1&&a<=3),"Q row");
 const k=sign(r.winner)-sign(r.competitor);need(Math.abs(k)<=1,"terminal sign");
 if(k)withTerminal++;
 const v=states.get(r.state_position)||{state_position:r.state_position,world_index:r.world_index,local_state:r.local_state,domain:r.domain,kappa:[0n,1n],comparisons:[]};
 need(v.world_index===r.world_index&&v.local_state===r.local_state&&v.domain===r.domain,"state");
 v.kappa=plus(v.kappa,[BigInt(k)*w[0],w[1]]);v.comparisons.push({...r,lambda:p,terminal_coefficient:k});states.set(r.state_position,v);total=plus(total,w);
}
need(states.size===98,"98 states");
let tv=[0n,1n];const out=[...states.values()].sort((a,b)=>a.state_position-b.state_position).map(s=>{tv=plus(tv,[s.kappa[0]<0n?-s.kappa[0]:s.kappa[0],s.kappa[1]]);return{...s,terminal_cancels:s.kappa[0]===0n,kappa:record(s.kappa)}});
return{supported_comparisons:99,supported_states:98,comparisons_with_terminal:withTerminal,comparisons_without_terminal:99-withTerminal,states_with_nonzero_terminal_coefficient:out.filter(s=>!s.terminal_cancels).length,sum_abs_state_terminal_coefficient:record(tv),sum_positive_weights:record(total),all_state_coefficients:out,lambda_reselected:false,new_H_head_terminal_LP_weights:0,actual_terminal_antisymmetry_verified:false,witness_transfer_claimed:false};
}

const fs = require('node:fs');
const crypto = require('node:crypto');
if (process.argv.length !== 5) throw new Error('Usage: node run_aggregation.cjs raw-result.json original-weights.json output.json');
function pinned(path, sha) { const raw = fs.readFileSync(path); if (crypto.createHash('sha256').update(raw).digest('hex') !== sha) throw new Error('original input SHA mismatch'); return JSON.parse(raw); }
const input = {raw: pinned(process.argv[2], '961b1a96f2e6a5322b3c4b7953cd7a077b17c673aad9efbc1c8d95fb84ecd4c6'), cert: pinned(process.argv[3], '1d70a5171744719a614e1f23469e129dd942fbcf15e87e5b9fdb08e9512f9de7')};
const result=aggregate(input); fs.writeFileSync(process.argv[4],JSON.stringify(result,null,2)+'\n',{flag:'wx',mode:0o600});
