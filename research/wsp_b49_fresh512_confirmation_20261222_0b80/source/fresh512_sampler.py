"""One already-saved tape; unchanged original proposals, fixed history+peer rejection."""
import hashlib


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


class CountedRng:
    def __init__(self, rng, counts):
        self.rng,self.counts = rng,counts

    def choice(self, *args, **kwargs):
        self.counts['choice_calls'] += 1
        result = self.rng.choice(*args, **kwargs)
        self.counts['choice_returned'] += 1
        return result


def initial_counts():
    return dict(seed_generators_started=0,seed_generators=0,choice_calls=0,choice_returned=0,
        proposals_started=0,proposals_returned=0,historical_rejections=0,peer_rejections=0,
        accepted=0,domains_completed=0)


def sample(np, interfaces, tape, known, namespace, record, check, counts):
    need(type(tape) is bytes and len(tape) == 131072, 'one complete already-saved tape')
    need(type(known) is frozenset and len(known) == 5520, 'verified frozen exclusion union')
    need(counts == initial_counts(), 'caller-owned zero sampling ledger')
    definition = dict(namespace=namespace,prior_distances=interfaces.ctx.protocol['prior_distances'])
    rows, accepted_keys, domains = [],set(),{}
    for di,split in enumerate(('iid','ood')):
        domain = interfaces.ctx.protocol['train_domain' if split == 'iid' else 'ood_domain']
        accepted = 0
        for slot in range(4096):
            check()
            start = 16*(di*4096+slot)
            counts['seed_generators_started'] += 1
            rng = np.random.default_rng(int.from_bytes(tape[start:start+16],'big'))
            counts['seed_generators'] += 1
            need(type(rng.bit_generator) is np.random.PCG64, 'original PCG64')
            before = counts['choice_calls']
            counts['proposals_started'] += 1
            public = interfaces.draw(definition,interfaces.ctx,domain,CountedRng(rng,counts),split,slot)
            counts['proposals_returned'] += 1
            need(counts['choice_calls']-before == 6, 'six original choices')
            need(public['id'] == namespace+'/'+split+'/'+str(slot), 'original namespace/slot')
            key = interfaces.signature(public)
            historical,peer = key in known,key in accepted_keys
            keep = not historical and not peer
            record(dict(split=split,slot=slot,signature=key,public=public,
                        accepted=keep,historical_match=historical,peer_match=peer))
            counts['historical_rejections'] += int(historical)
            counts['peer_rejections'] += int(peer and not historical)
            if not keep:
                continue
            accepted_keys.add(key)
            rows.append(dict(ordinal=len(rows),case_id='fresh512_'+str(len(rows)).zfill(3),
                split=split,domain_ordinal=accepted,proposal_slot=slot,signature=key,public=public))
            accepted += 1
            counts['accepted'] += 1
            if accepted == 256:
                break
        need(accepted == 256, 'fixed tape exhausted; no redraw or smaller sample')
        domains[split] = dict(accepted=accepted,last_slot=slot)
        counts['domains_completed'] += 1
    need(len(rows) == len(accepted_keys) == 512, '512 unique semantic signatures')
    return rows,dict(counts=counts,domains=domains,known_count=len(known),
        tape_sha256=hashlib.sha256(tape).hexdigest(),entropy_acquired_here=0,
        historical_and_peer_matches_rejected=True,without_replacement_within_batch=True,
        IID_is_domain_label_not_independence_claim=True)
