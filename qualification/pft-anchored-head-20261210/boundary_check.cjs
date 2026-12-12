/* Exact coefficient checks and adapted-control diagnostics. No simulated Brownian paths. */
"use strict";
function studyBoundary() {
    const need=(ok,msg)=>{if(!ok)throw Error(msg);};
    // D and N have coefficients [1-c,c] and [c,-c] on exp(mu s), exp((mu-d) s).
    // Coefficients are kept as integer numerators with common denominator l.
    const cases=[[1,2,5,1,1,5],[2,3,7,4,2,5]];
    const checked=cases.map(([d,l,a,b,q,v])=>{
        const D=[l-1,1], N=[1,-1], m=[3,3-d];
        for(let j=0;j<2;j++) {
            need(m[j]*D[j]*l===a*D[j]+b*N[j],"first ODE");
            need(m[j]*N[j]*l===q*D[j]+v*N[j],"second ODE");
            need(D[j]+N[j]===(j===0?l:0),"forward diffusion");
        }
        const DT=(D[0]*8+D[1]*2**(3-d))/l,NT=(N[0]*8+N[1]*2**(3-d))/l;
        need(DT===6&&NT===2,"terminal");
        // Interior point: exp(s)=3/2. Scale D by 16 to make both results integral.
        const sixteenD=2*(D[0]*27+D[1]*3**(3-d)*2**d)/l;
        const rHalf=(1-2**(-d/2))/l, z=0.25/rHalf-1;
        const dHat=-2*Math.log(z)/Math.log(2), cHat=rHalf/(1-z);
        need(Math.abs(dHat-d)<1e-12&&Math.abs(cHat-1/l)<1e-12,"half-time inverse");
        return {d,l,DT,NT,sixteenD,rHalf,dHat,cHat};
    });
    need(checked[0].sixteenD!==checked[1].sixteenD,"interior must differ");
    // Two-stage terminal effects: A_00=(1,1), A_01=(1,-1), A_10=(1,0), A_11=(2,0).
    // The second innovation arrives after the last control. Equal probability scenarios.
    const stages=[];
    for(const noise of ["reachable","late_wrong_direction","last_unseen"]) {
        let square=0, energy2=0, mismatch=0;
        for(const w of [-1,1])for(const v of [-1,1]) {
            const r=[7+5*w+(noise==="last_unseen"?v:0),4+(noise==="late_wrong_direction"?w:0)];
            const first=[3,-1], second=[1+w,2*(1+w)];
            const out=[first[0]+first[1]+second[0]+2*second[1],first[0]-first[1]];
            const dif=r.map((x,j)=>x-out[j]);
            square+=dif[0]**2+dif[1]**2;
            if(dif.some(x=>x)) mismatch++;
            energy2+=first.concat(second).reduce((s,a)=>s+a*a,0);
        }
        need(square===(noise==="reachable"?0:4)&&energy2===80,"adapted check");
        stages.push({noise,scenarios:4,mismatch,mse:square/4,energy:energy2/8});
    }
    // Independent tree enumeration. First control pair fixed before w.
    // Check the minimum is attained in a finite integer action box, not a proof over reals.
    let best=Infinity,trials=0;
    for(let a=-6;a<=6;a++)for(let b=-6;b<=6;b++) {
        let cost=a*a+b*b;
        for(const w of [-1,1]) {
            let local=Infinity;
            for(let c=-6;c<=6;c++)for(let d=-6;d<=6;d++) {
                trials++;
                if(a-b===4&&a+b+c+2*d===7+5*w) local=Math.min(local,c*c+d*d);
            }
            cost+=0.5*local;
        }
        best=Math.min(best,0.5*cost);
    }
    need(best===10,"independent integer control optimum");
    const tradeoffs=[];
    for(const eps of [0.5,0.25,0.1,0.02]) {
        const v=eps*eps, alpha=v/(1-v);
        const goal=0.5*(-Math.log(v)-1+v);
        const trace=[];
        for(const n of [256,4096,65536,1048576]) {
            let loss=0,power=0;
            for(let i=0;i<n;i++) {
                const t=(i+0.5)/n, k=1/(t+alpha);
                loss+=(1-t*k)**2; power+=t*k*k;
            }
            trace.push({n,mse:loss/n,energy:power/(2*n)});
        }
        const last=trace[trace.length-1];
        need(Math.abs(last.mse-v)<1e-8&&Math.abs(last.energy-goal)<1e-6,"midpoint check");
        tradeoffs.push({eps,exactEnergy:goal,trace});
    }
    return {schema:"pft.feedback-boundary-check.v1",passed:true,checked,stages,
        integerOptimum:best,enumeratedSecondActions:trials,tradeoffs,
        scope:"ODE identities, analytic moment checks, finite tree and midpoint quadrature; no neural model or Brownian Monte Carlo."};
}
if(typeof module!=="undefined"&&module.exports) module.exports=studyBoundary;
