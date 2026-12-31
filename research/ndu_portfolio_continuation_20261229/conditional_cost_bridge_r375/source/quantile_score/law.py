"""Finite common-quantile witness with exact masses and exact covariance."""
from dataclasses import dataclass
from functools import cmp_to_key
from .exact import Q,DomainError,total

@dataclass(frozen=True)
class Marginal:
    name: str
    atoms: tuple
    removed_zero_indices: tuple
    raw_count: int

@dataclass(frozen=True)
class Joint:
    probability: Q
    quality: tuple
    segment: object

@dataclass(frozen=True)
class Law:
    contract: dict
    marginals: tuple
    atoms: tuple
    coupling_kind: str
    bound: Q
    work: object

@dataclass(frozen=True)
class Moments:
    law: Law
    mean: tuple
    covariance: tuple
    second: tuple

def check_contract(value):
    required={'unit_id','condition_id','payoff_semantics','calibration_scope'}
    if type(value) is not dict or set(value)!=required:raise DomainError('fixed_contract_shape')
    if any(type(value[k]) is not str or not 1<=len(value[k])<=128 for k in value):raise DomainError('fixed_contract_strings')
    if value['payoff_semantics']!='linear_exposure_of_fixed_payoffs':raise DomainError('not_fixed_linear_payoff')
    return dict(value)

def marginal(raw,contract,bound,work):
    if type(raw) is not dict or set(raw)!={'name','unit_id','condition_id','atoms'}:raise DomainError('marginal_fields')
    if (raw['unit_id']!=contract['unit_id'] or raw['condition_id']!=contract['condition_id']
        or type(raw['name']) is not str or not 1<=len(raw['name'])<=64):raise DomainError('same_fixed_unit_and_condition')
    atoms=raw['atoms']
    if type(atoms) is not list or not 1<=len(atoms)<=4:raise DomainError('one_to_four_raw_atoms')
    grouped={};zero=[];mass=Q(0,1,work)
    for i,row in enumerate(atoms):
        if type(row) is not dict or set(row)!={'value','mass'}:raise DomainError('atom_fields')
        value=Q.read(row['value'],work);prob=Q.read(row['mass'],work)
        if prob<0 or value< -bound or value>0:raise DomainError('quality_support_or_negative_mass')
        mass=mass+prob
        if prob==0:zero.append(i);continue
        key=value.key()
        if key in grouped:grouped[key]=(value,grouped[key][1]+prob)
        else:grouped[key]=(value,prob)
    if mass!=1 or not grouped:raise DomainError('exact_probability_sum_one')
    normalized=tuple(sorted(grouped.values(),key=cmp_to_key(lambda a,b:a[0].cmp(b[0]))))
    return Marginal(raw['name'],normalized,tuple(zero),len(atoms))

def prepare(spec,work):
    if type(spec) is not dict or set(spec)!={'contract','bound','marginals'}:raise DomainError('law_spec_fields')
    contract=check_contract(spec['contract']);bound=Q.read(spec['bound'],work)
    if bound<=0 or bound>4:raise DomainError('bounded_common_quality_support')
    raws=spec['marginals']
    if type(raws) is not list or not 2<=len(raws)<=4:raise DomainError('two_to_four_modalities')
    marginals=tuple(marginal(x,contract,bound,work) for x in raws)
    if len({m.name for m in marginals})!=len(marginals):raise DomainError('unique_marginal_names')
    return contract,bound,marginals

def admit_joint(contract,bound,marginals,atoms,kind,work):
    work.hit('joint_admission')
    if not 1<=len(atoms)<=13:raise DomainError('one_to_thirteen_joint_atoms')
    if total((row.probability for row in atoms),work)!=1:raise DomainError('joint_mass_exactly_one')
    for row in atoms:
        if row.probability<=0 or len(row.quality)!=len(marginals):raise DomainError('positive_joint_shape')
        if any(x< -bound or x>0 for x in row.quality):raise DomainError('joint_quality_support')
    for i,margin in enumerate(marginals):
        got={}
        for row in atoms:
            key=row.quality[i].key();got[key]=got[key]+row.probability if key in got else row.probability
        want={v.key():p for v,p in margin.atoms}
        if set(got)!=set(want) or any(got[k]!=want[k] for k in want):raise DomainError('exact_joint_marginal_join')
    return Law(contract,marginals,tuple(atoms),kind,bound,work)

def comonotone(spec,work):
    work.hit('comonotone_build')
    contract,bound,marginals=prepare(spec,work)
    zero,one=Q(0,1,work),Q(1,1,work);breaks={zero.key():zero,one.key():one};cdfs=[]
    for margin in marginals:
        at=zero;cdf=[]
        for value,prob in margin.atoms:
            at=at+prob;cdf.append((at,value));breaks[at.key()]=at
        if at!=one:raise DomainError('marginal_CDF_endpoint')
        cdfs.append(cdf)
    cuts=sorted(breaks.values(),key=cmp_to_key(lambda a,b:a.cmp(b)))
    if len(cuts)-1>1+sum(len(m.atoms)-1 for m in marginals) or len(cuts)-1>13:
        raise DomainError('quantile_atom_count_bound')
    atoms=[]
    for left,right in zip(cuts,cuts[1:]):
        work.hit('quantile_segment')
        if left>=right:raise DomainError('strict_breakpoint_order')
        u=(left+right)/2;values=[]
        for cdf in cdfs:
            selected=None
            for endpoint,value in cdf:
                if u<endpoint:selected=value;break
            if selected is None:raise DomainError('quantile_interval_uncovered')
            values.append(selected)
        atoms.append(Joint(right-left,tuple(values),(left,right)))
    return admit_joint(contract,bound,marginals,atoms,'full_Frechet_comonotone',work)

def explicit_coupling(spec,raw_atoms,work):
    contract,bound,marginals=prepare(spec,work)
    if type(raw_atoms) is not list or not 1<=len(raw_atoms)<=13:raise DomainError('explicit_joint_size')
    atoms=[]
    for row in raw_atoms:
        if type(row) is not dict or set(row)!={'mass','values'} or type(row['values']) is not list:raise DomainError('explicit_joint_fields')
        if len(row['values'])!=len(marginals):raise DomainError('explicit_joint_shape')
        atoms.append(Joint(Q.read(row['mass'],work),tuple(Q.read(x,work) for x in row['values']),None))
    return admit_joint(contract,bound,marginals,atoms,'specified_fixed_coupling',work)

def moments(law):
    work=law.work;work.hit('moment_build');m=len(law.marginals)
    mean=tuple(total((r.probability*r.quality[i] for r in law.atoms),work) for i in range(m))
    second=[];covariance=[]
    for i in range(m):
        second_row=[];cov_row=[]
        for j in range(m):
            moment=total((r.probability*r.quality[i]*r.quality[j] for r in law.atoms),work)
            cov=moment-mean[i]*mean[j]
            gram=total((r.probability*(r.quality[i]-mean[i])*(r.quality[j]-mean[j]) for r in law.atoms),work)
            if gram!=cov:raise DomainError('full_covariance_centered_gram_identity')
            second_row.append(moment);cov_row.append(cov)
        second.append(tuple(second_row));covariance.append(tuple(cov_row))
    for i in range(m):
        for j in range(m):
            if covariance[i][j]!=covariance[j][i]:raise DomainError('covariance_symmetry')
    return Moments(law,mean,tuple(covariance),tuple(second))

def law_wire(law):
    return {'contract':law.contract,'bound':law.bound.wire(),'coupling_kind':law.coupling_kind,
      'marginals':[{'name':m.name,'raw_atom_count':m.raw_count,'removed_zero_indices':list(m.removed_zero_indices),
        'atoms':[{'value':v.wire(),'mass':p.wire()} for v,p in m.atoms]} for m in law.marginals],
      'atoms':[{'mass':r.probability.wire(),'values':[v.wire() for v in r.quality],
        'quantile_segment':None if r.segment is None else [x.wire() for x in r.segment]} for r in law.atoms]}

def moments_wire(value):
    return {'law':law_wire(value.law),'mean':[x.wire() for x in value.mean],
      'second':[[x.wire() for x in row] for row in value.second],
      'covariance':[[x.wire() for x in row] for row in value.covariance],
      'PSD_basis':'exact positive-mass centered Gram identity; no floating eigenvalue check'}
