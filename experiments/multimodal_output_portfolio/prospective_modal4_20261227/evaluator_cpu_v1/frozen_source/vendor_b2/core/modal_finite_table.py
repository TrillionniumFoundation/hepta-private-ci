"""Bounded complete hard-output table, with target release only after closure.

Two input rows are fixed by an external cohort/source admission. This module
has no file/path/model/target lookup. A separately reviewed target-reader ABI
must be bound before science; the supplied callback is not a permission grant.
"""
import hashlib
import json
import re
import natural400_media as media
import modal_execution as execution
import visible_modal_critic as critic
import modal_actuators as actuator
import modal_path_budget as path_budget
from modal_recording import cost,codec_hooks

PROFILE='natural400.modal4.finite-hard-table.source.v1'
STATIC_KEYS=tuple(('static',m) for m in range(16))
PAID_KEYS=tuple(('paid',m,s) for m in range(4) for s in (-1,1))
KEYS=STATIC_KEYS+PAID_KEYS


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
                                    ensure_ascii=True,allow_nan=False).encode()).hexdigest()


def generate_row(base,owner,critic_owner,embedding,packet,kernel,*,inverse_temperature,recorder):
    """Actual root +8 physical endpoints,24 complete four-modal bundles.

    All16 static subsets use four already-computed root modal returns; all24
    bundles undergo full original composition/serialization/decoder checks.
    The8 conditional endpoints are counterfactual enumeration, not8 online
    actions charged as one path. Every actual operation remains in the ledger.
    """
    before=dict(recorder.reserved)
    root=execution.prepare_root(base,owner,embedding,packet,recorder=recorder)
    common=execution.common_static(base,owner,packet,root,recorder=recorder)
    k=len(actuator.selected_positions(packet,0,0))
    budget_before=path_budget.view_from_actual_prefix(before,dict(recorder.reserved),k)
    allowed=path_budget.allowed(budget_before,k)
    recorder.snapshot('modal.visible_critic_budget_before',budget_before)
    critic_return=recorder.call('modal.visible_critic',cost(critic=1,scalar_multiply=115,
        scalar_add=115,sigmoid=5),critic.forward,base,owner,critic_owner,packet,common['frame'],budget_before)
    policy=recorder.call('modal.visible_policy',cost(routing_policy=1),critic.soft_policy,
        critic_return,allowed,inverse_temperature=inverse_temperature)
    critic.validate_policy(policy,critic_return['identity'])
    statics=execution.static_subsets(base,owner,packet,common,recorder=recorder)
    frames={('static',m):statics[m] for m in range(16)}
    for m in range(4):
        for s in (-1,1):
            frames['paid',m,s]=execution.paid_branch(base,owner,packet,common['frame'],kernel,m,s,
                                                   block_index=0,recorder=recorder)
    emitted={key:execution.emit(base,owner,packet,frames[key],recorder=recorder) for key in KEYS}
    payloads=[]
    for key in KEYS:
        item=emitted[key]
        if item['frame_identity']!=frames[key].identity:raise ValueError('Complete source/output binding')
        for mode,raw in enumerate(item['emitted']['payloads']):
            payloads.append({'key':key,'mode':mode,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    metadata={'profile':PROFILE,'packet_identity':packet.identity,'base_identity':base.identity,
        'actuator_identity':owner.identity,'source_manifest_sha256':owner.source_manifest_sha256,
        'kernel_identity':kernel.source_id,'frame_identities':tuple((key,frames[key].identity) for key in KEYS),
        'critic_owner_identity':critic_owner.identity,'critic_return_identity':critic_return['identity'],
        'policy_identity':policy['identity'],'budget_prefix_identity':_digest(budget_before),
        'complete_return_receipts':tuple(emitted[key]['complete_return_receipt'] for key in KEYS),
        'payloads':tuple(payloads),'bundles':24,'payload_count':96,'target_reads':0}
    receipt=recorder.snapshot('modal.complete_row_generation_seal',metadata)
    return {'packet':packet,'root':root,'common_static':common,'frames':frames,'emitted':emitted,
            'critic_return':critic_return,'policy_return':policy,
            'metadata':metadata,'identity':_digest(metadata),'seal_receipt':receipt}


def _rows_metadata(rows):
    if type(rows) is not tuple or len(rows)!=2:
        raise ValueError('First fixed cohort is exactly two distinct input rows')
    metas=[]
    for row in rows:
        m=row['metadata']
        critic.validate_return(row['critic_return'])
        critic.validate_policy(row['policy_return'],row['critic_return']['identity'])
        if (_digest(m)!=row['identity'] or m['bundles']!=24 or m['payload_count']!=96
                or m['target_reads']!=0 or set(row['frames'])!=set(KEYS)
                or set(row['emitted'])!=set(KEYS) or row['seal_receipt'].get('durable') is not True):
            raise ValueError('Complete durable generation required before target release')
        if (row['critic_return']['owner'].identity!=m['critic_owner_identity']
                or row['critic_return']['identity']!=m['critic_return_identity']
                or row['policy_return']['identity']!=m['policy_identity']
                or _digest(row['critic_return']['budget_before_critic'])!=m['budget_prefix_identity']
                or row['critic_return']['frame_identity']!=row['common_static']['frame'].identity):
            raise ValueError('Visible frozen critic/policy/budget words changed')
        payloads=[]
        for key in KEYS:
            emission=row['emitted'][key]
            if (emission['frame_identity']!=row['frames'][key].identity
                    or emission['output_identity']!=row['frames'][key].output.identity
                    or emission['emitted']['observation_identity']!=m['packet_identity']
                    or type(emission['emitted']['payloads']) is not tuple
                    or len(emission['emitted']['payloads'])!=4
                    or emission['complete_return_receipt'].get('durable') is not True):
                raise ValueError('The complete retained output must still be present')
            for mode,raw in enumerate(emission['emitted']['payloads']):
                if type(raw) is not bytes:raise TypeError('Original hard payload bytes')
                payloads.append({'key':key,'mode':mode,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        if (tuple(payloads)!=m['payloads']
                or tuple((key,row['frames'][key].identity) for key in KEYS)!=m['frame_identities']
                or tuple(row['emitted'][key]['complete_return_receipt'] for key in KEYS)!=m['complete_return_receipts']):
            raise ValueError('Saved hard bytes/frame/receipt identities changed')
        metas.append({'row_identity':row['identity'],'metadata':m,'seal_receipt':row['seal_receipt']})
    if rows[0]['metadata']['packet_identity']==rows[1]['metadata']['packet_identity']:
        raise ValueError('Two distinct preregistered observations')
    for key in ('base_identity','actuator_identity','source_manifest_sha256','kernel_identity','critic_owner_identity'):
        if rows[0]['metadata'][key]!=rows[1]['metadata'][key]:raise ValueError('Shared profile/owner')
    return tuple(metas)


def close_cohort(rows,*,cohort_identity,recorder):
    if type(cohort_identity) is not str or re.fullmatch(r'[0-9a-f]{64}',cohort_identity) is None:
        raise ValueError('Frozen input/source cohort admission identity')
    metas=_rows_metadata(rows)
    value={'schema':'ndu.modal4.cohort-generation-seal.v1','rows':metas,'cohort_identity':cohort_identity,
        'bundles':48,'payloads':192,'target_reader_called':False,
        'training_or_evaluation_cohort_must_be_bound_externally':True}
    identity=_digest(value)
    receipt=recorder.snapshot('modal.complete_cohort_generation_seal',value)
    return {'value':value,'identity':identity,'receipt':receipt}


def verify_closed(rows,closed):
    if (type(closed) is not dict or _digest(closed['value'])!=closed['identity']
            or closed['receipt'].get('durable') is not True
            or closed['value']['schema']!='ndu.modal4.cohort-generation-seal.v1'
            or closed['value']['bundles']!=48 or closed['value']['payloads']!=192
            or closed['value']['rows']!=_rows_metadata(rows)):
        raise ValueError('Current actual rows differ from their complete durable closure')
    return closed


class TargetRelease:
    """One scientific callback after all192 hard payloads are durably closed.

    The external admission must verify actual source/cohort/target manifests,
    exposure stage, publication, limits and callback source. This class does
    not authenticate arbitrary caller dictionaries or authorize filesystem IO.
    """
    def __init__(self,binding,reader):
        required={'schema','source_manifest_sha256','cohort_identity','observation_identities',
                  'target_manifest_sha256','reader_source_sha256','stage'}
        if type(binding) is not dict or set(binding)!=required or not callable(reader):
            raise ValueError('Separately admitted exact target-reader binding')
        if binding['schema']!='ndu.modal4.target-reader-binding.v1' or binding['stage'] not in ('training','prospective_evaluation'):
            raise ValueError('Explicit new target ABI and exposure stage')
        for k in ('source_manifest_sha256','cohort_identity','target_manifest_sha256','reader_source_sha256'):
            if re.fullmatch(r'[0-9a-f]{64}',binding[k]) is None:raise ValueError('Complete actual source identities')
        ids=binding['observation_identities']
        if (type(ids) is not tuple or len(ids)!=2 or len(set(ids))!=2
                or any(type(x) is not str or re.fullmatch(r'[0-9a-f]{64}',x) is None for x in ids)):
            raise ValueError('Two exact preregistered observation identities')
        self.binding=dict(binding);self.binding_identity=_digest(binding)
        self.reader=reader;self.attempted=False

    def release(self,rows,closed,*,recorder):
        if self.attempted:raise ValueError('No automatic second release after success or failure')
        verify_closed(rows,closed)
        if (_digest(self.binding)!=self.binding_identity
                or closed['value']['cohort_identity']!=self.binding['cohort_identity']
                or tuple(r['metadata']['packet_identity'] for r in rows)!=self.binding['observation_identities']
                or any(r['metadata']['source_manifest_sha256']!=self.binding['source_manifest_sha256'] for r in rows)):
            raise ValueError('Full current input/output closure before target release')
        self.attempted=True
        # Complete callback return is retained BEFORE fields/types are indexed.
        returned=recorder.call('modal.target_release',cost(),self.reader,
            dict(self.binding,generation_seal=closed['identity'],generation_receipt=closed['receipt']))
        if (type(returned) is not dict or type(returned.get('targets')) is not tuple
                or len(returned['targets'])!=2 or returned.get('observation_identities')!=self.binding['observation_identities']
                or returned.get('target_manifest_sha256')!=self.binding['target_manifest_sha256']
                or type(returned.get('target_law_identity')) is not str
                or re.fullmatch(r'[0-9a-f]{64}',returned['target_law_identity']) is None):
            raise ValueError('Exact two-row target return after complete retention')
        envelope={'returned':returned,'generation_identity':closed['identity'],
            'binding_identity':self.binding_identity,'stage':self.binding['stage'],
            'target_return_receipt':dict(recorder.rows[-1]['return_receipt'])}
        recorder.snapshot('modal.complete_released_target_binding',envelope)
        return envelope


def score_released(rows,closed,release_return,*,recorder):
    """All four exact modal qualities and the min-bottleneck joint reward."""
    verify_closed(rows,closed)
    if (type(release_return) is not dict or release_return.get('generation_identity')!=closed['identity']
            or release_return['target_return_receipt'].get('durable') is not True):
        raise ValueError('Actual released target return belongs to this completed generation')
    target_return=release_return['returned']
    if (type(target_return['targets']) is not tuple or len(target_return['targets'])!=2
            or target_return['observation_identities']!=tuple(r['metadata']['packet_identity'] for r in rows)):
        raise ValueError('Both admitted target rows must be scored')
    result=[]
    for row,targets in zip(rows,target_return['targets']):
        if type(targets) is not tuple or len(targets)!=4:raise ValueError('Four actual target decoder returns')
        scores={}
        with codec_hooks(recorder):
            for key in KEYS:
                scores[key]=recorder.call('modal.actual_hard_reward',cost(),media.exact_reward,
                    row['packet'],row['emitted'][key]['emitted'],targets)
        result.append({'row_identity':row['identity'],'scores':scores,
                       'target_law_identity':target_return['target_law_identity']})
    answer=tuple(result)
    recorder.snapshot('modal.complete_exact_hard_scores',answer)
    return answer
