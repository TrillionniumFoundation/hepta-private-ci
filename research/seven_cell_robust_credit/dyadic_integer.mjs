// Pass the three raw, unmodified training members of the T7 archive as named strings.
// Supply the independently recomputed dyadic_stop.json object as the second argument.
// Standalone integer verifier. Uses raw world coefficients, not the three-atom constructor.
export function verify(raw,report) {
  function check(x,what="dyadic reference"){
    if(!x) throw Error(what)
  }
  const train=JSON.parse(raw["TRAINING_INPUTS.json"]).worlds
  const fits=JSON.parse(raw["FIT_RESULTS.json"])
  const curves=raw["CANDIDATE_CURVES.jsonl"].trimEnd().split("\n").map(row=>JSON.parse(row))
  const arm="monotone_backtracking",S=1n<<32n,L=3865470566n,Q=10n**18n
  const bits=208n,W=1n<<bits
  const max=(x,y)=>x>y?x:y,min=(x,y)=>x<y?x:y
  const unit=x=>[x,x],add=([x,y],[p,q])=>[x+p,y+q]
  const neg=([x,y])=>[-y,-x],sub=(a,b)=>add(a,neg(b))
  const div=([x,y],n)=>[x/n-(x%n<0n?1n:0n),y/n+(y%n>0n?1n:0n)]
  function mul([x,y],[p,q]) {
    const v=[x*p,x*q,y*p,y*q]
    return [v.reduce(min)>>bits,-((-v.reduce(max))>>bits)]
  }
  function square([x,y]){
    let lo=x<=0n&&y>=0n?0n:min(x*x,y*y)
    return [lo>>bits,-((-max(x*x,y*y))>>bits)]
  }
  function f(n){
    const h=BigInt(n*(2**Number(bits)))
    check(Number(h)/(2**Number(bits))===n)
    return unit(h)
  }
  function input(world) {
    check(world.beta===0.6 && [-0.125,-0.15].includes(world.gamma))
    check(JSON.stringify(world.initial)==="[0.5,0.5]")
    check(JSON.stringify(world.transition)==="[[[0.75,0.25],[0.25,0.75]],[[0.75,0.25],[0.25,0.75]]]")
    check(JSON.stringify(world.reward[0])===JSON.stringify(world.reward[1]))
    const [p,q]=world.reward[0].map(f),[a,b]=world.terminal.map(f)
    return [f(world.beta),f(world.gamma),div(add(p,q),2n),div(sub(q,p),2n),
            div(add(a,b),2n),div(sub(b,a),4n)]
  }
  function engine(rows) {
    check(rows.length===12)
    const inputs=rows.map(input)
    return function evaluate(x,radius=0n,slope=true) {
      const t=[(x-radius)*(W/S),(x+radius)*(W/S)]
      check(t[0]>=-L*(W/S)&&t[1]<=L*(W/S))
      let value=unit(0n),gradient=unit(0n),second=unit(0n)
      for(const [beta,g,c0,dc,y0,dy] of inputs) {
        const c=add(c0,mul(t,dc)),twog=add(g,g)
        let y=add(y0,mul(t,dy)),z=dy,d=unit(0n)
        for(let i=0;i<10;i++){
          if(slope){
            let k=add(beta,mul(twog,y))
            check(k[0]>0n)
            d=add(mul(k,d),mul(twog,square(z)))
            z=add(dc,mul(k,z))
          }
          y=add(c,mul(y,add(beta,mul(g,y))))
        }
        value=add(value,y)
        gradient=add(gradient,z)
        second=add(second,d)
      }
      return {value,gradient,curvature:div(neg(second),2n)[0]}
    }
  }
  let saved=0,calls=0,points=0,states=0,rejected=0,first=0
  const records=[]
  check(fits.length===72&&curves.length===2229&&report.families.length===24)
  for(let seed=277001;seed<=277024;seed++){
    const here=report.families[seed-277001]
    check(here.seed===seed)
    const evaluate=engine(train[seed])
    const rows=curves.filter(v=>v.seed===seed&&v.arm===arm)
    const [fit]=fits.filter(v=>v.seed===seed&&v.arm===arm)
    check(rows.length===here.original&&rows.length*2===fit.native_calls)
    let t=0n,h=1n<<27n,last=0
    const eligible=[]
    for(const [i,v] of rows.entries()){
      if(i===0||rows[i-1].accepted) eligible.push(i)
      const pair=(a,b)=>a.length===2&&a[0]===Number(b)&&a[1]===Number(b)
      check(pair(v.parameters_q32,t)&&v.step_q32===Number(h))
      const move=BigInt(v.native_delta_q32[0])
      check(pair(v.native_delta_q32,move)&&max(move,-move)===h)
      const proposal=max(-L,min(L,t+move))
      check(pair(v.candidate_parameters_q32,proposal))
      if(v.accepted){
        t=proposal
        last=i+1
      }else{
        h=max(1n,h/2n)
      }
      check(v.next_step_q32===Number(h)&&pair(v.next_parameters_q32,t))
    }
    check(here.target===Number(t)&&fit.parameters_q32.every(x=>x===Number(t)))
    check(here.jobs.length===eligible.length)
    let prefix=null
    for(const [index,fields] of here.jobs.entries()){
      const row=Object.fromEntries(report.fields.map((key,i)=>[key,fields[i]]))
      check(row.used===eligible[index]&&row.x===rows[row.used].parameters_q32[0]&&
            row.step===rows[row.used].step_q32)
      states++
      const x=BigInt(row.x),step=BigInt(row.step)
      check(x+step<=L&&x-step>=-L)
      const {value,gradient}=evaluate(x)
      const sign=gradient[0]>0n?1n:-1n
      check(gradient[0]*gradient[1]>0n)
      const amp=max(-gradient[0],gradient[1])
      const lower=evaluate(x,step).curvature
      const a=BigInt(row.linear),b=BigInt(row.quadratic)
      check(a>=0n&&a<=(1n<<60n)&&b>0n&&b<=(1n<<60n))
      check(a*4n*S*12n*W>=3n*amp*step*Q,"linear")
      check(b*12n*W*S*S<=lower*step*step*Q,"curvature")
      let peak=null,worst=null,possible=false
      for(let i=0n;i<=27n;i++){
        const v=-((-a)>>i)-(b>>(2n*i))
        peak=peak===null?v:max(peak,v)
        const width=step>>i
        if(!width) continue
        points++
        const move=sign*width
        const result=evaluate(x+move,0n,false)
        const dot=mul(gradient,unit(move*(W/S)))
        check(dot[0]>0n)
        const diff=sub(sub(result.value,value),div(dot,4n))
        const upper=-div(unit(-diff[1]*Q),12n*W)[0]
        worst=worst===null?upper:max(worst,upper)
        check(diff[1]*10n**12n<12n*W||diff[0]*10n**12n>=12n*W,"sign")
        possible ||= diff[0]*10n**12n>=12n*W
      }
      check((peak<1000000n)===row.rounding&&peak>=worst)
      check(row.certified===!possible)
      if(row.rounding) {
        check(!possible&&row.used===last&&prefix===null)
        const free=ell=>ell>0n&&9n*amp*amp*10n**12n<64n*ell*12n*W
        prefix={seed,last,original:rows.length,exact_upper:Number(worst),q18_upper:Number(peak),
                global:free(evaluate(0n,L).curvature),initial:free(evaluate(x,1n<<27n).curvature),
                local:free(lower),uncapped_q18:a*a<4000000n*b}
      }else{
        rejected++
      }
    }
    check(prefix!==null&&here.calls.rounding===2*last)
    first+=2*last
    calls+=2*rows.length
    saved+=2*(rows.length-last)
    records.push(prefix)
  }
  const controls=Object.fromEntries(["global","initial","local","uncapped_q18"].map(k=>
    [k,records.filter(v=>v[k]).length]))
  return {states,points,rejected,first,calls,saved,controls,records}
}
