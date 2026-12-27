// Endpoint-only cross-check. No upstream modules or per-world data.
import {readFileSync} from "node:fs";
import {join} from "node:path";

const places=180;
const scale=10n**BigInt(places);
function scaled(s) {
    const m=/^(\d+)(?:\.(\d+))?(?:E([+-]?\d+))?$/.exec(s);
    if (!m) throw Error("expected nonnegative decimal");
    const frac=m[2]??"";
    const e=places-frac.length+Number(m[3]??0);
    if (e<0) throw Error("precision beyond fixed panel");
    return BigInt(m[1]+frac)*10n**BigInt(e);
}
function unit(x) {
    if(x<=0n) throw Error("nonpositive operand");
    return 10n**BigInt(Math.max(x.toString().length-80,0));
}
function low(x) { if(x===0n) return 0n; const u=unit(x); return (x/u)*u; }

function cross(stats) {
    const report={};
    for (const row of stats.coordinates) {
        const k=row.coordinate+"/"+row.law;
        if (k in report) throw Error("duplicate coordinate");
        const a=row.component_lower.map(scaled);
        const n=BigInt(a.length), cut=10000n*scale;
        const expected=scaled(row.mixture_lower);
        if (n!==(row.coordinate==="tail"?6n:7n) || !a.every(x=>x>0n&&x<=n*cut))
            throw Error("component length or range");
        const exactSum=a.reduce((s,v)=>s+v,0n);
        const once=low(exactSum/n);
        let passed=0, smallestFailure=a.length;
        for (let omitted=0; omitted<2**a.length; omitted++) {
            let total=0n, missing=0;
            for (let i=0; i<a.length; i++) {
                if (omitted>>i&1) missing++;
                else total=low(total+a[i]);
            }
            const actual=low(total/n);
            if (omitted===0 && (actual!==expected || actual*n>exactSum ||
                (actual>=cut)!==row.passed)) throw Error("endpoint disagreement "+k);
            if (actual>=cut) passed++;
            else smallestFailure=Math.min(smallestFailure,missing);
        }
        report[k]=[Number((once-expected)/unit(expected)),smallestFailure,passed];
    }
    if (Object.keys(report).length!==10) throw Error("incomplete panel");
    return report;
}

const raw=readFileSync(join(process.argv[2],"STATISTICS.public.json"),"utf8");
console.log(JSON.stringify(cross(JSON.parse(raw))));
