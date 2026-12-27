// Complete enumeration of shared Moore machines with one delayed feedback bit.
export const pins = [
  "c6bbcef280774a8a7ee472fd8add4b3d3b5eba6990fae4d6ba760b8a0d8d205b",
  "c3f8e26c7aa2d7e3b6abb70af5cfe952f21510f10f158cdfe69ea533f041c536",
  "5c55339583211df5ba2ce6df8b47c717765b09797461bb68768c4b85e29e73c0",
  "77c430ea0e9e737b1f309f508eec9084475d6208d7c8cee84330cace1a36293a",
  "df7003258d495c6cc90fe14cf11240e8293987231e426467ef3771b455820d4a"
]

export function search(inputs,mode,k) {
  function check(q) { if(!q) throw Error("feedback contract") }
  check(inputs.length===5&&[1,2,3].includes(k)&&[0,1,2].includes(mode))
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
  let full=0,fixed=0,rerun=0,both=0,tested=0
  const cardinalities=new Array(4).fill(0)
  let example=null
  for(let index=0;index<9**k;index++){
    let x=index
    for(let i=0;i<k;i++){out[i]=x%9;x=Math.floor(x/9)}
    for(let fn=0;fn<k**(2*k);fn++){
      let y=fn
      for(let i=0;i<2*k;i++){next[i]=y%k;y=Math.floor(y/k)}
      act(cells[0],seq)
      tested++
      if(!pass(all,seq))continue
      full++
      storeExample(0)
      cardinalities[new Set(out).size]++
      let f=true,r=true
      for(let i=1;i<keep.length;i++) {
        if(f)f=pass(keep[i],seq)
        if(r){
          act(cells[i],fresh)
          r=pass(keep[i],fresh)
        }
        if(!f&&!r)break
      }
      if(f){fixed++;storeExample(1)}
      if(r){rerun++;storeExample(2)}
      if(f&&r){
        both++
        if(!example)example={out:[...out],next:[...next]}
      }
    }
  }
  check(tested===9**k*k**(2*k))
  return {mode,k,tested,full,fixed,rerun,both,cardinalities,records,example}
}
