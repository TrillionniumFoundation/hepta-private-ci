import {correlatedPair} from './correlated_passage.mjs'
import {fourUnitEvent} from './four_unit_event.mjs'

export function verifyFour() {
  const rows=[],faces=[]
  for(const rho of [-.6,0,.55,.89]) {
    const b=[.32,-.21],a=[.43,.72],all=[...a,...b],v=fourUnitEvent(a,b,rho)
    let maxError=0
    for(let k=0;k<4;k++) {
      const hi=all.slice(),lo=all.slice(),h=2e-5
      hi[k]+=h;lo[k]-=h
      const survival=x=>fourUnitEvent(x.slice(0,2),x.slice(2),rho).survival
      const fd=-(survival(hi)-survival(lo))/(2*h)
      maxError=Math.max(maxError,Math.abs(fd-v.fireGradient[k]))
    }
    if(maxError>2e-8)throw Error('interior finite difference')
    rows.push({rho,fire:v.fire,maxError})
    for(const k of [0,1]) {
      const points=[.43,.72];points[k]=0
      if(fourUnitEvent(points,b,rho).fireGradient.some(x=>x!==0))throw Error('boundary')
      const values=[]
      for(const h of [.01,.005,.0025,.00125]){
        const x=points.slice();x[k]=h
        const q=correlatedPair(x,b,rho),four=fourUnitEvent(x,b,rho)
        // Survival avoids cancellation against a probability close to one.
        const centralAtContact=-four.survival/(2*h)
        values.push({h,onePairInwardDerivative:q.fireGradient[k],fourInwardDerivative:four.fireGradient[k],centralAtContact})
      }
      const ratio=values[3].centralAtContact/values[2].centralAtContact
      if(!(ratio>.47 && ratio<.53 && Math.abs(values[3].onePairInwardDerivative)>.001))throw Error('face scaling')
      faces.push({rho,axis:k,ratio,values})
    }
    for(const a of [[0,0],[-.1,.5],[.1,-.2]]) {
      const v=fourUnitEvent(a,b,rho)
      if(v.fire!==1||v.survival!==0||v.fireGradient.some(x=>x!==0))throw Error('absorbed event')
    }
  }
  const location=[]
  const rho=.55,b=[.32,-.21]
  for(const h of [.01,.003,.001]){
    const near=correlatedPair([h,.72],b,rho), four=fourUnitEvent([h,.72],b,rho)
    const atB=correlatedPair([.63,.41],b,rho)
    const secondRight=-2*four.survival/h**2
    location.push({h,singleInward:near.fireGradient[0],estimatedSecondRight:secondRight,predictedSecondRight:-2*near.fireGradient[0]**2,
        separatedBankSurvival:atB.survival,separatedAtFaceRightSlope:-near.survival*atB.survival/h,
        separatedAtFaceLeftSlope:0})
  }
  const scales=[]
  for(const h of [.002,.02,.2,.8,1.8,3.2]){
    const q=correlatedPair([h,h],b,rho), f=fourUnitEvent([h,h],b,rho)
    scales.push({margin:h,pairFire:q.fire,pairSurvival:q.survival,fourFire:f.fire,
                 vjpFactor:2*q.survival,firstMarginSingle:q.fireGradient[0],firstMarginFour:f.fireGradient[0]})
  }
  if(Math.abs(location.at(-1).estimatedSecondRight-location.at(-1).predictedSecondRight)>.01 ||
     Math.abs(location.at(-1).separatedAtFaceRightSlope)<.01)throw Error('curvature or unequal location')
  return {rows,faces,location,scales}
}
if(import.meta.url===new URL(process.argv[1],'file:').href)console.log(JSON.stringify(verifyFour(),null,2))
