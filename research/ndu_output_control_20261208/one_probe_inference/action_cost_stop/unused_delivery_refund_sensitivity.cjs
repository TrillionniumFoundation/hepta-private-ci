"use strict";
/*
未用真实交付预算返还：同一四状态模型的敏感性检查
依赖原始 state_cost_stop_reference.cjs (SHA256 a100bad0…)，不改原表。
所有策略必须先走同一公共前缀，交付上限2。每个未用真实交付token公平返还
当期效用 k，所以各纯动作Q'_a=Q_a+k(2-c_a)，c_text=2,c_image=1,c_STOP=0；
独立的规划费用和旧公开观测规律不变。若真实退款会改变下一状态，应另建动态核。
对于某状态的每个继续动作，STOP占优等价于 k >= (Q_a-F)/c_a。
故所有状态最优均可STOP的最小非负费率是 max_{s,a} [(Q_a-F)/c_a]_+。
仍使用共同i0=1/4的已声明彩票；对纯动作值单调，因此逐状态占优也支配任意混合。
k=2/15时匹配image状态有并列；k更大则每状态严格，任何仍选继续动作
有正概率的控制器（包括全支持的旧actor的一次探测）严格不如始终STOP。
全局值仍是四状态原始分布的harmonic mean。本例不声称适用于实际模型。
*/
function checkRefundSensitivity(){
  const gcd=(a,b)=>b===0n?(a<0n?-a:a):gcd(b,a%b);
  const Q=(a,b=1n)=>{a=BigInt(a);b=BigInt(b);if(!b)throw Error("zero denominator");if(b<0n){a=-a;b=-b}const g=gcd(a,b);return [a/g,b/g]};
  const add=([a,b],[c,d])=>Q(a*d+b*c,b*d),sub=([a,b],[c,d])=>Q(a*d-b*c,b*d);
  const mul=([a,b],[c,d])=>Q(a*c,b*d),div=([a,b],[c,d])=>Q(a*d,b*c),cmp=(a,b)=>{const n=sub(a,b)[0];return n>0n?1:n<0n?-1:0};
  const show=([a,b])=>a+"/"+b,assert=(v,m)=>{if(!v)throw Error(m)};
  const rate=Q(1,6),N=Q(2),rows=[];let boundary=Q(0),rootRecip=Q(0),text=Q(0),image=Q(0);
  for(const x of [0,1])for(const w of [0,1]){
    const matched=x===w,F=matched?Q(9,10):Q(23,20),mass=matched?Q(3,8):Q(1,8);
    const Fprime=add(F,mul(N,rate));rootRecip=add(rootRecip,div(mass,Fprime));
    for(let a=0;a<2;a++){
      const q=a===w?Q(5,8):Q(7,8),i=a===0?Q(1,4):Q(1,2),beta=a===0?Q(1,2):Q(1,3);
      const cost=a===0?Q(2):Q(1),A=add(i,div(beta,q)),threshold=div(sub(A,F),cost);
      if(cmp(threshold,boundary)>0)boundary=threshold;
      if(a===0&&cmp(threshold,text)>0)text=threshold;if(a===1&&cmp(threshold,image)>0)image=threshold;
      const Aprime=add(A,mul(rate,sub(N,cost)));assert(cmp(Fprime,Aprime)>0,"at k=1/6 STOP must strictly dominate");
      rows.push({x,w,action:a===0?"text":"image",threshold:show(threshold),stop_minus_continue_at_1_6:show(sub(Fprime,Aprime))});
    }
  }
  assert(show(boundary)==="2/15"&&show(text)==="3/40"&&show(image)==="2/15","state/action thresholds");
  const U=div(Q(1),rootRecip);assert(show(U)==="6586/5115","global harmonic aggregation");
  return {status:"passed",source_law_sha256:"a100bad0b20d80fae2fb16291605c2f5fce04c1635e6d9eb634fe978d385acf9",
    four_states_eight_pairwise_comparisons:rows,minimum_refund_for_stop_optimal_everywhere:show(boundary),
    boundary_has_tie:true,refund_checked:"1/6",strictly_global_optimal_rule:"stop in all four observed states",
    global_harmonic_value:show(U),unspent_real_delivery_tokens_refunded_for_all_actions:true,
    native_study_or_existing_model_uses_this_new_refund_profile:false,wall_time_or_training_effects_estimated:false};
}
if(typeof module!=="undefined"){module.exports={checkRefundSensitivity};if(require.main===module)process.stdout.write(JSON.stringify(checkRefundSensitivity(),null,2)+"\n");}
