function audit(prior, read, digest, bytes) {
  const root='experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229/'
  const priorRoot=root+'source_history/v1/science_repo/'
  const index=prior.source
  function requireThat(b){if(!b)throw Error('source or scope mismatch')}
  for(const [k,h] of Object.entries(index))requireThat(digest(read(k))===h)
  const json=n=>JSON.parse(read(root+n))
  const priorSnapshot=JSON.parse(read(priorRoot+root+'SOURCE_FREEZE.json'))
  const snapshot=json('SOURCE_FREEZE.json')
  const protocol=json('PRE_RUN_PROTOCOL.json')
  const aggregate=json('actual_colab_v2/RESULT_SUMMARY.json')
  const receipt=json('actual_colab_v2/ARTIFACT_REVIEW.json')
  requireThat(snapshot.previous_freeze_sha256===index[priorRoot+root+'SOURCE_FREEZE.json'])
  requireThat(priorSnapshot.scientific_sources[root+'controller.py']===index[priorRoot+root+'controller.py'])
  requireThat(index[root+'SOURCE_FREEZE.json']===aggregate.source_freeze_sha256)
  for(const [k,v] of Object.entries(snapshot.scientific_sources))requireThat(index[k]===v)
  for(const [k,v] of Object.entries(receipt.source_files)){
    requireThat(index[k]===v.sha256 && bytes(read(k))===v.bytes)
    requireThat(receipt.zip_members['source/'+k].sha256===v.sha256)
  }
  const groups=aggregate.group_records
  for(const [k,v] of Object.entries(protocol.expected_group_records))requireThat(groups[k]===v)
  requireThat(Object.values(groups).reduce((a,b)=>a+b,0)===aggregate.records)
  requireThat(aggregate.records===protocol.expected_total_records && aggregate.individual_cases===protocol.expected_individual_cases)
  requireThat(!aggregate.natural_quality_evaluated && !aggregate.ndu_solver_used && !aggregate.training_steps && !aggregate.optimizer_steps)
  return {rehashed:Object.keys(index).length,science:Object.keys(snapshot.scientific_sources).length,
    artifactIndex:Object.keys(receipt.source_files).length,rawCasesReplayed:0,reportedRecords:aggregate.records,
    reportedCases:aggregate.individual_cases,reportedNaturalQuality:aggregate.natural_quality_evaluated,
    reportedNduSolver:aggregate.ndu_solver_used,reportedOptimizerSteps:aggregate.optimizer_steps}
}
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const read=p=>readFileSync(p,'utf8')
const prior=JSON.parse(read(new URL('../../../research/hcsn_strong_anchor_20261229/PRE_RUN.json',import.meta.url)))
console.log(JSON.stringify(audit(prior,read,x=>createHash('sha256').update(x).digest('hex'),x=>Buffer.byteLength(x)),null,2))
