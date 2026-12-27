// Run in a controller providing {start, read}, only on designated runtime aliases.
// Handles are configured at invocation and never copied into the aggregate result.
async function relay(api, aliases, source, runId) {
    if (new Set(aliases).size !== 3 || !runId) throw Error("three distinct runtimes and run key required");
    const sizes = [256, 1024, 4096];
    const calls = [];
    const jsonSize = value => {
        const s = JSON.stringify(value);
        let n = 0;
        for (const c of s) {
            const k = c.codePointAt(0);
            n += k < 128 ? 1 : k < 2048 ? 2 : k < 65536 ? 3 : 4;
        }
        return n;
    };
    async function invoke(kind, fields, label) {
        const before = Date.now();
        const r = await api[kind](fields);
        calls.push({kind, label, ms:Date.now()-before,
                    request_bytes:jsonSize(fields), observed_response_bytes:jsonSize(r.content)});
        if (r.isError) throw Error("runtime tool failed "+label);
        return JSON.parse(r.content[0].text);
    }
    async function job(i, fields) {
        const label = fields.action + i;
        const before = Date.now();
        const stdin = "import sys\nsys.argv.append(" + JSON.stringify(JSON.stringify(fields)) + ")\n" + source;
        const start = await invoke("start", {
            host:aliases[i], executable:"/usr/bin/python3", args:["-B","-"],
            idempotency_key:runId+"-"+label, timeout_seconds:30, stdin
        },label);
        if (!start.job?.id) throw Error("launch failed "+label);
        let text = "";
        let offset = 0;
        for (let j=0; j<8; j++) {
            const part = await invoke("read", {
                host:aliases[i], job_id:start.job.id, stdout_offset:offset, stderr_offset:0, limit:16384
            },label);
            if (part.stderr.size) throw Error("remote fixture failed "+label);
            text += part.stdout.text;
            offset = part.stdout.next_offset;
            if (part.stdout.eof && text.endsWith("\n")) {
                const data = JSON.parse(text);
                data.reused = Boolean(start.reused);
                data.stdout_bytes = offset;
                data.controller_ms = Date.now()-before;
                return data;
            }
        }
        throw Error("incomplete synthetic fixture "+label);
    }
    const begin = Date.now();
    const send = await Promise.all([0,1].map(slot=>job(slot,{action:"send",slot})));
    const emitted = Date.now();
    const receive = await job(2,{action:"receive",packets:send.map(v=>v.data)});
    const delivered = Date.now();
    const verify = await Promise.all([0,1].map(slot=>job(slot,{action:"verify",slot,receipt:receive.acks[slot]})));
    const finish = Date.now();
    const elapsed = finish-begin;
    const original = 4*sizes.reduce((a,b)=>a+b);
    if (verify.some(v=>v.confirmed!==6) || receive.frames!==12 || !elapsed ||
        send.reduce((n,v)=>n+v.binary,0)!==receive.binary_in ||
        verify.reduce((n,v)=>n+v.binary,0)!==receive.binary_out) throw Error("relay mismatch");
    const encoded = send.reduce((n,v)=>n+v.data.length,0)+receive.acks.reduce((n,v)=>n+v.length,0);
    for (const v of send) delete v.data;
    delete receive.acks;
    return {send,receive,verify,calls,original,encoded,elapsed_ms:elapsed,
            phases_ms:[emitted-begin,delivered-emitted,finish-delivered],
            payload_bytes_per_second:Math.floor(1000*original/elapsed)};
}
