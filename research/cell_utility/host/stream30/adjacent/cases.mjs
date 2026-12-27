// Aggregate-only finite check. No SDK, product data, timetable or task identifiers.
import assert from "node:assert/strict";
export function verify() {
    const totals = {histories:0, assignments:0, decisions:0, matched:0, excess:0};
    for (let m=0; m<=3; m++) for (let n=1; n<=3; n++) {
        let histories=2**(m*n);
        for (let word=0; word<histories; word++) {
            const positions = [...Array(n).keys()];
            const bits = positions.map(i=>Array.from({length:m},(_,j)=>word>>(i*m+j)&1));
            totals.histories++;
            const available=bits.filter(v=>v.some(Boolean)).length;
            for (let routes=0; routes<2**n; routes++) {
                totals.assignments++;
                let expected=0;
                for (let label=0;label<2;label++) {
                    const slots=positions.filter(i=>(routes>>i&1)===label);
                    expected+=Math.max(0,...Array.from({length:m},(_,j)=>
                        slots.reduce((s,i)=>s+bits[i][j],0)*2-slots.length));
                }
                // Independently enumerate all fixed policies, including refusal.
                let best=0;
                for (let a=-1; a<m; a++) for (let b=-1;b<m;b++) {
                    let cost=0,swaps=0,bids=0;
                    for (let i=0; i<n; i++) {
                        let action=(routes>>i&1)?b:a;
                        if (action>=0) {
                            bids++;
                            cost++;
                        }
                        // One stipulated final demand for each set bit.
                        for (let j=0;j<m;j++) if (bits[i][j]) {
                            if (j===action) swaps++;
                            else cost++;
                        }
                    }
                    let raw=bits.flat().reduce((s,t)=>s+t,0);
                    assert.equal(cost,raw+bids-swaps);
                    assert.ok(swaps<=available && cost>=raw);
                    totals.decisions++;
                    totals.matched+=swaps;
                    totals.excess+=cost-raw;
                    best=Math.max(best,swaps-(bids-swaps));
                }
                assert.equal(expected,best);
                assert.ok(best<=available);
            }
        }
    }
    return totals;
}
console.log(JSON.stringify(verify()));
