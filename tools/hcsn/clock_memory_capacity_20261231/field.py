"""Exact capacity-field construction for the declared clock-memory regret bound."""
from dataclasses import dataclass
from fractions import Fraction
from tools.hcsn.clock_memory_20261231.model import (
    Gene, Memory, canonical, digest_label, integer, label,
)


MAX_RATIONAL_BITS = 4096


def rational(value, *, positive=False):
    if type(value) not in (int, Fraction):
        raise ValueError("exact int or Fraction required")
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_RATIONAL_BITS:
        raise ValueError("rational numerator/denominator exceeds 4096-bit input domain")
    if value < 0 or (positive and not value):
        raise ValueError("positive rational required" if positive else "nonnegative rational required")
    return value


def ratio(value):
    return [value.numerator, value.denominator]


def nonnegative_difference(m, alpha_squared, beta):
    """Exact sign of g(m+1)-g(m), for positive alpha_squared and beta."""
    integer(m, 1, 2**31-1)
    a = rational(alpha_squared, positive=True)
    b = rational(beta, positive=True)
    product = m*(m+1)
    d = 2*m+1 - product*b*b/a
    return d <= 0 or d*d <= 4*product


def select_intervals(alpha_squared, beta, lower, upper):
    """Minimize sqrt(alpha_squared/m)+beta*m on a bounded integer interval."""
    a, b = rational(alpha_squared), rational(beta)
    integer(lower, 1, 2**31-1)
    integer(upper, lower, 2**31-1)
    if not a:
        return lower
    if not b:
        return upper
    lo, hi = lower, upper
    while lo < hi:
        middle = (lo+hi)//2
        if nonnegative_difference(middle, a, b):
            hi = middle
        else:
            lo = middle+1
    return lo


def capacity_limit(channels, profile):
    integer(channels,1,1024)
    if type(profile) is not str:
        raise ValueError("explicit profile string required")
    if profile == "cpu-v1":
        return min(4095,65536//channels-1)
    if profile == "hia-ingest-v1":
        if channels > 8:
            raise ValueError("HIA channel domain")
        return 32
    raise ValueError("explicit supported profile required")


@dataclass(frozen=True)
class CapacityProposal:
    gene: Gene
    intervals: int
    alpha_squared: Fraction
    beta: Fraction
    window: Fraction
    lipschitz: Fraction
    task_contract: str
    profile: str
    lower: int
    upper: int

    def __post_init__(self):
        if type(self.gene) is not Gene:
            raise ValueError("canonical Gene required")
        for name, positive in (("alpha_squared",False),("beta",False),
                               ("window",True),("lipschitz",False)):
            object.__setattr__(self,name,rational(getattr(self,name),positive=positive))
        digest_label(self.task_contract)
        integer(self.lower,1,4095)
        integer(self.upper,self.lower,4095)
        integer(self.intervals,self.lower,self.upper)
        maximum=capacity_limit(self.gene.channels,self.profile)
        if self.upper>maximum or self.gene.slots!=self.intervals+1:
            raise ValueError("proposal capacity and profile disagree")
        expected_a=rational(4*self.lipschitz*self.lipschitz*self.gene.channels*self.window*self.window/3)
        if self.alpha_squared!=expected_a:
            raise ValueError("objective coefficient disagrees with declared task constants")
        if Fraction(self.gene.step_numerator,self.gene.step_denominator)!=self.window/self.intervals:
            raise ValueError("proposal grid disagrees with Gene clock step")
        if self.intervals!=select_intervals(self.alpha_squared,self.beta,self.lower,self.upper):
            raise ValueError("proposal does not contain the declared bound minimizer")

    def document(self):
        return dict(schema="hepta.clock-memory-capacity-field.v1",
            task_contract=self.task_contract,
            mathematical_status="exact minimum of the declared upper bound",
            empirical_improvement_status="not established by construction",
            profile=self.profile, interval_bounds=[self.lower,self.upper],
            selected_intervals=self.intervals,
            alpha_squared=ratio(self.alpha_squared), beta=ratio(self.beta),
            lipschitz=ratio(self.lipschitz), window=ratio(self.window),
            interval_length=ratio(self.window/self.intervals),
            constant_in_objective="omitted only for minimization; must remain in reported total bound",
            beta_meaning="c1 + fallback_regret_bound * rejection_probability_slope",
            source_of_task_bounds="caller-supplied task contract; truth not inferred from its digest",
            gene=self.gene.document(),gene_identity=self.gene.identity,
            new_state="empty",required_complete_window_samples=self.intervals+1,
            missing_history_backfilled=False,automatic_production_adoption=False,
            gradient_steps=0,model_forward_calls=0,native_calls=0,
            requires_independent_profile_and_task_admission=True)

    def dumps(self):
        return canonical(self.document())

    def initial(self):
        return Memory(self.gene)


def propose(*, lipschitz, channels, window, beta, lower, upper,
            clock, unit, task_contract, profile):
    k = rational(lipschitz)
    length = rational(window, positive=True)
    cost = rational(beta)
    integer(channels,1,1024)
    integer(lower,1,4095)
    integer(upper,lower,4095)
    label(clock);label(unit);digest_label(task_contract)
    maximum = capacity_limit(channels,profile)
    if upper > maximum:
        raise ValueError("declared search domain exceeds memory profile")
    a = 4*k*k*channels*length*length/3
    selected = select_intervals(a,cost,lower,upper)
    step = length/selected
    gene = Gene(selected+1,channels,clock,step.numerator,step.denominator,unit)
    return CapacityProposal(gene,selected,a,cost,length,k,task_contract,
                            profile,lower,upper)

