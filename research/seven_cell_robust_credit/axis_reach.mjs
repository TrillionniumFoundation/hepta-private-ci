// Two free finite nonnegative weights, transformed to a half-open unit square.
// Constraint tuples represent constant + slope * x >= 0 (or > 0).
function insist(x){if(!x)throw Error("two-axis certificate")}

function pick(constraints){
  let a=0n,b=1n,c=1n,d=1n,openL=false,openU=true
  for(const [offset,slope,strict] of constraints){
    if(slope===0n){
      if(offset<0n||(offset===0n&&strict))return null
    }else if(slope>0n){
      const order=-offset*b-a*slope
      if(order>0n){a=-offset;b=slope;openL=strict}
      else if(order===0n)openL||=strict
    }else{
      const order=offset*d+c*slope
      if(order<0n){c=offset;d=-slope;openU=strict}
      else if(order===0n)openU||=strict
    }
    if(a*d>b*c||((openL||openU)&&a*d===b*c))return null
  }
  return [a+c,b+d]
}

// Keep the strict face when either contributing inequality is strict.
export function feasible(rows){
  const lower=[[0n,0n,1n,false]],upper=[[1n,0n,-1n,true]],cx=[]
  for(const [c,x,y,open] of rows){
    const a=BigInt(c),b=BigInt(x),d=BigInt(y)
    if(d>0n)lower.push([a,b,d,open])
    else if(d<0n)upper.push([a,b,d,open])
    else cx.push([a,b,open])
  }
  for(const [a,b,d,t] of lower)for(const [e,f,g,u] of upper){
    cx.push([d*e-g*a,d*f-g*b,t||u])
  }
  const x=pick(cx)
  if(x===null)return null
  const [p,q]=x
  const y=pick([...lower,...upper].map(([a,b,d,t])=>[a*q+b*p,d*q,t]))
  insist(y!==null)
  const [r,s]=y
  insist(p>=0n&&p<q&&r>=0n&&r<s)
  for(const [a,b,d,t] of rows){
    const lhs=BigInt(a)*q*s+BigInt(b)*p*s+BigInt(d)*q*r
    insist(t?lhs>0n:lhs>=0n)
  }
  return [x,y]
}

function planes(data,t,o){
  const cur=[],sum=[]
  for(let j=0;j<25;j++){
    cur.push(data.a[t][o+j]+data.b[t][o+j])
    let h=0
    for(let g=0;g<t;g++)h+=data.a[g][o+j]+data.b[g][o+j]
    sum.push(h)
  }
  const m=j=>t*cur[j]-sum[j],u=m(24)-m(0),v=m(20)-m(4)
  const coords=[-72,-5,0,5,72]
  return cur.map((s,j)=>{
    const a=coords[Math.floor(j/5)],b=coords[j%5]
    const x=(a+b)*u,y=(a-b)*v
    const line=[288*t*(sum[j]+2*s)-2*(x+y),(t+2)*x,(t+2)*y]
    insist(line.every(q=>Number.isSafeInteger(q)&&Math.abs(q)<2**38))
    return line
  })
}

function win(lines,p,j){
  const [a,b,d]=lines[j],rows=[]
  for(let k=0;k<lines.length;k++)if(j!==k){
    const o=lines[k]
    const c=a-o[0],x=b-o[1],y=d-o[2]
    const strict=k===p||(j!==p&&k<j)
    const high=c+Math.max(0,x)+Math.max(0,y)
    if(high<0||(!high&&(strict||x>0||y>0)))return null
    const low=c+Math.min(0,x)+Math.min(0,y)
    if(low>0||(!low&&(!strict||x<0||y<0)))continue
    rows.push([c,x,y,strict])
  }
  return feasible(rows)
}

function direct(lines,p,[[a,b],[c,d]]){
  const rank=j=>BigInt(lines[j][0])*b*d+BigInt(lines[j][1])*a*d+BigInt(lines[j][2])*c*b
  let top=p,best=rank(p)
  for(let j=0;j<lines.length;j++){
    const v=rank(j)
    if(v>best){top=j;best=v}
  }
  return top
}

export function reach(panel,baseline){
  const rows=[]
  for(let t=2;t<=3;t++)for(const age of [2,1]){
    const record={generation:t+1,age,candidates:0,actions:0,unique:0,
      alternatives:0,positive:0,sum:0,retained:0,free:0,masks:[]}
    for(let i=0;i<4096;i++){
      const o=i*25,p=baseline[t-age][i],lines=planes(panel,t,o)
      const admit=j=>panel.b[t][o+j]>panel.b[t][o+p]?j:p
      const ref=[2n,BigInt(t+2)]
      const base=admit(direct(lines,p,[ref,ref]))
      if(age===1)insist(base===baseline[t][i])
      const C=j=>panel.c[t][o+j]-panel.c[t][o+base]
      const R=j=>panel.r[o+j]-panel.r[o+base]
      let mask=0,total=0,keep=0,count=0,free=0
      for(let j=0;j<25;j++){
        const q=admit(j)
        free=Math.max(free,C(q))
        const witness=win(lines,p,j)
        insist((witness!==null)===vertexTest(lines,p,j))
        if(witness===null)continue
        insist(direct(lines,p,witness)===j)
        record.candidates++
        if(mask&(1<<q))continue
        mask|=1<<q
        count++
        total=Math.max(total,C(q))
        if(R(q)>=0)keep=Math.max(keep,C(q))
      }
      insist(mask&(1<<base))
      insist(free>=total&&total>=keep)
      record.actions+=count
      record.unique+=Number(count===1)
      record.alternatives+=Number(count>1)
      record.positive+=Number(total>0)
      record.sum+=total
      record.retained+=keep
      record.free+=free
      record.masks.push(mask)
    }
    rows.push(record)
  }
  return rows
}

export function boundary(){
  const rules=[
    [[],true],[[[-1,1,0,false]],false],[[[0,0,-1,true]],false],
    [[[0,0,-1,false]],true],[[[-1,2,0,false],[1,-2,0,false]],true],
    [[[-1,2,0,true],[1,-2,0,false]],false],
    [[[-1,1,1,false],[1,-1,-1,false],[0,1,-1,false],[0,-1,1,false]],true],
    [[[-1,1,1,false],[1,-1,-1,true]],false],
    [[[-2,1,1,false]],false],[[[-1,1,1,true]],true],
    [[[0,1,-1,true],[0,-1,1,false]],false],
    [[[0,-1,-1,false],[0,1,1,false]],true]]
  for(const [rows,answer] of rules)insist((feasible(rows)!==null)===answer)
  // At an exact tie any parent wins. Excluding the closed edge or
  // switching the parent must change the lower-dimensional winner.
  const lines=[[0,0,0],[0,1,1],[0,0,0]]
  for(let p=0;p<3;p++)for(let j=0;j<3;j++){
    const w=win(lines,p,j)
    insist((w!==null)===(j===p||j===1))
    insist((w!==null)===vertexTest(lines,p,j))
    if(w)insist(direct(lines,p,w)===j)
  }
  return rules.length+9
}

// Alternative feasibility test. A bounded closed polygon, segment or point
// has vertices. A strict face can be avoided iff some vertex avoids it.
// Averaging the witnessing vertices makes all strict margins positive.
function vertexTest(lines,p,j){
  const facets=[[0n,1n,0n,false],[1n,-1n,0n,true],[0n,0n,1n,false],[1n,0n,-1n,true]]
  const pref=k=>k===p?-1:k
  for(let k=0;k<lines.length;k++)if(j!==k){
    const a=lines[j][0]-lines[k][0],b=lines[j][1]-lines[k][1],c=lines[j][2]-lines[k][2]
    const high=Math.max(a,a+b,a+c,a+b+c),low=Math.min(a,a+b,a+c,a+b+c)
    if(high<0)return false
    if(low>0)continue
    facets.push([BigInt(a),BigInt(b),BigInt(c),pref(k)<pref(j)])
  }
  const covered=facets.map(z=>!z[3])
  for(let i=0;i<facets.length;i++)for(let k=0;k<i;k++){
    const [a,b,c]=facets[i],[d,e,f]=facets[k]
    let h=b*f-c*e
    if(!h)continue
    let s=c*d-a*f,t=a*e-b*d
    if(h<0n){s=-s;t=-t;h=-h}
    const vals=facets.map(([u,v,w])=>u*h+v*s+w*t)
    if(vals.some(v=>v<0n))continue
    for(let j=0;j<vals.length;j++)if(vals[j]>0n)covered[j]=true
    if(covered.every(Boolean))return true
  }
  return false
}
