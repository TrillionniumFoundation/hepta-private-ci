'use strict';
// Optional --fixture reconstructs bytes from the frozen vocabulary for a source-level test.
// Input files are never edited. The external form is only a readback identity check.
const K=require('./knowledge_bank.cjs'),T=require('./knowledge_typed.cjs');
const A=require('./joint_adapter.cjs'),fs=require('node:fs'),crypto=require('node:crypto');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const L=require('./joint_physical.json'),R=require('./joint_typed.json');
const file=k=>fs.readFileSync(__dirname+'/'+k,'utf8');
const F=file('knowledge_facts.txt'),E=file('knowledge_typed.txt');
const b=T.extend(K,F,E);
function check(value,label){if(!value)throw Error(label)}
function fail(action,message){
    try{action()}catch(e){check(e.message===message,'wrong error '+e.message);return message}
    throw Error('missing error '+message);
}
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
function test(input){
    const old=sha(input),wire=new Int8Array(input);
    check(old===R.read&&same(wire,b.out)&&sha(b.table)===L.read,'source bytes');
    const direct=fail(()=>K.system(F,wire),'physical read mismatch');
    const raw=A.twoHops(wire);
    check(raw.count===315&&raw.digest!==L.revisits.digest,'old untyped hops');
    const view=A.open(wire),data=view.report,legacy=view.legacyBytes();
    check(old===data.raw&&same(legacy,b.table)&&sha(legacy)===data.legacy,'exact legacy projection');
    check(data.old.digest===L.revisits.digest&&data.old.count===L.revisits.count,'second-hop identity');
    let mismatches=0,empty=0;
    for(let i=1;i<=K.H;i++)for(let r=0;r<7;r++){
        const eligible=b.lex[i]?.type===K.DOMAIN[r],v=K.decode(wire,i,r);
        const recovered=K.decode(legacy,i,r);
        check(recovered===(eligible?v:0),'not copied or blanked');
        empty+=Number(eligible&&!recovered);
        if(K.traverse(b.lex,b.table,i,[r])!==K.traverse(b.lex,legacy,i,[r]))mismatches++;
    }
    check(mismatches===0&&empty===10,'one-step regression');
    const country='What is the capital of Georgia?',state='Name the capital of the state of Georgia?';
    const p=view.predictLegacy(country),q=view.askTyped(state);
    check(b.lex[p.full]?.aliases.includes('Tbilisi')&&q.includes('Atlanta'),'separate Georgia');
    check(view.predictLegacy(state).full===0&&!view.askTyped(country).length,'no cross-route fallback');
    const merged=b.lex.map((x,i)=>x||(b.fresh[i]?{aliases:b.fresh[i].aliases,
        type:b.fresh[i].kind==='area'?'country':'city'}:null));
    check(K.reader(merged)(country)===null,'merged ambiguity');
    let typed=0,wrong=0;
    for(const line of E.trim().split(/\r?\n/)){
        const [code,area,capital]=line.split('|'),seat=capital.split('/')[0];
        const label=code==='US'?'state':['Northwest Territories','Nunavut','Yukon'].includes(area)?'territory':'province';
        const prompts=t=>['Name the capital of the '+t+' of '+area+'?',
            seat+' is the capital of what '+t+'?',
            'Which country contains the '+t+' of '+area+'?'];
        const answers=[seat,area,code==='US'?'United States':'Canada'];
        prompts(label).forEach((v,i)=>{check(view.askTyped(v).includes(answers[i]),'typed answer');typed++});
        for(const t of ['state','province','territory'])if(t!==label)
            for(const query of prompts(t)){check(!view.askTyped(query).length,'wrong role');wrong++}
    }
    check(typed===189&&wrong===378,'type denominator');
    const rejected={};
    function reject(label,raw,why){
        const checksum=ArrayBuffer.isView(raw)?sha(raw):null;
        rejected[label]=fail(()=>A.open(raw),why);
        if(checksum)check(sha(raw)===checksum,'mutation on rejection');
    }
    const locate=(kind,name)=>b.fresh.findIndex(x=>x?.kind===kind&&x.aliases.includes(name));
    const ga=locate('area','Georgia'),fl=locate('area','Florida');
    const g=K.decode(wire,ga,0),f=K.decode(wire,fl,0);
    const countryId=b.lex.findIndex(x=>x?.type==='country'&&x.code==='US');
    const blank=b.lex.findIndex((x,i)=>x?.type==='country'&&K.decode(wire,i,0)===0);
    const city=K.decode(wire,countryId,0);
    const spare=b.lex.findIndex((x,i)=>i>0&&!x&&!b.fresh[i]);
    function changed(items){
        const v=wire.slice();
        for(const [i,r,x] of items)v.set(K.word(x),K.offset(i,r));
        return v;
    }
    reject('missing',null,'wire type');
    reject('wide',Int16Array.from(wire),'wire type');
    reject('short',wire.slice(1),'wire length');
    reject('long',new Int8Array(wire.length+1),'wire length');
    const bad=wire.slice();bad[K.offset(ga,0)]*=-1;
    reject('parity',bad,'bad codeword');
    reject('unused',changed([[spare,0,g]]),'unassigned position');
    reject('crossType',changed([[ga,0,countryId]]),'typed target');
    reject('oldTarget',changed([[countryId,0,g]]),'old target');
    reject('oldHole',changed([[blank,0,city]]),'legacy identity');
    reject('deletedOld',changed([[countryId,0,0]]),'legacy identity');
    reject('jointMissing',b.table,'joint identity');
    // A same-type permutation preserves counts, tags and bidirectionality.
    reject('coherentSwap',changed([[ga,0,f],[fl,0,g],[g,1,fl],[f,1,ga]]),'joint identity');
    const padded=new Uint8Array(input.length+6);padded.set(input,3);
    const sub=A.open(padded.subarray(3,3+input.length));
    check(sub.report.raw===data.raw,'view offset');
    legacy.fill(0);q.length=0;p.full=0;padded.fill(0);
    check(sha(view.legacyBytes())===L.read&&sha(sub.legacyBytes())===L.read&&
          view.askTyped(state)[0]==='Atlanta'&&view.predictLegacy(country).full===881,'defensive copy');
    check(sha(input)===old&&sha(wire)===old,'source changed');
    return {direct,raw,projected:data,oldPaths:K.H*7,mismatches,empty,
        georgia:['Tbilisi','Atlanta'],mergedAmbiguous:true,typed,wrongTypeRejected:wrong,rejected};
}
module.exports=test;
if(require.main===module){
    check(process.argv.length===3,'pass INPUT_TYPED_READ or --fixture');
    const source=process.argv[2],fixture=source==='--fixture';
    const load=()=>fixture?b.out:new Uint8Array(fs.readFileSync(source));
    const start=load(),report=test(start);
    check(sha(load())===report.projected.raw,'source reread');
    console.log(JSON.stringify({input:fixture?'reconstructed':'file',report}));
}
