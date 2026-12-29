"""Compare a separate original one-receiver run. Never merge the two histories."""
from model import INCLUSION, hex_field, require, trace, whole


def compare(original, four, p):
    require(set(original)=={'initial','samples'} and len(original['samples'])==6, 'reference schedule')
    initial = original['initial']
    require(len(initial)==2 and all(whole(x) for x in initial), 'original balances')
    samples = original['samples']
    require(samples[2]==samples[3] and samples[4]==samples[5], 'pre-activation and final reopen')
    fixture = trace(p,False)
    context = None
    ids = {}
    payment = samples[0]['balances']
    require(len(payment)==2 and all(whole(x) for x in payment) and initial[0]-payment[0]>=1000
            and payment[1]-initial[1]==1000, 'amount read from original')
    reference = {}
    for (stage,v), sample in zip(fixture.items(), samples, strict=True):
        require(sample['balances']==payment and sample['nonces']==[2], 'reference business read')
        batch = sample['batch']
        rows = batch['observations']
        require(len(rows)==len(sample['index'])==batch['distinct_bodies_checked']==2
                and rows[::-1]==sample['reverse'] and batch['ancestry_checked']==v.height,
                'reverse query consistency')
        for i,row in enumerate(rows):
            active = i==v.side
            depth = v.depth if active else None
            delta = f'{v.work:0128x}' if active else None
            # This reference activates the shared common block separately at generation 1.
            generation = v.generation + 1
            require(len(row)==18 and row['included_height']==INCLUSION[i]
                    and row['observed_height']==v.height and row['active_generation']==generation
                    and row['observed_now']==100000 and row['policy']=='installed-depth-and-required-work',
                    'reference generation and scope')
            require(row['depth']==depth and row['work_delta']==delta and
                    row['required_work_delta']==f'{p.threshold:0128x}' and
                    row['reorged'] is (not active) and row['confirmed'] is (active and v.confirmed)
                    and row['finalized'] is False and row['execution_authority'] is False,
                    'reference confirmation')
            require(sample['index'][i]==[True,generation,active,depth,delta], 'reference stored exact index')
            identity = tuple(row[k] for k in ('transaction','parameters','network','genesis'))
            if context is None:
                context=identity
            require(identity==context and all(hex_field(t,64) for t in identity), 'reference domain')
            for label,key in [((i,INCLUSION[i]),'included_block'),((v.side,v.height),'observed_tip')]:
                require(hex_field(row[key],64) and ids.setdefault(label,row[key])==row[key],
                        'reference inclusion or tip')
        a=rows[v.side]
        reference[stage] = dict(active=v.side,height=a['observed_height'],tip=a['observed_tip'],
            depth=a['depth'],work=a['work_delta'],confirmed=a['confirmed'],included_block=a['included_block'],
            balances=sample['balances'],nonce=sample['nonces'][0])
    require(len(set(ids.values()))==6, 'distinct reference blocks')
    # Report literal equality, including the two block references, without relabelling a tip.
    table = []
    for branch in four:
        compare_start='pending' if branch['b_first'] else 'start'
        expected=[reference[key] for key in (compare_start,'pending','confirmed','restored')]
        observed=[branch['start'],*branch['business']]
        table.append([sorted(k for k in a if a[k]!=b[k]) for a,b in zip(observed,expected,strict=True)])
    mismatches = sorted({k for cases in table for group in cases for k in group})
    return dict(reference_batches=6, forward_observations=12,
                repeated_in_reverse=True, same_transaction_in_reference=True, transaction=context[0],
                full_row_authority=False, full_row_finalized=False, initial=initial, paid=payment,
                change_to_receiver=payment[1]-initial[1], decrease_at_sender=initial[0]-payment[0],
                principal=1000, sender_decrease_beyond_principal=initial[0]-payment[0]-1000,
                reference_generations=[s['batch']['observations'][0]['active_generation'] for s in samples],
                different_projection_fields=mismatches, matching_complete_projections=sum(
                    not group for cases in table for group in cases), comparison_count=16,
                same_block_references=not any(k in ('tip','included_block') for k in mismatches),
                transaction_identifier_independently_exported_in_four=False)
