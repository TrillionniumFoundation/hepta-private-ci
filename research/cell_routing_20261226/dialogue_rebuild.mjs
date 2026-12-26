// Independent loader for the locked public call timing experiment. No model or text export.
import {readFileSync,existsSync} from "node:fs"
import {join} from "node:path"
import {createHash} from "node:crypto"
import {gunzipSync} from "node:zlib"
import {pathToFileURL} from "node:url"

function batch(dialogues,train,catalog,hash) {
    const topics = [
    "yes yeah yep sure okay ok correct right fine perfect great sounds",
    "no not never don won isn can t nope wrong",
    "please need want would like looking help",
    "what how why where when who which could can",
    "more else other another different alternatives instead",
    "thanks thank goodbye bye appreciate all done",
    "any anything doesn matter preference whatever either",
    "first second third last one two three four five people person",
    "it that this those them option ones same",
    "confirm confirmed confirmation proceed ahead continue go",
    "find search check show available availability get list recommend",
    "book booking reserve reservation purchase buy order schedule appointment",
    "cancel change update reschedule return refund exchange modify",
    "price much cost expensive money cheap cheapest budget dollar dollars free",
    "day date tomorrow today tonight week weekend monday tuesday wednesday thursday friday saturday sunday",
    "time am pm morning afternoon evening night arrive arrival leave departure",
    "place address location city near area destination from to between",
    "number name email phone id account code zip",
    "flight travel ticket airport train bus car hotel restaurant room",
    "need required information details provide tell give specify",
    "found have here there offer matches options available",
    "sorry cannot unable failed unfortunately nothing try"
].map(s=>s.split(" "))
    const table = Uint32Array.from({length:256},(_,i)=>{
        let r=i
        for (let j=0;j<8;++j) r=(r>>>1)^((r&1)?0xedb88320:0)
        return r
    })
    function bucket(s) {
        let v=-1
        for(let j=0;j<s.length;++j) v=(v>>>8)^table[(v^s.charCodeAt(j))&255]
        return (~v)&32767
    }
    const tokens = s=>s.toLowerCase().match(/[a-z]+|[0-9]+/g)||[]
    function side(s,words) {
        const present = new Set(words)
        return [s.includes("?"),words.some(w=>/^[0-9]/.test(w)),
                ...topics.map(g=>g.some(w=>present.has(w)))]
    }
    const bytes = []
    function pair(v) {
        if (!Number.isInteger(v)||v<0||v>65535) throw Error("extent")
        bytes.push(v&255,v>>>8)
    }
    const seen = new Set()
    for(const row of dialogues) {
        const id=row.dialogue_id
        if (seen.has(id)) throw Error("duplicate")
        seen.add(id)
        const held = BigInt("0x"+hash("edges-v1/"+id).hex)%5n===0n
        const anchor = train.indexOf(row.turns[0].frames[0].service)
        let calls=0,turns=0,prev=""
        if (!row.turns.length || row.turns.length%2) throw Error("pairs")
        bytes.push(anchor+1,Number(held))
        pair(row.turns.length/2)
        for(let j=0;j<row.turns.length;j+=2) {
            const user=row.turns[j],sys=row.turns[j+1]
            if (user.speaker!=="USER"||sys.speaker!=="SYSTEM") throw Error("turn")
            const u=user.utterance,a=tokens(u),b=tokens(prev)
            const bits=[...[1,2,3,4,6,9].map(n=>turns>=n),...[1,2,3].map(n=>calls>=n),
                        ...[2,4,8,16].map(n=>a.length>=n),...[5,12,22].map(n=>b.length>=n),
                        ...side(u,a),...side(prev,b)]
            if (bits.length!==64) throw Error("width")
            for(let k=0;k<64;k+=8) {
                let mask=0
                for(let h=0;h<8;++h) if(bits[k+h]) mask|=1<<h
                bytes.push(mask)
            }
            const keys = new Set([32768])
            for(const [pre,words] of [["u:",a],["a:",b]]) {
                for(let k=0;k<words.length;++k) {
                    keys.add(bucket(pre+words[k]))
                    if (k) keys.add(bucket(pre+words[k-1]+" "+words[k]))
                }
            }
            pair(keys.size)
            for (const k of [...keys].sort((x,y)=>x-y)) pair(k)
            if (!sys.frames.length || sys.frames.some(f=>!catalog.includes(f.service))) throw Error("catalog")
            const y=Number(sys.frames.some(f=>f.service_call && Object.keys(f.service_call).length))
            bytes.push(y,Number(sys.frames.every(f=>train.includes(f.service))))
            calls+=y
            ++turns
            prev=sys.utterance
        }
    }
    return Uint8Array.from(bytes)
}

function panel(series,positions,nonzero) {
    const x = new Uint8Array(65*positions)
    const y = new Uint8Array(positions)
    const source = new Int32Array(positions)
    const held = new Int32Array(positions)
    const group = new Int32Array(positions)
    const known = new Int32Array(positions)
    const indices = new Int32Array(nonzero)
    const indptr = new Int32Array(positions+1)
    let row=0,word=0,episode=0
    for (const v of series) {
        let at=0
        function pair() {
            const n = v[at]|v[at+1]<<8
            at+=2
            return n
        }
        while(at<v.length) {
            const task=v[at++]-1,flag=v[at++],n=pair()
            for(let h=0;h<n;++h) {
                group[row]=episode
                source[row]=task
                held[row]=flag
                for(let j=0;j<8;++j) {
                    const b=v[at++]
                    for(let t=0;t<8;++t) x[65*row+8*j+t]=(b>>t)&1
                }
                x[65*row+64]=1
                const count=pair()
                for(let j=0;j<count;++j) indices[word++]=pair()
                indptr[row+1]=word
                y[row]=v[at++]
                known[row]=v[at++]
                ++row
            }
            ++episode
        }
        if (at!==v.length) throw Error("length")
    }
    if (row!==positions||word!==nonzero) throw Error("totals "+row+"/"+word)
    return {x,y,source,held,group,known,indices,indptr}
}

export function hash(s,git=false) {
    const buf=typeof s==="string"?Buffer.from(s):Buffer.from(s.buffer,s.byteOffset,s.byteLength)
    const h=createHash(git?"sha1":"sha256")
    if (git) h.update("blob "+buf.length+"\0")
    return {hex:h.update(buf).digest("hex"),bytes:buf.length}
}

const local = f=>readFileSync(new URL(f,import.meta.url),"utf8")
const manifest = local("dialogue_sources.json")
if (hash(manifest).hex!=="9d42818b25d65fd79b4545fef9feffd9967b6707ff18ac187eb93e30a1bc50d3")
    throw Error("unexpected manifest")
const inputs = JSON.parse(local("dialogue_inputs.json"))
const test = JSON.parse(local("dialogue_results.json"))
const {objects} = JSON.parse(manifest)

export function getPanel(root,split) {
    if (!["train","dev","test"].includes(split)) throw Error("unknown split")
    function read([name,size,sha]) {
        const file=join(root,name)
        const bytes=existsSync(file)?readFileSync(file):gunzipSync(readFileSync(file+".gz"))
        if(bytes.length!==size||hash(bytes,true).hex!==sha) throw Error("input identity")
        return JSON.parse(bytes.toString("utf8"))
    }
    const names = k=>read(objects.find(([p])=>p===k+"/schema.json")).map(s=>s.service_name).sort()
    const catalog=names(split),train=names("train")
    const pieces=[]
    const ids=new Set()
    for(const job of objects) {
        if(!job[0].startsWith(split+"/dialogues_")) continue
        const rows=read(job)
        for(const row of rows) {
            if(ids.has(row.dialogue_id)) throw Error("duplicate id")
            ids.add(row.dialogue_id)
        }
        pieces.push(batch(rows,train,catalog,hash))
    }
    const n=split==="test"?test.methods.wide.all.n:inputs[split].positions
    const words=(pieces.reduce((s,x)=>s+x.length,0)-ids.size*4-n*12)/2
    const d=panel(pieces,n,words)
    const digests=split==="test"?test.inputs:inputs[split].digests
    for(const k of Object.keys(d)) {
        if(hash(d[k]).hex!==digests[k]) throw Error("prior array mismatch "+k)
    }
    return d
}

export function summary(d) {
    return {positions:d.y.length,dialogues:d.group.at(-1)+1,nonzero:d.indices.length,
            digests:Object.fromEntries(Object.keys(d).map(k=>[k,hash(d[k]).hex]))}
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
    const out={}
    for(const split of ["train","dev","test"]) out[split]=summary(getPanel(process.argv[2],split))
    console.log(JSON.stringify(out,null,2))
}
