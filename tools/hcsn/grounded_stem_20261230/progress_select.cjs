"use strict";
// select() receives only closed historical scores. It cannot inspect a later window.
function selection(L){
    const wins=(x,y)=>x.every((s,h)=>s.brier<y[h].brier&&s.nll<y[h].nll&&s.ece<=y[h].ece);
    const keep=(x,y)=>x.every((s,h)=>s.brier-y[h].brier<=.001);
    function select(base,parent,adapt,validate,mode) {
        const previous=L.table(parent),anchor=L.table(base),baseline=L.measure(anchor,base);
        const before=L.measure(previous,validate),original=L.measure(anchor,validate);
        const old=L.vector(parent);
        const fromRoot=L.measure(previous,base);
        let winner={mask:0,rate:2,changes:0,gain:0,candidate:parent,scores:before,old:fromRoot};
        let eligible=0,tested=0;
        for(const rate of mode==="half"?[1]:[2,1,0]){
            const full=L.merge(parent,adapt,rate),q=L.table(full);
            for(let mask=1;mask<256;mask++){
                tested++;
                const pred=previous.map((v,i)=>mask&(1<<(i>>2))?q[i]:v);
                const after=L.measure(pred,validate);
                if(!wins(after,before))continue;
                if(mode==="root"&&!wins(after,original))continue;
                const protectedScore=L.measure(pred,base);
                if(!keep(protectedScore,baseline))continue;
                eligible++;
                const candidate=parent.map((v,i)=>mask&(1<<(i>>2))?full[i]:v);
                const changes=L.vector(candidate).filter((x,i)=>x!==old[i]).length;
                const gain=Math.min(...after.map((s,h)=>before[h].brier-s.brier));
                if(gain>winner.gain||(gain===winner.gain&&changes<winner.changes))
                    winner={mask,rate,changes,gain,candidate,scores:after,old:protectedScore};
            }
        }
        return {...winner,eligible,tested,before};
    }
    return {select,wins,keep};
}
if(typeof module!=="undefined")module.exports=selection;
