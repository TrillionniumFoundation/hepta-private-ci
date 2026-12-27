// Exact retrospective menu and station-group minima. No packages required.
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

const pins=[
    "c6bbcef280774a8a7ee472fd8add4b3d3b5eba6990fae4d6ba760b8a0d8d205b",
    "c3f8e26c7aa2d7e3b6abb70af5cfe952f21510f10f158cdfe69ea533f041c536",
    "5c55339583211df5ba2ce6df8b47c717765b09797461bb68768c4b85e29e73c0",
    "77c430ea0e9e737b1f309f508eec9084475d6208d7c8cee84330cace1a36293a",
    "df7003258d495c6cc90fe14cf11240e8293987231e426467ef3771b455820d4a"
];
const rows=pins.map((hash,i)=>{
    const raw=readFileSync(new URL(`./season_score_${i}.json`,import.meta.url));
    if(createHash("sha256").update(raw).digest("hex")!==hash) throw new Error("input");
    const row=JSON.parse(raw);
    if(row.index!==i || row.active!=="guard")throw new Error("panel");
    return row;
});

function portfolio(rows, mode, partition, size, only=0) {
    const rules = ["M8","cache","west","left","right","switch","tie_left","both","boost"];
    const tests = [...rules,"guard","gepa","minimum","recent"];
    const must = test => { if (!test) throw new Error("invalid portfolio input"); };
    const slots = rows.flatMap(({table,choice},i) => {
        const columns = [...rules.map((_,j) => j), ...tests.slice(9).map(k => choice.choices[k])];
        must(columns.every(x => Number.isInteger(x) && x >= 0 && x < 9));
        return Object.keys(table).sort().map(key => {
            const t = table[key];
            must(t.length === 9 && t.every(row => row.length === 3 && row[2] === t[0][2]
                && row.every(x => Number.isSafeInteger(x) && Math.abs(x) < 1000000)));
            const value = t.map(([h,c]) => columns.flatMap(j =>
                [t[j][1]-c,h-t[j][0],Number(c<t[j][1])]));
            return {i,key,value};
        });
    });
    const stations = [...new Set(slots.map(r => r.key))].sort();
    must(rows.length===5 && slots.length===38 && stations.length===8);
    const movable=Array.isArray(partition);
    const profiles=movable ? 1+Math.max(...partition) : 0;
    must(movable ? partition.length===8 && partition.every(x=>Number.isInteger(x) && x>=0 && x<8)
                 : ["period","station","slot"].includes(partition));
    must(["full","one","groups"].includes(mode) && [6,9].includes(size));
    const index = slots.map(({i,key},j) =>
        movable ? profiles*i+partition[stations.indexOf(key)] : partition==="period" ? i : partition==="station" ? stations.indexOf(key) : j);
    const groups = movable ? 5*profiles : 1+Math.max(...index);
    const panels = [slots.map((_,j) => j)];
    if (mode!=="full") for (let k=0;k<slots.length;k++) panels.push(panels[0].filter(j => j!==k));
    if (mode==="groups") {
        for (let t=0;t<5;t++) panels.push(panels[0].filter(j => slots[j].i!==t));
        for (const s of stations) panels.push(panels[0].filter(j => slots[j].key!==s));
    }
    // Conjunctive lower bounds. The same assignment must survive every deletion.
    const width = 3*tests.length;
    const n = panels.length*width;
    const need = new Int32Array(n);
    const vectors = Array.from({length:groups},() => rules.map(() => new Int32Array(n)));
    for (let p=0;p<panels.length;p++) {
        for (let q=0;q<width;q+=3) {
            need[p*width+q]=1;
            need[p*width+q+2]=Math.ceil(panels[p].length/2);
        }
        for (const i of panels[p]) for (let r=0;r<rules.length;r++) {
            const target = vectors[index[i]][r];
            for (let q=0;q<width;q++) target[p*width+q]+=slots[i].value[r][q];
        }
    }
    function confirm(path) {
        const slack = [Infinity,Infinity,Infinity];
        for (let p=0;p<panels.length;p++) for (let q=0;q<width;q++) {
            let sum=0;
            for (const i of panels[p]) sum += slots[i].value[path[index[i]]][q];
            slack[q%3]=Math.min(slack[q%3],sum-need[p*width+q]);
        }
        must(Math.min(...slack)>=0);
        return slack;
    }
    const counts = [];
    let nodes = 0;
    function test(menu) {
        const available = vectors.map(v => menu.filter(j => !menu.some(k => k!==j &&
            v[k].every((a,h) => a>=v[j][h]) && (k<j || v[k].some((a,h) => a>v[j][h])))));
        const best = vectors.map((v,i) => {
            const upper = v[available[i][0]].slice();
            for (const j of available[i].slice(1)) for (let h=0;h<n;h++) {
                upper[h] = Math.max(upper[h],v[j][h]);
            }
            return upper;
        });
        // Slack against the optimistic envelope, never a deployable objective vector.
        const slack = Int32Array.from(need,x=>-x);
        for (const v of best) for (let h=0;h<n;h++) slack[h]+=v[h];
        let path = available.map(list => list.length===1 ? list[0] : -1);
        const variable = path.flatMap((v,i) => v===-1 ? [i] : []);
        function visit(left) {
            nodes++;
            if (nodes>5000000) throw new Error("incomplete search");
            if (slack.some(x => x<0)) return false;
            if (!left.length) return true;
            let chosen = -1, remaining = null;
            for (const i of left) {
                const ok = available[i].filter(k => vectors[i][k].every((v,h) => best[i][h]-v<=slack[h]));
                if (!ok.length) return false;
                if (remaining===null || ok.length<remaining.length) {
                    chosen=i;
                    remaining=ok;
                }
                if (ok.length===1) break;
            }
            const next = left.filter(i => i!==chosen);
            const order = remaining.map(k => [k,vectors[chosen][k].reduce(
                (z,x,h) => z+(best[chosen][h]-x)/(1+slack[h]),0)]);
            order.sort((a,b) => a[1]-b[1] || a[0]-b[0]);
            for (const [k] of order) {
                const v = vectors[chosen][k];
                path[chosen]=k;
                for (let h=0;h<n;h++) slack[h]+=v[h]-best[chosen][h];
                if (visit(next)) return true;
                for (let h=0;h<n;h++) slack[h]-=v[h]-best[chosen][h];
                path[chosen]=-1;
            }
            return false;
        }
        if (!visit(variable)) return null;
        must(path.every(k => menu.includes(k)));
        return {menu,path,slack:confirm(path)};
    }
    for (let width=1;width<=size;width++) {
        if(only && width!==only) continue;
        let considered=0;
        for (let mask=1;mask<2**size;mask++) {
            const menu=Array.from({length:size},(_,k)=>k).filter(k => mask & (1<<k));
            if (menu.length!==width) continue;
            considered++;
            const proof=test(menu);
            if (proof!==null) return {mode,partition,size,counts:[...counts,considered],nodes,proof};
        }
        counts.push(considered);
    }
    return {mode,partition,size,counts,nodes,proof:null};
}

function exhaustive(rows, partition) {
    // Sum first and second halves independently. Enumerate every identity path.
    const sites = [...new Set(rows.flatMap(r=>Object.keys(r.table)))].sort();
    const size = partition==="station" ? sites.length : rows.length;
    const stack = [];
    rows.forEach((row,i)=>{
        const ids = [...Array(9).keys(),...["guard","gepa","minimum","recent"].map(k=>row.choice.choices[k])];
        for (const key of Object.keys(row.table)) {
            const table = row.table[key];
            const place = sites.indexOf(key);
            stack.push({period:i,place,group:partition==="station"?place:i,table,base:ids.map(j=>table[j])});
        }
    });
    const count = size===8 ? 4 : 2;
    function halves(start,end) {
        const stride=40;
        const values = new Int32Array(stride*9**(end-start));
        for (let a=0;a<values.length;a+=stride) {
            let id=a/stride,mask=0;
            for (let k=start;k<end;k++) {
                const arm=id%9;
                id=(id-arm)/9;
                mask |= 1<<arm;
                for (const d of stack) if (d.group===k) {
                    const [hit,loss] = d.table[arm];
                    for (let j=0;j<13;j++) {
                        const [h,c] = d.base[j];
                        values[a+j]+=Number(loss<c);
                        values[a+13+j]+=hit-h;
                        values[a+26+j]+=c-loss;
                    }
                }
            }
            values[a+39]=mask;
        }
        return values;
    }
    const left=halves(0,count),right=halves(count,size);
    const levels=["full","one","groups"].map(()=>new Int32Array(512));
    let visited=0;
    const cuts=Array.from({length:13},(_,i)=>stack.map(x=>i<5?x.period===i:x.place===i-5));
    const thresholds=cuts.map(m=>Math.ceil(m.filter(x=>!x).length/2));
    function robust(lo,hi,mask) {
        const choices=[];
        for (let k=0;k<size;k++) {
            const v=k<count ? lo : hi;
            choices.push(v%9);
            if (k<count) lo=(v-v%9)/9;
            else hi=(v-v%9)/9;
        }
        for (let cut=0;cut<cuts.length;cut++) {
            for (let j=0;j<13;j++) {
                let wins=0,delta=0,hits=0;
                for (let k=0;k<stack.length;k++) if (!cuts[cut][k]) {
                    const d=stack[k],pick=d.table[choices[d.group]],ref=d.base[j];
                    wins+=Number(pick[1]<ref[1]);
                    delta+=ref[1]-pick[1];
                    hits+=pick[0]-ref[0];
                }
                if (wins<thresholds[cut] || hits<0 || delta<=0) return;
            }
        }
        levels[2][mask]++;
    }
    for (let a=0;a<left.length;a+=40) {
        pair: for (let b=0;b<right.length;b+=40) {
            visited++;
            let tight=false;
            for(let k=0;k<13;k++) {
                const w=left[a+k]+right[b+k];
                if(w<19) continue pair;
                if(w===19) tight=true;
            }
            for(let k=13;k<26;k++) if(left[a+k]+right[b+k]<0) continue pair;
            for(let k=26;k<39;k++) if(left[a+k]+right[b+k]<=0) continue pair;
            const mask=left[a+39]|right[b+39];
            levels[0][mask]++;
            if(tight)continue;
            for (const d of stack) {
                const low=d.group<count;
                const pos=low?d.group:d.group-count;
                const z=(low?a:b)/40;
                const arm=Math.floor(z/9**pos)%9;
                const [hit,loss]=d.table[arm];
                for(let k=0;k<13;k++) {
                    const [h,c]=d.base[k];
                    if(left[a+k+13]+right[b+k+13]<hit-h ||
                       left[a+k+26]+right[b+k+26]<=c-loss) continue pair;
                }
            }
            levels[1][mask]++;
            robust(a/40,b/40,mask);
        }
    }
    if(visited!==9**size)throw new Error("coverage");
    const counts=[];
    for(const row of levels) for(const width of [6,9]) {
        const tally=Array(10).fill(0);
        for(let mask=1;mask<2**width;mask++) {
            const k=mask.toString(2).replaceAll("0","").length;
            tally[k]+=row[mask];
        }
        const min=tally.findIndex(x=>x>0);
        counts.push({width,minimum:min<0?null:min,assignments:tally});
    }
    return {partition,visited,counts};
}

function twoClasses(rows) {
    const stations=[...new Set(rows.flatMap(x=>Object.keys(x.table)))].sort();
    const examples=rows.flatMap(({choice,table},t) => Object.entries(table).map(([name,options])=>{
        const arms=[...Array(9).keys(), ...["guard","gepa","minimum","recent"].map(k=>choice.choices[k])];
        return {t,site:stations.indexOf(name),v:options.map(([h,c])=>arms.map(j=>{
            const [k,d] = options[j];
            return [Number(c<d),h-k,d-c];
        }))};
    }));
    const cases=examples.map(x=>examples.filter(y=>x!==y));
    for(let s=0;s<8;s++)cases.push(examples.filter(x=>x.site!==s));
    for(let j=0;j<5;j++)cases.push(examples.filter(x=>x.t!==j));
    let attempted=0, winChecks=0, eligible=0, feasible=0;
    let survivor=null;
    function strong(path) {
        for (const kept of cases) {
            for(let j=0;j<13;j++) {
                let wins=0,hits=0,gap=0;
                for(const item of kept) {
                    const [w,h,c]=item.v[path[item.side+2*item.t]][j];
                    wins+=w;
                    hits+=h;
                    gap+=c;
                }
                if(2*wins<kept.length || hits<0 || gap<1) return false;
            }
        }
        return true;
    }
    const stride=39;
    const length=243*stride;
    for(let mask=2;mask<256;mask+=2) {
        const sums=Array.from({length:10},()=>Array.from({length:9},()=>new Int32Array(stride)));
        for (const sample of examples) {
            sample.side=(mask>>sample.site)&1;
            const totals=sums[sample.side+2*sample.t];
            for(let r=0;r<9;r++)for(let j=0;j<13;j++){
                const triple=sample.v[r][j];
                for(let k=0;k<3;k++)totals[r][13*k+j]+=triple[k];
            }
        }
        const left=new Int32Array(length);
        const right=new Int32Array(length);
        for(let a=0;a<7;a++)for(let b=a+1;b<8;b++)for(let c=b+1;c<9;c++){
            const ids=[a,b,c];
            left.fill(0);
            right.fill(0);
            for(let p=0;p<243;p++){
                let u=p;
                for(let t=0;t<5;t++){
                    const r=ids[u%3];
                    u=Math.floor(u/3);
                    const x=sums[2*t][r],y=sums[2*t+1][r];
                    for(let k=0;k<stride;k++) {
                        left[p*stride+k]+=x[k];
                        right[p*stride+k]+=y[k];
                    }
                }
            }
            for(let l=0;l<length;l+=stride){
                next: for(let r=0;r<length;r+=stride){
                    attempted++;
                    // Delete any one win and 19 of the other 37 must remain.
                    for(let j=0;j<13;j++) if(left[l+j]+right[r+j]<20)continue next;
                    winChecks++;
                    for(let j=13;j<26;j++) if(left[l+j]+right[r+j]<0)continue next;
                    for(let j=26;j<39;j++) if(left[l+j]+right[r+j]<1)continue next;
                    eligible++;
                    const path=[];
                    let x=l/stride,y=r/stride;
                    for(let t=0;t<5;t++){
                        path.push(ids[x%3],ids[y%3]);
                        x=Math.floor(x/3);
                        y=Math.floor(y/3);
                    }
                    if(strong(path)){
                        feasible++;
                        if(!survivor)survivor={mask,ids,path};
                    }
                }
            }
        }
    }
    if(attempted!==127*84*3**10)throw new Error("two-class coverage");
    return {attempted,winChecks,eligible,feasible,survivor};
}

function analyze(rows) {
    const outcomes=[];
    for(const mode of ["full","one","groups"])for(const key of ["slot","station","period"]) {
        for(const width of [6,9]) outcomes.push(portfolio(rows,mode,key,width));
    }
    const counts=["station","period"].map(kind=>exhaustive(rows,kind));
    for(const item of counts) {
        const chosen=outcomes.filter(x=>x.partition===item.partition);
        if (item.counts.some((record,i)=>record.minimum!==(chosen[i].proof?.menu.length??null))) {
            throw new Error("independent count disagrees");
        }
    }
    const pair=portfolio(rows,"groups",[0,1,0,1,1,1,0,0],9,4);
    const trio=portfolio(rows,"groups",[0,0,0,1,1,1,2,2],9,3);
    const cross=twoClasses(rows);
    if(!pair.proof || !trio.proof || cross.feasible || outcomes[13].proof.menu.length!==3) {
        throw new Error("class boundary");
    }
    const sites=[...new Set(rows.flatMap(x=>Object.keys(x.table)))].sort();
    return {sites,outcomes,counts,pair,trio,cross};
}

console.log(JSON.stringify(analyze(rows),null,2));
