// Count completions of a partially assigned machine in order of first visits.
// Machine labels are restored combinatorially, even on a pruned branch.
export function compressed(inputs,mode,k,visitor=null) {
  const check=v=>{if(!v)throw Error("enumeration")}
  check([0,1,2].includes(mode)&&k>=1&&k<=4&&Number.isInteger(k))
  const keys=Array.from(new Set(inputs.flatMap(p=>Object.keys(p.table)))).sort()
  keys.reverse()
  const sites=[],periods=[],read=[],loss=[],hit=[],win=[],lags=[]
  const costTarget=Array(13).fill(0),hitTarget=Array(13).fill(0),last=Array(8).fill(-1)
  for(const p of inputs) {
    const refs=[0,1,2,3,4,5,6,7,8,...["gepa","recent","minimum","guard"].map(x=>p.choice.choices[x])]
    const active=[]
    for(let site=0;site<keys.length;site++) {
      const row=p.table[keys[site]]
      if(!row)continue
      const i=sites.length
      active.push(i)
      sites.push(site)
      lags.push(last[site])
      last[site]=i
      read.push(row[0][2])
      hit.push(row.map(x=>x[0]))
      loss.push(row.map(x=>x[1]))
      check(row.every(x=>x[2]===read[i]&&x[2]>0))
      win.push(row.map(x=>refs.map(r=>Number(x[1]<row[r][1]))))
      for(let j=0;j<13;j++){
        costTarget[j]+=row[refs[j]][1]
        hitTarget[j]+=row[refs[j]][0]
      }
    }
    periods.push(active)
  }
  check(sites.length===38&&periods.length===5&&keys.length===8)
  const cap=Math.min(...costTarget)-1,floor=Math.max(...hitTarget)
  const future=[]
  let low=0,high=0
  const possible=Array(13).fill(0)
  for(let t=4;t>=0;t--){
    future[t]={cap:cap-low,floor:floor-high,need:possible.map(v=>19-v)}
    for(const i of periods[t]) {
      low+=Math.min(...loss[i])
      high+=Math.max(...hit[i])
      for(let j=0;j<13;j++) possible[j]+=Number(win[i].some(x=>x[j]===1))
    }
  }
  const actions=new Int8Array(k).fill(-1),transitions=new Int8Array(2*k).fill(-1)
  const state=Array.from({length:5},()=>new Uint8Array(8))
  const W=Array.from({length:6},()=>new Uint8Array(13))
  const selected=new Int8Array(38).fill(-1)
  const pairs=new Int8Array(38)
  const saved=Array.from({length:5},()=>[0,0,0])
  const calls=Array(5).fill(0)
  const assignedWeights=Array.from({length:k+1},(_,r)=>{
    let f=1
    for(let i=1;i<r;i++)f*=k-i
    return Array.from({length:k+1},(_,p)=>Array.from({length:2*k+1},(_,e)=>f*9**(k-p)*k**(2*k-e)))
  })
  let full=0,example=null
  // expand only distinct outputs needed to complete this period
  function visit(t,r,p,e,C,H) {
    const current=state[t],active=periods[t]
    for(let m=0;m<active.length;m++){
      const z=current[sites[active[m]]]
      if(actions[z]<0) {
        for(let a=0;a<9;a++) {
          actions[z]=a
          visit(t,r,p+1,e,C,H)
        }
        actions[z]=-1
        return
      }
    }
    calls[t]++
    const limit=future[t],weight=assignedWeights[r][p][e]
    for(let m=0;m<active.length;m++){
      const i=active[m],q=actions[current[sites[i]]]
      selected[i]=q
      C+=loss[i][q]
      H+=hit[i][q]
    }
    if(C>limit.cap){saved[t][0]+=weight;return}
    if(H<limit.floor){saved[t][1]+=weight;return}
    const prev=W[t],now=W[t+1]
    for(let j=0;j<13;j++){
      let sum=prev[j]
      for(let m=0;m<active.length;m++){
        const i=active[m]
        sum+=win[i][selected[i]][j]
      }
      if(sum<limit.need[j]){saved[t][2]+=weight;return}
      now[j]=sum
    }
    if(t===4){
      if(visitor)visitor([...actions],[...transitions],r,weight)
      full+=weight
      if(!example)example={out:Array.from(actions),next:Array.from(transitions),cost:C,hits:H}
      return
    }
    // Count strictly smaller or strictly larger observations. No sorting or division.
    const val=mode===1?hit:loss
    for(let m=0;m<active.length;m++){
      const i=active[m],v=val[i][selected[i]]
      let bit=0
      if(mode===2) {
        const prior=lags[i]
        if(prior>=0&&v*read[prior]>val[prior][selected[prior]]*read[i])bit=1
      }else{
        let count=0
        for(let h=0;h<active.length;h++) {
          const other=active[h]
          const cmp=v*read[other]-val[other][selected[other]]*read[i]
          count+=Number(mode===1?cmp<0:cmp>0)
        }
        bit=Number(mode===1?2*count>active.length:2*count>=active.length)
      }
      pairs[i]=2*current[sites[i]]+bit
    }
    edges(t,r,p,e,C,H,0)
  }
  function edges(t,r,p,e,C,H,start) {
    const active=periods[t]
    for(let j=start;j<active.length;j++){
      const a=pairs[active[j]]
      if(transitions[a]<0){
        for(let u=0;u<r;u++){
          transitions[a]=u
          edges(t,r,p,e+1,C,H,j+1)
        }
        if(r<k){
          transitions[a]=r
          edges(t,r+1,p,e+1,C,H,j+1)
        }
        transitions[a]=-1
        return
      }
    }
    const dest=state[t+1]
    dest.set(state[t])
    for(let j=0;j<active.length;j++){
      const i=active[j]
      dest[sites[i]]=transitions[pairs[i]]
    }
    visit(t+1,r,p,e,C,H)
  }
  visit(0,1,0,0,0,0)
  const covered=saved.flat().reduce((a,b)=>a+b,full)
  check(covered===9**k*k**(2*k))
  return {mode,k,covered,full,example,visited:calls,pruned:saved}
}

export function review(inputs,mode,k,outTable,nextTable) {
  function check(q) { if(!q) throw Error("feedback contract") }
  check(inputs.length===5&&k===4&&[0,1,2].includes(mode))
  const keys=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort()
  const items=[],groups=[]
  for(const q of inputs) {
    const group=[]
    check(q.index===groups.length)
    const references=[0,1,2,3,4,5,6,7,8,...["guard","gepa","minimum","recent"].map(c=>q.choice.choices[c])]
    check(references.every(x=>Number.isInteger(x)&&x>=0&&x<9))
    for(const [s,name] of keys.entries()) if(Object.hasOwn(q.table,name)) {
      const table=q.table[name]
      check(table.length===9&&table.every(x=>x.length===3&&x[2]===table[0][2]&&x[2]>0&&
            x.every(v=>Number.isInteger(v)&&v>=0&&v<1000000)))
      group.push(items.length)
      items.push({s,t:q.index,table,refs:references.map(x=>table[x])})
    }
    groups.push(group)
  }
  const n=items.length
  check(n===38&&keys.length===8)
  const all=items.map((_,i)=>i)
  const keep=[all,...all.map(x=>all.filter(j=>j!==x)),
         ...keys.map((_,s)=>all.filter(i=>items[i].s!==s)),
         ...groups.map((_,t)=>all.filter(i=>items[i].t!==t))]
  const cells=keep.map(mask=>groups.map(group=>group.filter(i=>mask.includes(i))))
  const out=new Uint8Array(k),next=new Uint8Array(k*2)
  const seq=new Uint8Array(n),fresh=new Uint8Array(n),state=new Uint8Array(8)
  const prev=new Int32Array(8),rank=new Int32Array(8),loss=new Int32Array(n),hits=new Int32Array(n)
  const reads=items.map(x=>x.table[0][2])
  function act(active,record) {
    state.fill(0)
    prev.fill(-1)
    for(let t=0;t<5;t++){
      const members=active[t]
      for(let p=0;p<members.length;p++){
        const i=members[p],entry=items[i],a=out[state[entry.s]]
        record[i]=a
        hits[i]=entry.table[a][0]
        loss[i]=entry.table[a][1]
      }
      if(t===4)break
      const values=mode===1?hits:loss
      if(mode!==2)for(let p=0;p<members.length;p++){
        const i=members[p]
        let pos=p
        while(pos>0&&values[i]*reads[rank[pos-1]]<values[rank[pos-1]]*reads[i]){
          rank[pos]=rank[pos-1]
          pos--
        }
        rank[pos]=i
      }
      for(let p=0;p<members.length;p++){
        const i=members[p],s=items[i].s
        const ref=mode===2?prev[s]:rank[(members.length-1)>>1]
        const delta=ref<0?0:values[i]*reads[ref]-values[ref]*reads[i]
        const bit=Number(mode===1?delta<0:delta>0)
        state[s]=next[2*state[s]+bit]
        prev[s]=i
      }
    }
  }
  function pass(mask,record,track=null) {
    for(let j=0;j<13;j++){
      let margin=0,count=0,wins=0
      for(let p=0;p<mask.length;p++){
        const i=mask[p],row=items[i],base=row.refs[j],actual=row.table[record[i]]
        margin+=base[1]-actual[1]
        count+=actual[0]-base[0]
        wins+=Number(actual[1]<base[1])
      }
      if(margin<1||count<0||wins*2<mask.length)return false
      if(track) {
        track.loss=Math.min(track.loss,margin)
        track.hits=Math.min(track.hits,count)
        track.extra=Math.min(track.extra,wins-Math.ceil(mask.length/2))
      }
    }
    return true
  }
  const records=[null,null,null]
  function storeExample(level) {
    if(records[level])return
    const bounds={loss:Infinity,hits:Infinity,extra:Infinity}
    for(let i=0;i<(level===0?1:keep.length);i++){
      if(level===2)act(cells[i],fresh)
      check(pass(keep[i],level===2?fresh:seq,bounds))
    }
    records[level]={out:[...out],next:[...next],bounds,actions:Array.from(seq).join("")}
  }
  out.set(outTable)
  next.set(nextTable)
  act(cells[0],seq)
  check(pass(all,seq))
  const fullActions=Array.from(seq).join("")
  const f=[],r=[]
  for(let i=1;i<keep.length;i++){
    if(!pass(keep[i],seq))f.push(i)
    act(cells[i],fresh)
    if(!pass(keep[i],fresh))r.push(i)
  }
  return {fullActions,f,r}
}


// Recreate every unassigned transition of full-panel winners before deleting inputs.
// A full winner cannot use fewer than four states, as checked again below.
export function reviewFour(inputs,mode) {
  const lower=[1,2,3].map(k=>compressed(inputs,mode,k))
  if(lower.some(v=>v.full!==0))throw Error("minimality")
  let reviews=0,fixed=0,rerun=0,both=0
  let bestFixed=null,bestRerun=null,bestJoint=null
  const distinct=new Set(),fixedLoss=Array(52).fill(0),rerunLoss=Array(52).fill(0)
  const counts={rules:[0,0,0,0,0],unassigned:new Array(9).fill(0)}
  function expand(a,b,s,w){
    if(s!==4||a.includes(-1))throw Error("unreachable machine")
    const blank=b.filter(x=>x===-1).length
    if(w!==6*4**blank)throw Error("weight")
    counts.unassigned[blank]+=w
    counts.rules[new Set(a).size]+=w
    function assign(i){
      if(i<8){
        if(b[i]!==-1)return assign(i+1)
        for(let q=0;q<4;q++){
          b[i]=q
          assign(i+1)
        }
        b[i]=-1
        return
      }
      const {fullActions,f,r}=review(inputs,mode,4,a,b)
      const item={actions:a.slice(),transitions:b.slice(),fullActions,f,r}
      distinct.add(fullActions)
      reviews++
      fixed+=!f.length?6:0
      rerun+=!r.length?6:0
      both+=!f.length&&!r.length?6:0
      for(const t of f)fixedLoss[t]+=6
      for(const t of r)rerunLoss[t]+=6
      if(!bestFixed||bestFixed.f.length>f.length)bestFixed=item
      if(!bestRerun||bestRerun.r.length>r.length)bestRerun=item
      if(!bestJoint||bestJoint.f.length+bestJoint.r.length>f.length+r.length)bestJoint=item
    }
    assign(0)
  }
  const summary=compressed(inputs,mode,4,expand)
  if(summary.full!==6*reviews)throw Error("missing completion")
  return {lower,summary,reviews,distinct:distinct.size,fixed,rerun,both,bestFixed,bestRerun,
          bestJoint,fixedLoss,rerunLoss,counts}
}
