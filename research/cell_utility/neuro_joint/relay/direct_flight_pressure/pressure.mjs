// Standalone, zero dependencies. Run node pressure.mjs and compare stdout with results.json.
function compute(){
  const check = (ok,label)=>{if(!ok) throw Error(label)}
  const peers = 7, value = 1000, grant = 18, query = 14, field = 10
  const pop = v => (v&1)+((v>>1)&1)
  // Public A and B are a known compatible pair. The only uncertainty is presence.
  function truth(own,reports){
    if(own===3) return 0
    if(reports.some(x=>(own|x)===3)) return 1
    return reports.reduce((x,y)=>x|y,own)===3?2:-1
  }
  function trace(mask,own,stop,bytes){
    let requests=0, pieces=0, evidence=[], suppliers=truth(own,[])
    for(let i=0;i<peers && suppliers!==0;i++){
      let reply = (mask>>(2*i))&3
      evidence.push(reply)
      ++requests
      pieces += pop(reply)
      suppliers = truth(own,evidence)
      if(stop && suppliers>0) break
    }
    const fee = requests*query + pieces*bytes + grant*Math.max(0,suppliers)
    return [suppliers,requests,fee]
  }
  const worlds=[]
  for(let own=0;own<4;own++){
    const stats=[]
    for(const stop of [false,true]) for(const bytes of [10,0]){
      let worst=0,missing=0,positive=0,changed=0,orders=0,asked=0,sum=0
      for(let mask=0;mask<4**peers;mask++){
        const a=Array.from({length:peers},(_,i)=>(mask>>(2*i))&3)
        const no=truth(own,a)
        const [s,q,cost]=trace(mask,own,stop,bytes)
        check((s>=0)===(no>=0) && s>=no,'correct decision')
        if(s>no) ++changed
        if(s>0) ++orders
        if(s<0){
          check(q===peers,'negative verdict needs full evidence')
          missing=Math.max(missing,cost)
        } else positive=Math.max(positive,cost)
        asked += q
        sum += cost
        worst=Math.max(worst,cost)
      }
      stats.push({stop,bytes,worst,missing,positive,changed,orders,asked,sum})
    }
    worlds.push({own,cases:4**peers,stats})
  }
  // Distinguish one-round status reports against all possible other statuses.
  const types=[]
  for(let own=0;own<4;own++){
    const codes = [0,1,2,3].map(x=>[0,1,2,3].map(y=>Number((own|x|y)===3)).join(''))
    const size=new Set(codes).size
    types.push({own,size,bits:Math.ceil(Math.log2(size))})
  }
  check(types.map(x=>x.size).join()==='4,2,2,1','minimal status')
  check(worlds[0].stats[1].worst===134 && worlds[0].stats[2].worst===204,'worst')
  // The measured aggregates are reused as inputs, not generated from the synthetic worlds.
  const inputs=[
    {role:'original',requests:119294,hit:28,mustPair:3,oracleBytes:2552,sellers:31,
     transmissions:14270,gateSales:11,halfSales:16,gateCost:1546,otherCost:2016},
    {role:'exchanged',requests:149506,hit:14,mustPair:0,oracleBytes:1438,sellers:14,
     transmissions:14434,gateSales:13,halfSales:14,gateCost:2888,otherCost:3332}
  ]
  function floor(x){
    let attempts=x.requests/peers, misses=attempts-x.hit
    check(Number.isInteger(attempts) && x.sellers===x.hit+x.mustPair,'full inquiry direction')
    let remaining=value*x.hit-x.oracleBytes
    let extra=query*(peers*x.hit-x.sellers)
    let voucher=Math.floor((remaining-extra-1)/(peers*query))
    let early=Math.floor((remaining-1)/(peers*query))
    let first=Math.floor((remaining-1)/query)
    for(const [n,fee,room] of [[voucher,98,remaining-extra],[early,98,remaining],[first,14,remaining]]){
      check(n*fee<room && (n+1)*fee>=room,'strict profit')
    }
    const incremental=value*(x.halfSales-x.gateSales)+x.gateCost-x.otherCost
    const compression=[1,3,8,11].map(bytes=>({
      bytes,affordable:Math.max(0,Math.floor((incremental-1)/bytes)),
      excess:x.transmissions*bytes-incremental
    }))
    return {attempts,misses,remaining,extra,fullNegatives:voucher,
      earlyNegatives:early,anyNegatives:first,mustExclude:misses-voucher,
      numerator:incremental,denominator:x.transmissions,compression}
  }
  const floors=inputs.map(floor)
  check(floors[0].fullNegatives===236 && floors[1].fullNegatives===116,'observed bound')

  // Synthetic exchangeable prior. Frequencies for absent, decoy, complete, true pair.
  // Scale expected payoff by 42 times number of opportunities.
  function dynamic([e,d,g,p],fee,bytes){
    const q=query+3*fee, s=grant+5*fee
    let options=[],best=0,k=0,chosen=[]
    let running=0,bestResponse=[]
    for(let i=1;i<=peers;i++){
      const survivors=42*e+(d+g)*6*(8-i)+p*(8-i)*(7-i)
      // Charge this contact to every branch that survives i-1 empty responses.
      running -= survivors*q
      running += 6*g*(value-2*bytes-s) - (6*d+2*p*(7-i))*bytes
      let after=0,depth=0,opt=0
      for(let m=1;m<=7-i;m++){
        // First lone half came from this position. Search m further empty peers at most.
        after += 2*p*(value-bytes-2*s) - q*(6*d+2*p*(8-i-m))
        if(after>opt){opt=after;depth=m}
      }
      running += opt
      bestResponse.push(depth)
      options.push(running)
      if(running>best){best=running;k=i;chosen=bestResponse.slice()}
    }
    return {den:42*(e+d+g+p),best,k,chosen,options}
  }
  // Independent enumeration of 1+7+42+210+840+2520+5040+5040 plans.
  // For each k choose a further budget after the first singleton at position i in 1..k.
  // There is no value in more contacts once the support is confirmed.
  function exhaustive([e,d,g,p],fee,bytes){
    const q=query+3*fee,s=grant+5*fee
    let strategies=0,options=[],best=0
    for(let k=0;k<=7;k++){
      let base= -42*e*k*q
      let outcomes=[]
      for(let i=1;i<=7;i++){
        base+=6*g*(i<=k? value-i*q-2*bytes-s : -k*q)
        if(i>k){
          base-=6*d*k*q+2*p*(7-i)*k*q
          continue
        }
        const row=[]
        for(let limit=i;limit<=7;limit++){
          let cash=-6*d*(limit*q+bytes)
          for(let j=i+1;j<=7;j++){
            cash+=2*p*(j<=limit?value-j*q-2*bytes-2*s : -limit*q-bytes)
          }
          row.push(cash)
        }
        outcomes.push(row)
      }
      let max=-Infinity
      function visit(index,val){
        if(index===k){++strategies; max=Math.max(max,val);return}
        for(let item of outcomes[index]) visit(index+1,val+item)
      }
      visit(0,base)
      if(k) options.push(max)
      best=Math.max(best,max)
    }
    check(strategies===13700,'policy count')
    return {best,strategies,options}
  }
  const priors=[[1,0,0,0],[0,0,1,0],[0,0,0,1],[0,1,0,0],[4,1,1,1],[0,20,0,1]]
  for(let i=0;i<2;i++){
    const [a,b]=[inputs[i],floors[i]]
    for(const decoys of [0,b.misses]) priors.push([b.misses-decoys,decoys,a.hit-a.mustPair,a.mustPair])
  }
  const policies=[]
  for(const mix of priors)for(const fee of [0,8,32])for(const bytes of [0,10]){
    let dp=dynamic(mix,fee,bytes),brute=exhaustive(mix,fee,bytes)
    check(brute.best===dp.best && brute.options.join()===dp.options.join(),'exact optimization')
    policies.push({mix,fee,bytes,...dp})
  }
  // For the two observed hit mixtures compute the exact required positive rate.
  // No decoy worlds here. Equality gives indifference to not using the service.
  const frontiers=[]
  for(const {hit,mustPair} of inputs){
    for(const fee of [0,8,32])for(const bytes of [0,10]){
      const pos=dynamic([0,0,hit-mustPair,mustPair],fee,bytes)
      const neg=dynamic([hit,0,0,0],fee,bytes)
      let k=0,num=1,den=1
      for(let i=0;i<peers;i++){
        if(pos.options[i]<=0) continue
        let a= -neg.options[i],b=pos.options[i]+a
        if(a*den < b*num){k=i+1;num=a;den=b}
      }
      check(k>0,'some viable positive scenario')
      const gcd=(x,y)=>y===0?x:gcd(y,x%y)
      const f=gcd(num,den)
      frontiers.push({hit,mustPair,fee,bytes,k,num:num/f,den:den/f})
    }
  }
  return {peers,inputs,types,worlds,floors,policies,frontiers,
          strategiesPerPrior:13700,globalChecks:policies.length*13700}
}

console.log(JSON.stringify(compute()))
