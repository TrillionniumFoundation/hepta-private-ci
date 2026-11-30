import {correlatedPair} from './correlated_passage.mjs'

/**
 * At least one first crossing in two conditionally independent pairs.
 * Each pair retains the supplied correlation, unequal margins and drifts.
 * Both pairs share trainable inputs. At any absorbing face the probability
 * is one and its two-sided VJP is zero for this four-unit construction.
 */
export function fourUnitEvent(margins,drifts,rho) {
  if (!Array.isArray(margins)||!Array.isArray(drifts)||margins.length!==2||drifts.length!==2
      || ![...margins,...drifts,rho].every(Number.isFinite)||Math.abs(rho)>=1) {
    throw RangeError('Two finite margins, two finite drifts, and |rho|<1 required')
  }
  if (Math.min(...margins)<=0) return {fire:1,survival:0,fireGradient:[0,0,0,0]}
  const q=correlatedPair(margins,drifts,rho)
  return {fire:q.fire*(1+q.survival),survival:q.survival**2,
          fireGradient:q.fireGradient.map(g=>2*q.survival*g)}
}
