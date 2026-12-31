"""One global empirical mixture, then fixed-eta read-only block certificates."""
from fractions import Fraction as F
import json
import time
import baseline_certificate as cert
import fixed_eta_certificate
import pooled_enclosure as enclosure
import research_io as iohelper
import test_blocks


def read_outcomes(root,expected_blocks):
    p,_,_=iohelper.checked(root,allow_full=True)
    assert len(expected_blocks)==p['test_blocks']
    seal_id=iohelper.pin((root/'CANDIDATES_SEALED.json').read_bytes())
    mat_id=iohelper.pin((root/'FULL_MATERIALIZATION.json').read_bytes())
    entropy_id=iohelper.pin((root/'TEST_RANDOMNESS_AFTER_SEAL.json').read_bytes())
    mat=iohelper.load(root/'FULL_MATERIALIZATION.json')
    labels=tuple(label for label in iohelper.TEST_LABELS if mat['full_checkpoints'][label] is not None)
    candidate_ids={label:mat['full_checkpoints'][label]['identity']['sha256'] for label in labels}
    rows=[];receipts=[]
    for block,expected in enumerate(expected_blocks):
        receipt=json.loads(iohelper.read_pinned(root,f'TEST_BLOCK_{block:02d}.json',expected))
        assert receipt['block']==block and receipt['worlds']==p['test_worlds_per_block']
        assert receipt['seal']==seal_id and receipt['materialization']==mat_id and receipt['entropy']==entropy_id
        assert receipt['candidate_checkpoint_identities']==candidate_ids
        assert receipt['runtime']==mat['runtime']==iohelper.runtime()
        item=receipt['PMFs'];iohelper.read_pinned(root,item['file'],item['identity'])
        records=iohelper.load(root/item['file'])
        for number,row in enumerate(records):
            assert row['world']==block*p['test_worlds_per_block']+number
            assert set(row['laws'])=={'learned','independent'} and set(row['actions'])==set(labels)
            assert all(set(group)==set(labels) for group in row['laws'].values())
            assert row['laws']['learned']['zero147']==row['laws']['learned']['e6']
            assert row['laws']['independent']['zero147']==row['laws']['independent']['e6']
        rows+=records;receipts.append(receipt)
    assert len(rows)==p['test_worlds']==p['test_blocks']*p['test_worlds_per_block']
    return p,labels,rows,receipts


def aggregate(root,expected_blocks):
    start=time.monotonic();cpu=time.process_time()
    p,labels,rows,receipts=read_outcomes(root,expected_blocks)
    metrics={};contrasts={};identities={}
    for law in ('learned','independent'):
        pmfs={label:[iohelper.pmf_load(row['laws'][law][label]) for row in rows] for label in labels}
        metrics[law]={label:enclosure.aggregate(distributions) for label,distributions in pmfs.items()}
        contrasts[law]={}
        for left,right in p['statistics']['contrasts']:
            key=left+'__minus__'+right
            if left not in pmfs or right not in pmfs:
                contrasts[law][key]={'available':False};continue
            identical=all(a==b for a,b in zip(pmfs[left],pmfs[right]))
            mean_values=[sum((r*q for r,q in a['payoff'].items()),F(0))-sum((r*q for r,q in b['payoff'].items()),F(0))
                         for a,b in zip(pmfs[left],pmfs[right])]
            call_values=[a['calls']-b['calls'] for a,b in zip(pmfs[left],pmfs[right])]
            mean=enclosure.average_bounds(mean_values);calls=enclosure.average_bounds(call_values)
            risk=enclosure.difference(metrics[law][left]['cvar'],metrics[law][right]['cvar'],identical)
            if identical:
                assert all(v==0 for v in mean_values+call_values)
                value=enclosure.interval(F(0),F(0))
            else:
                value=enclosure.interval(mean['lo']-risk['hi']/4-calls['hi']/100,
                                         mean['hi']-risk['lo']/4-calls['lo']/100)
            contrasts[law][key]={'available':True,'mean':mean,'cvar':risk,'calls':calls,'J':value,
                'all_paired_conditional_PMFS_identical':identical}
    result={'schema':'hepta-safe-margin-global-test-enclosure-v6','worlds':len(rows),'labels':labels,
        'block_identities':expected_blocks,'block_receipts':receipts,'metrics':metrics,'contrasts':contrasts,
        'fixed_eta_for_certificates':{law:metrics[law]['e6']['eta'] for law in metrics},
        'baseline_eta_gap_J_upper':{law:metrics[law]['e6']['baseline_J_eta_gap_upper'] for law in metrics},
        'probability_bits':enclosure.BITS,'candidate_choice_changed':False,
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],
        'scope':'outward numerical bounds for the complete fixed test mixture; not population confidence',
        **iohelper.timing(start,cpu)}
    iohelper.save(root/'GLOBAL_TEST_ENCLOSURE.json',result)
    return result


def certificate_block(root,block,expected_aggregate):
    start=time.monotonic();cpu=time.process_time();p,_,_=iohelper.checked(root,allow_full=True)
    aggregate_raw=(root/'GLOBAL_TEST_ENCLOSURE.json').read_bytes()
    assert iohelper.pin(aggregate_raw)==expected_aggregate
    aggregate=json.loads(aggregate_raw);assert 0<=block<p['test_blocks']
    assert aggregate['runtime']==iohelper.runtime() and aggregate['worlds']==p['test_worlds']
    expected=aggregate['block_identities'][block]
    receipt=json.loads(iohelper.read_pinned(root,f'TEST_BLOCK_{block:02d}.json',expected))
    graph_info=receipt['graphs'];iohelper.read_pinned(root,graph_info['file'],graph_info['identity'])
    graphs=iohelper.load(root/graph_info['file'])
    pmf_info=receipt['PMFs'];iohelper.read_pinned(root,pmf_info['file'],pmf_info['identity'])
    pmf_rows=iohelper.load(root/pmf_info['file'])
    assert len(graphs)==len(pmf_rows)==p['test_worlds_per_block']
    labels=aggregate['labels'];results={};counts={'new_Actor_calls':0,'new_random_worlds':0,'baseline_DP_states':0,'PMF_recomputations':0}
    for law in ('learned','independent'):
        eta=F(aggregate['fixed_eta_for_certificates'][law]);worlds=[];baselines=[]
        actions={label:[] for label in labels}
        for number,(graph,pmf) in enumerate(zip(graphs,pmf_rows)):
            assert graph['world']==pmf['world']==block*p['test_worlds_per_block']+number
            assert set(graph['actions'])==set(labels)
            view=test_blocks.graph_load(graph['laws'][law]);worlds.append(view)
            assert view['baseline']==bytes.fromhex(graph['actions']['e6'])
            baseline=cert.baseline_values(view,eta);baselines.append(baseline)
            counts['baseline_DP_states']+=len(view['keys'])
            for label in labels:
                action=bytes.fromhex(graph['actions'][label]);actions[label].append(action)
                assert iohelper.pin(action)==pmf['actions'][label]
                calculated=cert.distribution(view,action);counts['PMF_recomputations']+=1
                assert iohelper.pmf_record(calculated)==pmf['laws'][law][label]
        results[law]={}
        for label in labels:
            checked=fixed_eta_certificate.check(worlds,actions[label],baselines,eta)
            counts['PMF_recomputations']+=checked['PMF_recomputations']
            results[law][label]=checked
    name=f'TEST_SUPPORT_{block:02d}.private.json.gz'
    full_identity=iohelper.save(root/name,results)
    assert full_identity['bytes']<=p['caps']['file_bytes']
    summaries={law:{label:{'eta':item['eta'],
        'per_world_support_gain':[row['support_gain'] for row in item['per_world']],
        'unsafe_all_states':len(item['unsafe_all']),'unsafe_reachable_states':len(item['unsafe_reachable'])}
        for label,item in group.items()} for law,group in results.items()}
    result={'schema':'hepta-safe-margin-test-support-block-v6','block':block,'worlds':len(graphs),
        'global_aggregate':expected_aggregate,'test_block':expected,'summaries':summaries,
        'full_certificate':{'file':name,'identity':full_identity},'counts':counts,
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],**iohelper.timing(start,cpu)}
    iohelper.save(root/f'TEST_SUPPORT_BLOCK_{block:02d}.json',result)
    return result


def finalize_support(root,expected_aggregate,expected_support_blocks):
    start=time.monotonic();cpu=time.process_time();p,_,_=iohelper.checked(root,allow_full=True)
    raw=(root/'GLOBAL_TEST_ENCLOSURE.json').read_bytes();assert iohelper.pin(raw)==expected_aggregate
    aggregate=json.loads(raw);labels=aggregate['labels']
    assert len(expected_support_blocks)==p['test_blocks']
    blocks=[]
    for block,expected in enumerate(expected_support_blocks):
        row=json.loads(iohelper.read_pinned(root,f'TEST_SUPPORT_BLOCK_{block:02d}.json',expected))
        assert row['block']==block and row['global_aggregate']==expected_aggregate
        assert row['test_block']==aggregate['block_identities'][block]
        assert row['runtime']==aggregate['runtime']==iohelper.runtime()
        blocks.append(row)
    summaries={};gates={}
    for law in ('learned','independent'):
        summaries[law]={};gates[law]={}
        gap=F(aggregate['baseline_eta_gap_J_upper'][law])
        for label in labels:
            values=[F(x) for block in blocks for x in block['summaries'][law][label]['per_world_support_gain']]
            assert len(values)==p['test_worlds']
            support_gain=enclosure.average_bounds(values)
            unsafe_all=sum(b['summaries'][law][label]['unsafe_all_states'] for b in blocks)
            unsafe_reachable=sum(b['summaries'][law][label]['unsafe_reachable_states'] for b in blocks)
            if unsafe_reachable==0:assert all(x>=0 for x in values)
            J_lower=support_gain['lo']-gap
            summaries[law][label]={'support_gain':support_gain,'J_gain_lower_from_support':J_lower,
                'baseline_eta_gap_upper':gap,'unsafe_all_states':unsafe_all,
                'unsafe_reachable_states':unsafe_reachable,'safe_reachable_states':unsafe_reachable==0}
            if label in iohelper.SELECTED:
                contrast=aggregate['contrasts'][law][label+'__minus__e6']
                assert contrast['available']
                assert J_lower<=F(contrast['J']['hi']), 'support lower bound exceeds empirical J enclosure'
                gates[law][label]={'safe_reachable_states':unsafe_reachable==0,
                    'empirical_J_noninferior':F(contrast['J']['lo'])>=0}
        for label in iohelper.SELECTED:
            if label not in labels:gates[law][label]={'available':False}
    result={'schema':'hepta-safe-margin-global-support-v6','global_aggregate':expected_aggregate,
        'support_block_identities':expected_support_blocks,'summaries':summaries,'research_test_gates':gates,
        'no_block_CVaR_or_J_averaged':True,'runtime':iohelper.runtime(),'source_manifest':p['sources'],
        'population_confirmation_claimed':False,**iohelper.timing(start,cpu)}
    iohelper.save(root/'GLOBAL_SUPPORT_CERTIFICATE.json',result)
    return result
