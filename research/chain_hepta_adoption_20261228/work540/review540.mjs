function review(read) {
    const need = (b,k) => { if (!b) throw new Error(k) }
    const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b)
    const close = (a,b) => need(Number.isFinite(a) && Math.abs(a-b)<1e-13,"MSE")
    const mean = xs => xs.reduce((x,y)=>x+y,0)/xs.length
    const times = (n,f) => Array.from({length:n},(_,i)=>f(i))
    const load = n => JSON.parse(read('results/'+n+'.json'))
    const q=load('QUALIFICATION'), seal=load('SEALED_SELECTION')
    const brief = JSON.parse(read("QUALIFICATION_SUMMARY.json"))
    need(q.passed && q.qualification_passed && q.all_training_steps_completed===1600 &&
         q.execution_complete && !q.global_ndu_improvement_claim,"scope")
    need(seal.test_split_loaded===false && seal.all_training_and_qualification_complete &&
         seal.input_manifest_sha256===q.input_manifest_sha256,"seal")
    let cells=0
    function aggregate(row,k) {
        need(row.captures===k && row.windows===17*k && row.window_horizon_mse.length===17*k,"capture size")
        need(row.window_horizon_mse.every(w=>w.length===4 &&
              w.every(x=>Number.isFinite(x) && x>=0 && x<=1)), "windows")
        const names=Object.keys(row.capture_mse)
        need(names.length===k && Object.keys(row.per_capture_horizon_mse).length===k,"size")
        const labels=times(k,j=>{
            const group=row.window_horizon_mse.slice(17*j,17*j+17)
            const vector=times(4,h=>mean(group.map(w=>w[h])))
            const match=names.filter(n=>vector.every((v,i)=>Math.abs(row.per_capture_horizon_mse[n][i]-v)<1e-13))
            need(match.length===1,"capture association")
            close(mean(vector),row.capture_mse[match[0]])
            return match[0]
        })
        need(new Set(labels).size===k,"capture coverage")
        times(4,h=>close(mean(row.window_horizon_mse.map(w=>w[h])),row.per_horizon_mse[h]))
        close(mean(Object.values(row.capture_mse)),row.mse)
        close(mean(row.window_horizon_mse.flat()),row.mse)
        cells+=k*17*4
        return labels
    }
    let batches={},validation=null,selections={},training={}
    need(q.training.length===4,"arms")
    for (const t of q.training) {
        const a=t.kind+"_"+t.seed
        need(equal(t,load(a+"/TRAINING_RESULT")),"training")
        const progress=read("results/"+a+"/TRAIN_PROGRESS.jsonl").trim().split("\n").map(s=>JSON.parse(s))
        need(progress.length===400 && progress.every((r,i)=>r.step===i+1 &&
            Number.isFinite(r.loss) && Number.isFinite(r.unclipped_grad_norm) &&
            r.batch_indices.every(b=>Number.isInteger(b) && b>=0 && b<357)),"progress")
        const ids=progress.map(r=>r.batch_indices)
        if (batches[t.seed]) need(equal(ids,batches[t.seed]),"paired batches")
        batches[t.seed]=ids
        need(t.train_captures===21 && t.train_windows===357 && t.steps_completed===400,"train")
        need(equal(t.checkpoints.map(v=>v.step),[0,50,100,200,400]),"steps")
        for (const v of t.checkpoints) {
            const record=load(a+"/validation_"+String(v.step).padStart(4,"0"))
            need(equal(v,record),"validation record")
            const labels=aggregate(v.validation,7)
            if (validation) need(equal(labels,validation),"validation order")
            validation=labels
        }
        const best=[...t.checkpoints].sort((u,v)=>u.validation.mse-v.validation.mse || u.step-v.step)[0]
        const s=seal.choices[a]
        need(equal(best,t.selected_checkpoint) && best.step===s.step &&
            s.state_dict_digest===best.state_dict_digest && equal(s.checkpoint_identity,best.checkpoint_identity),"choice")
        close(s.validation_mse,best.validation.mse)
        const f=t.qualification
        need(f.passed && f.selected_step===best.step && best.step>0 &&
             f.restored_in_fresh_model_object && !f.restored_in_fresh_os_process &&
             f.reload_max_abs_delta<=1e-6 && f.state_resume_max_abs_delta<=1e-6,"reload")
        selections[a]=best.step
        training[a]=t.actual_gradient_update_seconds
    }
    const test=q.test
    const labels=aggregate(test.copy_last,6)
    need(labels.every(n=>!validation.includes(n)),"capture separation")
    for (const [a,r] of Object.entries(test)) {
        if (a!=="copy_last") need(equal(aggregate(r,6),labels),"paired test order")
    }
    const matrix={}
    for(const k of ["hcsn","mlp"]) {
        const arms=[k+"_2993",k+"_2995"]
        const diff=labels.map(n=>mean(arms.map(a=>test[a].capture_mse[n]))-test.copy_last.capture_mse[n])
        const short=q.capture_comparisons[k]
        need(equal(short,brief.capture_comparisons[k]),"summary")
        labels.forEach((n,i)=>close(diff[i],short.per_capture_seed_averaged_mse_difference[n]))
        close(mean(diff),short.mean_mse_difference_vs_copy)
        need(diff.filter(x=>x<0).length===short.better_captures,"wins")
        const bySeed=arms.map(a=>test[a].mse)
        const h=times(4,i=>mean(arms.map(a=>test[a].per_horizon_mse[i])))
        matrix[k]={mse:mean(bySeed),bySeed,relativeDrop:1-mean(bySeed)/test.copy_last.mse,
            wins:short.better_captures,captureDelta:diff,byHorizon:h,
            meanTrainSeconds:mean(arms.map(a=>training[a])),
            meanInferenceSeconds:mean(arms.map(a=>test[a].inference_seconds))}
    }
    const paired=matrix.hcsn.captureDelta.map((x,i)=>x-matrix.mlp.captureDelta[i])
    const leaveOneOut=paired.map((_,i)=>mean(paired.filter((_,j)=>j!==i)))
    const windowDeltas=times(102,i=>mean([2993,2995].map(seed=>
        mean(test["hcsn_"+seed].window_horizon_mse[i])-mean(test["mlp_"+seed].window_horizon_mse[i]))))
    close(mean(paired),mean(windowDeltas))
    return {scalarMSEs:cells,steps:1600,selected:selections,captureOrder:labels,models:matrix,
       copy:test.copy_last.mse,velocity:test.clipped_constant_velocity.mse,
       hcsnMinusMlp:paired,mlpBetterCaptures:paired.filter(x=>x>0).length,
       mlpBetterWindows:windowDeltas.filter(x=>x>0).length,
       hindsightOnly:{captureGainVsMlp:mean(paired.map(x=>Math.max(0,-x))),
           windowGainVsMlp:mean(windowDeltas.map(x=>Math.max(0,-x))),
           captureGainFraction:mean(paired.map(x=>Math.max(0,-x)))/matrix.mlp.mse},
       leaveOneOut:[Math.min(...leaveOneOut),Math.max(...leaveOneOut)],
       trainSecondsRatio:matrix.hcsn.meanTrainSeconds/matrix.mlp.meanTrainSeconds,
       inferenceSecondsRatio:matrix.hcsn.meanInferenceSeconds/matrix.mlp.meanInferenceSeconds,
       crossProcessRestoration:false,independentAcceptance:false}
}
function controls(read) {
    const labels=[]
    for (const [name,expected,alter] of [
        ["step mismatch","progress",x=>{x[0].step=0}],
        ["wrong choice","choice",x=>{x.choices.hcsn_2993.step=0}],
        ["changed validation value","validation record",x=>{x.validation.mse+=0.01}],
        ["window drift","capture association",x=>{x.test.copy_last.window_horizon_mse[0][0]+=0.01}],
        ["wrong training count","scope",x=>{x.all_training_steps_completed=0}],
        ["incorrect summary wins","summary",x=>{x.capture_comparisons.mlp.better_captures=0}]
    ]) {
        const path={
            "progress":"results/hcsn_2993/TRAIN_PROGRESS.jsonl",
            "choice":"results/SEALED_SELECTION.json",
            "validation record":"results/hcsn_2993/validation_0050.json",
            "summary":"QUALIFICATION_SUMMARY.json"
        }[expected] || "results/QUALIFICATION.json"
        const rows=path.endsWith(".jsonl")
        const src=read(path)
        const obj=rows ? src.trim().split("\n").map(x=>JSON.parse(x)) : JSON.parse(src)
        alter(obj)
        const changed=rows ? obj.map(x=>JSON.stringify(x)).join("\n")+"\n" : JSON.stringify(obj)
        let error=null
        try { review(n=>n===path ? changed : read(n)) } catch (e) { error=e.message }
        if (error!==expected) throw new Error(name+" "+error)
        labels.push(name)
    }
    return labels
}
export {review,controls}
