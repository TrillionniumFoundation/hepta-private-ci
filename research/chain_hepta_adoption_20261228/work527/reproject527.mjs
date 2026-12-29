function project(read, head, entries) {
    const check = ok => { if (!ok) throw Error('record mismatch') }
    const same = (x,y) => JSON.stringify(x) === JSON.stringify(y)
    const from = path => JSON.parse(read(path))
    const hia = k => from('hia_budget_chain_20261229/'+k+'.json')
    const c = hia('actual/chain/CHAIN_RESULT')
    const d = hia('actual/chain/DERIVATION')
    const original = hia('inputs/HIA_WORKLOAD')
    const out = {head, program:c.elf_sha256, order:c.carry_lane, training:c.training_steps, rows:[], sources:{}}
    check(c.all_passed && c.carry_lane==='baseline' && d.actual_returned_values_used)
    for (const group of ['early','late']) {
        const a=hia('provider/'+group+'/MEASUREMENT')
        const work=hia('actual/chain/'+group.toUpperCase()+'_WORKLOAD')
        const n=group==='early'?20:80
        check(a.planned_workload_complete && work.warmup_iterations===0 && work.repetitions===1 && work.cases.length===n)
        const lanes=['baseline','candidate']
        const reports=lanes.map(lane=>{
            const z=a.native_runs[lane].normal.report
            check(z.artifact_sha256===c.elf_sha256 && z.planned_cases===n && z.measured_calls===n && z.complete &&
                  z.completed_cases===n && z.repetitions===1 && z.warmup===0 && z.observations.length===n)
            return z
        })
        out[group]=work.cases.map((r,i)=>{
            const j=group==='early'?5*i:5*Math.floor(i/4)+1+i%4
            check(r.function==='remaining' && same(r.arguments,original.cases[j].arguments) && r.expected.status==='returned')
            check(same(r.arguments,a.observations[i].arguments))
            const values=reports.map((run,k)=>{
                const y=run.observations[i],lane=lanes[k]
                check(y.status==='returned' && !y.mismatch && y.values.length===1)
                check(y.values[0]===c[group+'_values'][lane][i] && same(a.observations[i][lane+'_native'].values,y.values))
                return y.values[0]
            })
            return [j,r.arguments,r.expected.values[0],...values]
        })
    }
    out.rows=d.records.map(r=>[r.plan_index,r.policy_index,r.units,r.target,r.original_case_index,
        r.actual_early_observation_index,r.actual_early_returned,r.late_budget_input,r.late_spend,r.independently_expected_return])
    out.map=hia('inputs/HIA_CASE_MAP').map(m=>[m.policy_index,m.units,m.case_start,m.case_count,m.early_returned_carry,m.late_returned])
    const videoRoot='natural_inputs/video_prediction/actual_rog_v1/results/'
    const video=from(videoRoot+'AGGREGATE.json')
    const metric=v=>[v.mse,v.windows,Object.values(v.per_capture).map(row=>[row.windows,row.mse]),v.per_horizon.map(row=>row.mse)]
    const scores=t=>Object.fromEntries(Object.entries(t).map(([k,v])=>[k,metric(v)]))
    out.video={ref:scores(video.baselines.test),rows:video.runs.map(r=>{
        const q=from(videoRoot+r.kind+'.qualification.json')
        check(q.checkpoint_sha256===r.checkpoint.sha256 && q.subset_sha256===video.subset_sha256)
        return {name:r.kind,history:r.validation_history.map(h=>[h.step,metric(h.validation)]),step:r.selected_step,
            effects:scores(r.test),trained:r.selected_parameter_changes.all_active_groups_updated,gradient:q.input_gradient_squared_l2,
            gates:q.gates,passed:q.passed,weights:q.checkpoint_sha256,windows:r.train_window_presentations}
    })}
    out.sources=Object.fromEntries(entries.map(([name,sha,size])=>[name.split('/').slice(2).join('/'),[sha,size]]))
    return JSON.stringify(out)+'\n'
}
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {join} from 'node:path'
const entries=[
  [
    "experiments/multimodal_output_portfolio/forward_process_interface_20261229/actual_budget_rog_v1/QUALIFICATION.json",
    "7c273cd26c86714f9e91beb1a1cf503efc1b1f23",
    77929
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/actual/chain/CHAIN_RESULT.json",
    "da650373b96469d3424aa0ed876b7bd2375abb8f",
    6808
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/actual/chain/DERIVATION.json",
    "2e38cb365f6b486718f86078f3c5109be4d87ca0",
    31869
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/actual/chain/EARLY_WORKLOAD.json",
    "f1936a9ab5a5437cc724738f298960ae79260b1d",
    4874
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/actual/chain/LATE_WORKLOAD.json",
    "a604f0496c4fdadbcf582d0726db46b1ca797239",
    18869
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/inputs/HIA_CASE_MAP.json",
    "7f1d1fdd16308daf56f485b5e456e3f4e23262b0",
    3946
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/inputs/HIA_WORKLOAD.json",
    "28200c937945fc060a44856a1dc48458006f49f5",
    23634
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/provider/early/MEASUREMENT.json",
    "01601c0d401d973fba9669634ea2e403ac1c42fc",
    78109
  ],
  [
    "experiments/multimodal_output_portfolio/hia_budget_chain_20261229/provider/late/MEASUREMENT.json",
    "bc8cbf32731431d05e168a1b0e5970773fbb7f9f",
    297699
  ],
  [
    "research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/actual_rog_v1/results/AGGREGATE.json",
    "70efbbba35f6702afbf1f0377bf318d1f13dc660",
    138098
  ],
  [
    "research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/actual_rog_v1/results/hcsn_state.qualification.json",
    "9d696b37131a4ec90d2060bfb1cbe305d491b5e0",
    4161
  ],
  [
    "research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/actual_rog_v1/results/mlp.qualification.json",
    "fbc39236217ef2ba6fc7eef587fe0c160faefa8a",
    3614
  ]
]
const files=new Map()
for(const [name,digest,size] of entries){
    const body=readFileSync(join(process.argv[2],name))
    const oid=createHash('sha1').update('blob '+body.length+'\0').update(body).digest('hex')
    if(oid!==digest || body.length!==size)throw Error('input '+name)
    files.set(name.split('/').slice(2).join('/'),body.toString('utf8'))
}
process.stdout.write(project(k=>files.get(k),'a8119162d689c9b5ee950ff85bad29226a501c78',entries))
