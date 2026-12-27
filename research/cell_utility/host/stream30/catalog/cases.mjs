// Finite proof check. Inputs are synthetic integer labels, no archives required.
import assert from "node:assert/strict";

function covers(seq) {
    const ends = [], prev = new Map();
    for (let i=0; i<seq.length; i++) {
        if (prev.has(seq[i])) ends.push([prev.get(seq[i]),i]);
        prev.set(seq[i],i);
    }
    let hits=0, last=-1;
    for (const [a,b] of ends)
        if (a>=last) {
            hits++;
            last=b;
        }
    return [ends.filter(([a,b])=>b-a===1).length,hits,ends.length];
}

function direct(x, index=0, saved=undefined) {
    if (index===x.length) return 0;
    return Number(x[index]===saved) +
        Math.max(direct(x,index+1,saved), direct(x,index+1,x[index]));
}

function table(x) {
    let scores=new Map([[-1,0]]);
    for (let what of x) {
        let next = new Map(), best=0;
        for (const [key,base] of scores) {
            const taken=base+Number(key===what);
            next.set(key,taken);
            best=Math.max(best,taken);
        }
        next.set(what,best);
        scores=next;
    }
    return Math.max(...scores.values());
}

function check() {
    const count={all:0,better_than_recent:0,below_unlimited:0,both_gaps:0};
    for (let n=0; n<=8; n++) for (let k=0; k<3**n; k++) {
        const path=Array.from({length:n},(_,p)=>Math.floor(k/3**p)%3);
        const [recent,best,full]=covers(path);
        assert.equal(table(path),best);
        assert.equal(direct(path),best);
        assert.equal(full,n-(new Set(path)).size);
        assert.ok(recent<=best && best<=full);
        count.all++;
        count.better_than_recent+=Number(best>recent);
        count.below_unlimited+=Number(full>best);
        count.both_gaps+=Number(best>recent && full>best);
    }
    return count;
}
console.log(JSON.stringify(check()));
