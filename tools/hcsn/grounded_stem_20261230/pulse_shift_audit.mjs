import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

function review(data, replay=null) {
    const check=(test,msg)=>{ if(!test) throw Error(msg) }
    const voices=['awb','kal','kal16'], modes=['plain','gain','fast','slow','white25','fast_white25']
    const ids=['decimal','plain','marked'], names=['correct','wrong','hits','aliases']
    const totals={}; let binary=0, decimal=0
    check(Object.keys(data.observations).length===3,'voices')
    for(const voice of voices) {
        const r=data.observations[voice]
        check(Object.keys(r.conditions).length===6,'conditions')
        binary+=r.binary_samples; decimal+=r.decimal_samples
        if(replay) for(const k of ['binary_samples','decimal_samples']) {
            check(replay.records[voice][k]===r[k],'duration')
        }
        for(const mode of modes) {
            const group=mode==='plain'?'calibration':mode.includes('white')?'noisy':'other'
            check(r.conditions[mode].length===3,'arms')
            for(let i=0;i<3;i++) {
                const arr=r.conditions[mode][i]
                const [c,w,h,a]=arr, digits=i===0?10:2
                check(arr.length===4 && arr.every(n=>Number.isInteger(n)&&n>=0),'count')
                check(c+w<=10 && h<=digits && a<=26-digits,'range')
                if(replay) names.forEach((k,j)=>{
                    check(replay.records[voice].modes[mode][ids[i]][k]===arr[j],'different source')
                })
                const arm=totals[ids[i]]??={}
                for(const g of mode==='plain'?[group]:[group,'shift']) {
                    const item=arm[g]??={conditions:0,passed:0,correct:0,wrong:0,reject:0,hits:0,aliases:0}
                    item.conditions++; item.passed+=Number(c===10 && h===digits && a===0)
                    item.correct+=c; item.wrong+=w; item.reject+=10-c-w; item.hits+=h; item.aliases+=a
                }
            }
        }
    }
    check(binary===34414160&&decimal===7054733,'sample totals')
    for(const [i,expected] of [[0,[0,12,138,54,25,0]],[1,[80,0,70,23,14,1]],[2,[80,0,70,23,0,8]]]) {
        const d=totals[ids[i]].shift
        check([d.correct,d.wrong,d.reject,d.hits,d.aliases,d.passed].every((x,j)=>x===expected[j]),'first console totals')
    }
    return {totals,binary,decimal,ratio:binary/decimal,offlineOnly:true}
}

const primary=JSON.parse(readFileSync(new URL('./pulse_shift_counts.json',import.meta.url),'utf8'))
let replay=null
if(process.argv[2]){
    const input=readFileSync(process.argv[2])
    const hash=createHash('sha256').update(input).digest('hex')
    if(hash!==primary.source_sha256) throw Error('not the original run')
    replay=JSON.parse(input)
}
console.log(JSON.stringify(review(primary,replay)))
