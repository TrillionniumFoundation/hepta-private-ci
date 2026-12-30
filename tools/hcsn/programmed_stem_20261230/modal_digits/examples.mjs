// Handwritten screen-space paths, independent of the source prototype file.
// Curves are quadratic or elliptical, with explicit lifts at separate strokes.
function oval(x,y,rx,ry,start=0,stop=2*Math.PI) {
  return Array.from({length:49},(_,i)=>[x+rx*Math.cos(start+(stop-start)*i/48),
                                      y+ry*Math.sin(start+(stop-start)*i/48)])
}
function path(p,...segments) {
  const a=[p]
  for(const v of segments) {
    if(v.length===2) a.push(v)
    else {
      const [x,y]=a[a.length-1]
      for(let j=1;j<=16;j++) {
        const t=j/16,u=1-t
        a.push([x*u*u+2*t*u*v[0]+t*t*v[2],y*u*u+2*t*u*v[1]+t*t*v[3]])
      }
    }
  }
  return a
}

export const examples=[
  [oval(52,80,43,73,-1.36,2*Math.PI-1.36)],
  [[[17,51],[50,8],[50,151]]],
  [path([14,47],[15,-3,58,9],[124,21,62,91],[6,151],[91,151])],
  [path([10,25],[70,-22,89,37],[98,68,42,75],[99,65,94,117],[74,185,8,137])],
  [[[66,5],[7,101],[95,101]],[[72,14],[72,154]]],
  [path([91,8],[23,8],[15,71],[94,35,91,113],[74,179,9,136])],
  [path([79,9],[22,20,12,107],[21,172,76,146],[114,104,75,77],[38,57,13,100])],
  [[[10,9],[94,9],[31,154]]],
  [Array.from({length:97},(_,j)=>{const t=j*Math.PI/48
     return [51+40*Math.sin(2*t),80-73*Math.cos(t)]})],
  [path([87,41],[76,-14,28,17],[-12,74,42,82],[93,84,85,33],[71,119,50,152])]
]

export const alternate=[
  [oval(45,80,34,71,1,1-2*Math.PI)],
  [[[54,7],[54,155]]],
  [path([9,40],[64,-31,89,40],[91,78,9,148],[44,139,96,151])],
  [path([15,11],[83,9],[41,72],[96,68,92,112],[76,179,11,139])],
  [[[19,6],[8,94],[92,94]],[[73,12],[73,154]]],
  [path([24,10],[15,74],[74,43,93,96],[100,177,15,140]),[[20,10],[92,10]]],
  [path([85,7],[24,9,11,105]),oval(51,113,40,40,Math.PI,-Math.PI)],
  [[[8,9],[90,8],[29,151]],[[26,78],[80,78]]],
  [oval(48,43,34,37,Math.PI/2,Math.PI*2.5),oval(48,115,41,39,-1.57,4.71)],
  [oval(47,44,38,41),[[85,35],[83,149]]]
]

export function variation(shape,i) {
  const skew=[-.16,0,.16][i%3],aspect=[.83,1.08][Math.floor(i/3)%2]
  const speed=i<6?1:4
  const shift=(i+1)*113
  return shape.map(s=>{
    const a=[]
    for(let k=0;k<s.length;k++) {
      const [x,y]=s[k], [x1,y1]=s[Math.min(k+1,s.length-1)]
      for(let j=0;j<(k+1<s.length?speed:1);j++) {
        const u=x+(x1-x)*j/speed,v=y+(y1-y)*j/speed
        const n=i<6?0:1.2*Math.sin(19*k+3*j+shift)
        a.push([shift+.73*(aspect*u+skew*v+n),4-shift+.73*(v-n)])
      }
    }
    return a
  })
}
