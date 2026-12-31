// Collapse the three anonymous UNIPEN comment fields to a group index.
// The enclosing script checks the input hashes before calling this parser.
export function groupIndex(train,test) {
  const keys=new Set()
  function read(body,n,k) {
    const rows=body.split(/\.SEGMENT\s+DIGIT\s+/).slice(1)
    if(rows.length!==n) throw Error('segment count')
    const seen=new Map(),bytes=[],map=new Map()
    for(const row of rows) {
      const d=Number(row.match(/"(\d)"/)[1])
      const [label,g,serial]=row.match(/\.COMMENT\s+(\d+)\s+(\d+)\s+(\d+)/).slice(1).map(Number)
      if(label!==d) throw Error('comment label')
      keys.add(g)
      if(!map.has(g)) map.set(g,map.size)
      if(!seen.has(g)) seen.set(g,new Set())
      const set=seen.get(g)
      if(set.has(serial)) throw Error('duplicate within group')
      set.add(serial)
      bytes.push(d,map.get(g))
    }
    if(seen.size!==k) throw Error('group count')
    return bytes
  }
  const a=read(train,7494,30),b=read(test,3498,14)
  return Uint8Array.from([44-keys.size,...a,...b])
}
