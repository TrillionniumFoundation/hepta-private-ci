"""Finite observation model of two fixed local histories. Integer arithmetic only."""
from dataclasses import dataclass
import re


INCLUSION = (2, 4)
MODES = [(False, False), (True, True), (False, True), (True, False)]
OBSERVED = ('start', 'pending', 'confirmed', 'restored')
FIELDS = {'height', 'tip', 'active', 'depth', 'work', 'confirmed', 'included_block', 'balances', 'nonce'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def whole(x):
    return type(x) is int and x >= 0


def hex_field(s, width):
    return type(s) is str and re.fullmatch('[a-f0-9]{%d}' % width, s) is not None


@dataclass(frozen=True)
class Policy:
    step: int
    min_depth: int
    multiplier: int

    @property
    def threshold(self):
        return self.step * self.multiplier

    def passes(self, depth, work):
        return depth >= self.min_depth and work >= self.threshold


def policy(register, devnet, gate):
    sem = register['native_semantics']
    parameters = register['parameters']
    require(all(devnet[k] == v for k,v in parameters.items()) and devnet['not_mainnet'] is True,
            'registered development profile')
    require(sem['fork_choice']=='strictly-greater-fully-validated-cumulative-required-work'
            and sem['equal_work_replaces_current_tip'] is False
            and sem['confirmation_depth_counts']=='successors-excluding-inclusion-block'
            and sem['confirmation_work_counts']=='tip-chainwork-minus-inclusion-chainwork'
            and sem['confirmation_work_threshold_basis']=='included-block-required-work'
            and sem['confirmation_requires_both_thresholds'] is True
            and sem['credit_formula']=='floor(2^256/(T+1))'
            and sem['finalized'] is False and sem['execution_authority'] is False,
            'native semantics')
    obligations = register['obligations']
    require(len(obligations)==13 and all(v['status']=='open' for v in obligations.values())
            and gate['open_obligations']==sorted(obligations)
            and obligations['native-to-model']['contract']==obligations['common-prefix']['contract']
                =='formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md', 'open obligations')
    unknown = [v for group in register['unknown_parameters'].values() for v in group.values()]
    require(len(unknown)==gate['unknown_parameter_count']==18 and all(v is None for v in unknown),
            'pending parameters')
    require(len(register['properties'])==5 and all(v['failure_bound'] is None
            for v in register['properties'].values()) and
            register['properties']['common_prefix']['native_reduction_proved'] is False, 'open bounds')
    for doc in (register, gate):
        require(doc['qualification']=='HOLD_NO_GO' and doc['security_probability_calibrated'] is False
                and doc['production_activation'] is False and doc['actual_lifetime_failure_bound'] is None,
                'development boundary')
    require(gate['execution_authority'] is False and gate['finalized'] is False
            and gate['native_semantics_formally_verified'] is False
            and gate['common_prefix_failure_bound'] is None and gate['six_confirmations_failure_bound'] is None
            and gate['qualification_request']=='REFUSED_UNPROVED_JOINT_CONSENSUS',
            'qualification boundary')
    target = int(parameters['initial_target_hex'],16)
    require(11 < parameters['retarget_interval'] == 16, 'history within first interval')
    p = Policy((1 << 256) // (target+1), parameters['confirmation_depth'],
               parameters['confirmation_work_multiplier'])
    require(p == Policy(2,6,6), 'reference profile')
    return p


@dataclass(frozen=True)
class View:
    side: int
    height: int
    generation: int
    depth: int
    work: int
    confirmed: bool

    def compact(self):
        return dict(active='AB'[self.side], height=self.height, generation=self.generation,
                    depth=self.depth, delta=self.work, confirmed=self.confirmed)


class LocalHistory:
    """One already eligible common block, disjoint successors. No implicit selection."""
    def __init__(self, p):
        self.policy = p
        self.available = [1,1]
        self.tip = (None,0)
        self.generation = 0
        self.packets = 1

    def receive_to(self, side, end):
        require(self.available[side] < end <= (11,10)[side], 'ordered branch')
        for h in range(self.available[side]+1,end+1):
            self.available[side] = h
            self.packets += 1

    def choose(self, candidate):
        # The same positive credit per block applies only before the first retarget.
        h = self.available[candidate]
        if self.policy.step*h > self.policy.step*self.tip[1]:
            self.tip = (candidate,h)
            self.generation += 1

    def recover(self):
        # All recovery points in this schedule have a unique heaviest eligible branch.
        require(self.available[0] != self.available[1], 'unique eligible maximum')
        self.choose(int(self.available[1] > self.available[0]))

    def read(self):
        side, h = self.tip
        require(side in (0,1) and h <= self.available[side] and
                all(k>=i for k,i in zip(self.available,INCLUSION)), 'read only after both admissions')
        inclusion = INCLUSION[side]
        successors = h-inclusion
        delta = sum(self.policy.step for _ in range(inclusion+1,h+1))
        return View(side,h,self.generation,successors,delta,self.policy.passes(successors,delta))


def trace(p,b_first):
    node = LocalHistory(p)
    i = int(b_first)
    node.receive_to(i, (8,9)[i])
    node.choose(i)
    node.receive_to(1-i, (8,9)[1-i])
    start = node.read()
    node.recover()
    pending = node.read()
    node.receive_to(1,10)
    node.choose(1)
    confirmed = node.read()
    node.receive_to(0,11)
    hold = node.read()
    node.recover()
    restored = node.read()
    node.recover()
    reopened = node.read()
    require(node.packets==20 and hold==confirmed and reopened==restored, 'model fixed points')
    require(pending.generation==start.generation+int(not b_first)
            and confirmed.generation==pending.generation+1
            and restored.generation==pending.generation+2, 'model generation')
    return dict(start=start,pending=pending,confirmed=confirmed,hold=hold,
                restored=restored,reopened=reopened)


def exact_fields(row, v):
    require(set(row)==FIELDS, 'business projection fields')
    require(all(whole(row[k]) for k in ('height','active','depth','nonce'))
            and row['height']==v.height and row['active']==v.side and row['depth']==v.depth
            and row['nonce']==2,'active branch and nonce')
    require(hex_field(row['work'],128) and int(row['work'],16)==v.work
            and row['confirmed'] is v.confirmed,'joint confirmation')
    require(hex_field(row['included_block'],64) and hex_field(row['tip'],64),'opaque identity width')
    balances = row['balances']
    require(type(balances) is list and len(balances)==2 and all(whole(v) for v in balances)
            and balances[1]>=1000, 'observed paid balances')


def audit(data,p):
    require(type(data) is list and len(data)==4, 'exactly four projections')
    traces = []
    ids = {}
    payment = None
    common = None
    for row,(b_first,cold_first) in zip(data,MODES,strict=True):
        require(set(row)=={'b_first','cold_first','start','generations','business'}
                and row['b_first'] is b_first and row['cold_first'] is cold_first,'receiver schedule')
        views = trace(p,b_first)
        generations = row['generations']
        require(type(generations) is list and all(whole(x) for x in generations)
                and generations==[views[k].generation for k in ('start','pending','restored')],
                'generation triplet')
        business = row['business']
        require(type(business) is list and len(business)==3,'business length')
        for tag,projection in zip(OBSERVED,[row['start']]+business,strict=True):
            v = views[tag]
            exact_fields(projection, v)
            for label, field in [((v.side,INCLUSION[v.side]),'included_block'),((v.side,v.height),'tip')]:
                require(ids.setdefault(label,projection[field])==projection[field], 'same block reference')
            readback = projection['balances'],projection['nonce']
            if payment is None:
                payment = readback
            require(readback==payment,'payment projection across orders')
        if common is None:
            common = business
        require(common==business,'projected business equality')
        traces.append(dict(first='B' if b_first else 'A', first_recovery='reopen' if cold_first else 'recover',
                           second_recovery='recover' if cold_first else 'reopen',
                           recorded_generations=generations,
                           model_views={k:v.compact() for k,v in views.items()}))
    require(len(ids)==len(set(ids.values()))==6, 'two distinct inclusions and four tips')
    require(data[0]['start']==data[2]['start'] and data[1]['start']==data[3]['start']==common[0]
            and data[0]['start']!=data[1]['start'], 'entry projection')
    identifiers = {'AB'[i]+str(h):value for (i,h),value in ids.items()}
    return dict(receiver_histories=4, projected_rows=16, distinct_projected_views=4,
                references=identifiers, paid=payment[0], sender_next_nonce=payment[1], traces=traces,
                common_business=common, required_increment=p.threshold,
                cross_order_projection_equal=True, generation_equal_across_orders=False,
                repeated_observations_exported_separately=False)
