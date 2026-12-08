"""Conditional generator inverse with independently supplied running sources.

For each field, Q f = discount*f - source. Field values and sources can be
signed. The explicit field scale has field units; source has field/time units.
This does not infer sources, hidden representations, or task credit assignment.
"""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_banded

from generator_compiler import BirthDeath, CompileRefused


def _finite_vector(value, name):
    array=np.array(value,dtype=np.float64,copy=True)
    if array.ndim != 1 or not len(array) or not np.isfinite(array).all():
        raise ValueError(f'{name} must be a nonempty finite vector')
    return array


@dataclass(frozen=True)
class KnownSourceProbe:
    discount: float
    boundary: tuple
    values: np.ndarray
    source: np.ndarray
    topology: str = 'absorbing_both'
    field_unit: str = 'value'
    time_unit: str = 'second'
    field_scale: float = 1.0

    def __post_init__(self):
        values=_finite_vector(self.values,'field')
        source=_finite_vector(self.source,'running source')
        boundary=np.array(self.boundary,dtype=np.float64)
        if (not np.isfinite(self.discount) or self.discount < 0 or len(values)<3
                or source.shape != (len(values)-2,) or boundary.shape != (2,)
                or not np.isfinite(boundary).all()):
            raise ValueError('nonnegative discount and consistent finite field/source dimensions required')
        if not np.array_equal(values[[0,-1]],boundary):
            raise ValueError('field endpoints must equal their declared boundary values')
        if self.topology not in ('absorbing_both','reflecting_upper'):
            raise ValueError('unsupported topology')
        if self.topology == 'reflecting_upper' and boundary[1] != 0:
            raise ValueError('unreachable reflecting sentinel must have canonical zero value')
        if (not isinstance(self.field_unit,str) or not self.field_unit.strip()
                or not isinstance(self.time_unit,str) or not self.time_unit.strip()
                or not np.isfinite(self.field_scale) or self.field_scale<=0):
            raise ValueError('named units and a positive finite declared field scale required')
        values.setflags(write=False); source.setflags(write=False)
        object.__setattr__(self,'values',values)
        object.__setattr__(self,'source',source)
        object.__setattr__(self,'boundary',tuple(float(x) for x in boundary))

    @property
    def source_unit(self):
        return f'{self.field_unit}/{self.time_unit}'


def _validate_forward(model, discount, source, boundary):
    source=_finite_vector(source,'running source')
    boundary=np.asarray(boundary,dtype=np.float64)
    if (len(source)!=model.size or not np.isfinite(discount) or discount<0
            or boundary.shape!=(2,) or not np.isfinite(boundary).all()):
        raise ValueError('invalid forward dimensions, discount or boundary')
    if model.topology=='reflecting_upper' and boundary[1]!=0:
        raise ValueError('reflecting sentinel must be zero')
    return source,boundary


def _right_hand_side(model, source, boundary):
    rhs=source.copy()
    with np.errstate(over='raise',invalid='raise'):
        try:
            rhs[0]+=model.left[0]*boundary[0]
            rhs[-1]+=model.right[-1]*boundary[1]
        except FloatingPointError as error:
            raise CompileRefused('boundary/source right-hand side is unrepresentable') from error
    return rhs


def forward_probe(model, discount, source, boundary=(0.,0.), *, field_unit='value',
                  time_unit='second', field_scale=1.0):
    """Dense global Dirichlet solve from supplied source and boundary values."""
    source,boundary=_validate_forward(model,discount,source,boundary)
    rhs=_right_hand_side(model,source,boundary)
    with np.errstate(over='raise',invalid='raise'):
        try:
            matrix=-model.generator()[1:-1,1:-1]
            matrix[np.diag_indices(model.size)]+=discount
            interior=np.linalg.solve(matrix,rhs)
        except (FloatingPointError,np.linalg.LinAlgError) as error:
            raise CompileRefused('dense source resolvent failed') from error
    if not np.isfinite(interior).all():
        raise CompileRefused('dense source resolvent returned a nonfinite field')
    values=np.concatenate(([boundary[0]],interior,[boundary[1]]))
    return KnownSourceProbe(discount,tuple(boundary),values,source,model.topology,
                            field_unit,time_unit,field_scale)


def _banded_forward(model,probe):
    """Independent tridiagonal assembly/solver for post-inverse validation."""
    source,boundary=_validate_forward(model,probe.discount,probe.source,probe.boundary)
    rhs=_right_hand_side(model,source,boundary)
    bands=np.zeros((3,model.size))
    with np.errstate(over='raise',invalid='raise'):
        try:
            bands[1]=model.left+model.right+probe.discount
            bands[0,1:]=-model.right[:-1]
            bands[2,:-1]=-model.left[1:]
            interior=solve_banded((1,1),bands,rhs,check_finite=True)
        except (FloatingPointError,ValueError,np.linalg.LinAlgError) as error:
            raise CompileRefused('independent banded source resolvent failed') from error
    if not np.isfinite(interior).all():
        raise CompileRefused('independent source resolvent returned a nonfinite field')
    return np.concatenate(([boundary[0]],interior,[boundary[1]]))


@dataclass(frozen=True)
class CompiledKnownSource:
    model: BirthDeath
    row_condition_numbers: tuple
    row_smallest_singular_values: tuple
    equation_scaled_max_abs: float
    equation_backward_error: float
    forward_field_scaled_max_abs: float
    field_units: tuple
    field_scales: tuple
    source_units: tuple
    time_unit: str
    scope: str = 'conditional operator inverse from supplied full fields and known sources'


def compile_known_sources(first, second, *, max_condition=1e10,
                          singular_floor=1e-13, minimum_rate=0., maximum_rate=None,
                          field_tolerance=1e-9, equation_tolerance=1e-10):
    """Solve each physical rate row, including a one-rate reflecting cap.

    Row normalization uses declared field scales, never a vanishing contrast.
    An all-zero discount is allowed: nonzero known sources can identify time.
    Every returned model is independently re-solved with a banded resolvent.
    """
    controls=(max_condition,singular_floor,minimum_rate,field_tolerance,equation_tolerance)
    if (not all(np.isfinite(x) for x in controls) or max_condition<1
            or min(singular_floor,minimum_rate,field_tolerance,equation_tolerance)<0
            or (maximum_rate is not None and
                (not np.isfinite(maximum_rate) or maximum_rate<=minimum_rate))):
        raise ValueError('invalid conditioning, error or rate budgets')
    if (first.values.shape!=second.values.shape or first.topology!=second.topology
            or first.time_unit!=second.time_unit):
        raise ValueError('probes must share the graph, topology and declared time unit')
    n=len(first.values)-2
    matrices=np.empty((n,2,2)); rhs=np.empty((n,2))
    with np.errstate(over='raise',invalid='raise',divide='raise'):
        try:
            for k,probe in enumerate((first,second)):
                field=probe.values/probe.field_scale
                source=probe.source/probe.field_scale
                matrices[:,k,0]=field[:-2]-field[1:-1]
                matrices[:,k,1]=field[2:]-field[1:-1]
                rhs[:,k]=probe.discount*field[1:-1]-source
        except FloatingPointError as error:
            raise CompileRefused('scaled field/source equations are unrepresentable') from error
    if not np.isfinite(matrices).all() or not np.isfinite(rhs).all():
        raise CompileRefused('scaled field/source equations must be finite')
    rates=np.empty((n,2)); conditions=[]; smallest=[]
    backward_error=equation_error=0.
    for i,(matrix,target) in enumerate(zip(matrices,rhs)):
        reflecting=first.topology=='reflecting_upper' and i==n-1
        if reflecting:
            selected=int(np.argmax(np.abs(matrix[:,0])))
            contrast=abs(float(matrix[selected,0]))
            if contrast<=singular_floor:
                raise CompileRefused(f'row {i} reflecting cap has unresolved contrast')
            rate=target[selected]/matrix[selected,0]
            row=np.array([rate,0.])
            conditions.append(1.); smallest.append(contrast)
            positive=row[:1]
        else:
            spectrum=np.linalg.svd(matrix,compute_uv=False)
            condition=float(spectrum[0]/spectrum[-1]) if spectrum[-1]>0 else float('inf')
            if spectrum[-1]<=singular_floor or condition>max_condition:
                raise CompileRefused(f'row {i} is unresolved at the declared field scales')
            try:
                row=np.linalg.solve(matrix,target)
            except np.linalg.LinAlgError as error:
                raise CompileRefused(f'row {i} cannot be inverted') from error
            conditions.append(condition); smallest.append(float(spectrum[-1])); positive=row
        if (not np.isfinite(row).all() or np.any(positive<=minimum_rate)
                or (maximum_rate is not None and np.any(positive>maximum_rate))):
            raise CompileRefused(f'row {i} gives inadmissible rates')
        with np.errstate(over='raise',invalid='raise'):
            try:
                residual=float(np.max(np.abs(matrix@row-target)))
                physical_matrix=matrix[:,:1] if reflecting else matrix
                denominator=float(np.linalg.norm(physical_matrix,ord=np.inf)*np.linalg.norm(row,ord=np.inf)
                                  +np.linalg.norm(target,ord=np.inf))
            except FloatingPointError as error:
                raise CompileRefused('rate-equation residual is unrepresentable') from error
        if not np.isfinite(residual) or not np.isfinite(denominator) or denominator<=0:
            raise CompileRefused('rate-equation residual scale is unresolved')
        relative=residual/denominator
        if relative>equation_tolerance:
            raise CompileRefused(f'row {i} does not satisfy both known-source equations')
        rates[i]=row; equation_error=max(equation_error,residual); backward_error=max(backward_error,relative)
    model=BirthDeath(rates[:,0],rates[:,1],first.topology)
    forward_error=0.
    for probe in (first,second):
        resolved=_banded_forward(model,probe)
        with np.errstate(over='raise',invalid='raise',divide='raise'):
            try:
                discrepancy=float(np.max(np.abs(resolved/probe.field_scale-probe.values/probe.field_scale)))
            except FloatingPointError as error:
                raise CompileRefused('forward field comparison is unrepresentable') from error
        if not np.isfinite(discrepancy) or discrepancy>field_tolerance:
            raise CompileRefused('compiled model fails independent known-source forward validation')
        forward_error=max(forward_error,discrepancy)
    return CompiledKnownSource(model,tuple(conditions),tuple(smallest),equation_error,backward_error,
        forward_error,(first.field_unit,second.field_unit),(first.field_scale,second.field_scale),
        (first.source_unit,second.source_unit),first.time_unit)
