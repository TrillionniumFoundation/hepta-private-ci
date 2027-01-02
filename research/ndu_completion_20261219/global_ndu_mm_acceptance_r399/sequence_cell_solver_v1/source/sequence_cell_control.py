"""SOURCE_ONLY exact sequence expectation plus complete auxiliary-domain cover.

No complete-policy enumeration, old solver calls, or square roots are used.
The sole public admission entry is solve_sequence_cells on the original tree.
"""
from fractions import Fraction as F
from finite_terminal_control import Arithmetic
from sequence_information import admit_sequence, optimize_sequence, require, scope

MAX_CELLS=127


def _cell(plan, arithmetic, journal, bounds, parent):
    row={'id':len(journal['cells']),'parent':parent,'mean_interval':bounds[0],
         'rate_interval':bounds[1],'status':'ENTERED','coordinates':{},
         'oracle':{},'geometry':{},'split':None}
    journal['cells'].append(row);journal['current_cell']=row['id']
    coordinate=row['coordinates'];geometry=row['geometry'];tree=plan.problem.tree
    with scope(arithmetic,coordinate,'cell_coordinates'):
        coordinate['mean_sum']=arithmetic.add(*bounds[0])
        coordinate['center']=arithmetic.div(coordinate['mean_sum'],F(2))
        coordinate['mean_width']=arithmetic.sub(bounds[0][1],bounds[0][0])
        coordinate['mean_radius']=arithmetic.div(coordinate['mean_width'],F(2))
        coordinate['rate_sum']=arithmetic.add(*bounds[1])
        coordinate['rate']=arithmetic.div(coordinate['rate_sum'],F(2))
        coordinate['rate_width']=arithmetic.sub(bounds[1][1],bounds[1][0])
        coordinate['rate_radius']=arithmetic.div(coordinate['rate_width'],F(2))
        require(coordinate['rate']>0,'positive cell center rate')
    row['oracle_result']=optimize_sequence(plan,arithmetic,row['oracle'],
                                          rate=coordinate['rate'],center=coordinate['center'])
    row['lower_candidate']=row['oracle_result']['value']
    with scope(arithmetic,geometry,'quadratic_contact_cell_bound'):
        geometry['mean_radius_square']=arithmetic.mul(coordinate['mean_radius'],coordinate['mean_radius'])
        geometry['mean_error']=arithmetic.mul(coordinate['rate'],geometry['mean_radius_square'])
        geometry['rate_radius_square']=arithmetic.mul(coordinate['rate_radius'],coordinate['rate_radius'])
        geometry['rate_factor']=arithmetic.div(journal['domain']['delta_variance_bound'],coordinate['rate'])
        geometry['rate_error']=arithmetic.mul(geometry['rate_factor'],geometry['rate_radius_square'])
        geometry['error']=arithmetic.add(geometry['mean_error'],geometry['rate_error'])
        geometry['unclipped_upper']=arithmetic.add(row['lower_candidate'],geometry['error'])
    upper=min(tree.upper,geometry['unclipped_upper'])
    if parent is not None:
        upper=min(upper,journal['cells'][parent]['upper'])
    row.update(upper=upper,status='COMPLETE')
    journal['cells_completed']+=1;journal['current_cell']=None
    incumbent=journal['incumbent_cell']
    if incumbent is None or row['lower_candidate']>journal['cells'][incumbent]['lower_candidate']:
        journal['incumbent_cell']=row['id']
    return row['id']


def _verify_cut(cells,active):
    require(len(active)==len(set(active)),'duplicate active cover cell')
    active_set=set(active)
    visited=set();leaves=[];stack=[0]
    while stack:
        index=stack.pop()
        require(index not in visited,'cover graph is not a tree');visited.add(index)
        cell=cells[index];require(cell['status']=='COMPLETE','unfinished cell in complete cover')
        split=cell['split']
        if index in active_set:
            leaves.append(index);continue
        require(split is not None and len(split['children'])==2,'nonleaf without two completed children')
        first,second=split['children'];axis=split['axis'];cut=split['cut']
        require(axis in ('mean','rate'),'unknown split axis')
        left,right=cells[first],cells[second]
        require(left['parent']==index and right['parent']==index,'split parent identity')
        field='mean_interval' if axis=='mean' else 'rate_interval'
        other='rate_interval' if axis=='mean' else 'mean_interval'
        low,high=cell[field]
        require(low<cut<high and left[field]==(low,cut) and right[field]==(cut,high),
                'children do not exactly cover parent interval')
        require(left[other]==cell[other] and right[other]==cell[other],'other split axis changed')
        stack.extend((second,first))
    require(set(leaves)==set(active),'active cells are not the complete committed leaf cut')
    return tuple(sorted(leaves))


def _snapshot(arithmetic,journal):
    cells=journal['cells'];cut=_verify_cut(cells,journal['active_cells'])
    best=journal['incumbent_cell'];lower=cells[best]['lower_candidate']
    upper=max(cells[index]['upper'] for index in cut)
    row={'active_cells':cut,'incumbent_cell':best,'lower':lower,'upper':upper,'complete':False}
    journal['current_bound']=row
    with scope(arithmetic,row,'global_complete_cover_gap'):
        row['gap']=arithmetic.sub(upper,lower)
        require(row['gap']>=0,'complete cover upper below feasible global lower')
    row['complete']=True;journal['bound_snapshots'].append(row)
    journal['current_bound']=None
    return row


def _result(journal,status,bound):
    cell=journal['cells'][bound['incumbent_cell']]
    result={'status':status,'requested_tolerance':journal['tolerance'],
            'global_lower':bound['lower'],'global_upper':bound['upper'],'gap_upper':bound['gap'],
            'complete_domain_cover':True,'tolerance_met':bound['gap']<=journal['tolerance'],
            'selected_cell':cell['id'],'selected_policy':cell['oracle_result'],
            'active_cells':bound['active_cells'],'cell_attempts':len(journal['cells']),
            'cells_completed':journal['cells_completed'],'scope':'complete_declared_free_information_class',
            'physical_information_admitted':False,'physical_law_admitted':False,
            'action_completeness_admitted':False,'paid_cost_admitted':False}
    journal.update(status=status,returned_result=result)
    return result


def solve_sequence_cells(problem,tolerance,journal,*,max_cells=MAX_CELLS):
    """Return bounds for the complete declared information-policy class.

    CELL_BUDGET_LIMIT is a valid coarse bound, never a requested-tolerance claim.
    Arithmetic rejection raises with the current caller-owned prefix retained.
    Zero tolerance has no general finite-termination guarantee.
    """
    require(type(journal) is dict and not journal,'fresh cell solver journal')
    journal.update(status='ENTERED',input=problem,tolerance=tolerance,max_cells=max_cells,
                   admission={},domain={},cells=[],cells_completed=0,incumbent_cell=None,
                   active_cells=[],bound_snapshots=[],current_bound=None,current_cell=None,
                   current_split=None,first_error=None,old_solver_calls=0,
                   complete_policy_enumerations=0,square_root_calls=0,
                   model_calls=0,physical_information_admitted=False,physical_law_admitted=False,
                   action_completeness_admitted=False,paid_cost_admitted=False)
    arithmetic=Arithmetic(journal)
    try:
        arithmetic.checked(tolerance)
        require(tolerance>=0,'nonnegative exact tolerance required')
        require(type(max_cells) is int and 1<=max_cells<=MAX_CELLS,'bounded cell count required')
        plan=admit_sequence(problem,arithmetic,journal['admission'])
        journal['sequence_plan']=plan
        if problem.tree.beta==0:
            journal['mean_oracle']={}
            expected=optimize_sequence(plan,arithmetic,journal['mean_oracle'],mean_only=True)
            result={'status':'MEAN_OPTIMAL','requested_tolerance':tolerance,
                    'global_lower':expected['value'],'global_upper':expected['value'],'gap_upper':F(0),
                    'tolerance_met':True,'auxiliary_domain_required':False,
                    'selected_policy':expected,'cell_attempts':0,'cells_completed':0,
                    'scope':'complete_declared_free_information_class',
                    'physical_information_admitted':False,'physical_law_admitted':False,
                    'action_completeness_admitted':False,'paid_cost_admitted':False}
            journal.update(status='MEAN_OPTIMAL',returned_result=result)
            return result
        domain=journal['domain'];tree=problem.tree
        domain.update(mean_interval=(tree.lower,tree.upper),old_scale_upper=tree.lambda_upper)
        with scope(arithmetic,domain,'contact_domain_from_original_support_gate'):
            domain['diameter']=arithmetic.sub(tree.upper,tree.lower)
            domain['diameter_square']=arithmetic.mul(domain['diameter'],domain['diameter'])
            domain['variance_bound']=arithmetic.div(domain['diameter_square'],F(4))
            domain['delta_variance_bound']=arithmetic.add(tree.delta,domain['variance_bound'])
            domain['rate_high']=arithmetic.div(tree.beta,F(2))
            domain['effective_scale_upper']=F(1) if domain['diameter']==0 else tree.lambda_upper
            domain['rate_low']=arithmetic.div(domain['rate_high'],domain['effective_scale_upper'])
            require(domain['rate_low']>0,'positive rational lower auxiliary rate')
        domain['rate_interval']=(domain['rate_low'],domain['rate_high'])
        bounds=(domain['mean_interval'],domain['rate_interval'])
        root=_cell(plan,arithmetic,journal,bounds,None)
        journal['active_cells'].append(root)
        bound=_snapshot(arithmetic,journal)
        while bound['gap']>tolerance:
            if len(journal['cells'])+2>max_cells:
                return _result(journal,'CELL_BUDGET_LIMIT',bound)
            active=journal['active_cells']
            parent=max(active,key=lambda index:journal['cells'][index]['upper'])
            row=journal['cells'][parent];geometry=row['geometry']
            m0,m1=row['mean_interval'];r0,r1=row['rate_interval']
            if m0<m1 and (r0==r1 or geometry['mean_error']>=geometry['rate_error']):
                axis='mean';cut=row['coordinates']['center']
                left=((m0,cut),(r0,r1));right=((cut,m1),(r0,r1))
            else:
                require(r0<r1,'positive gap without any splittable parameter axis')
                axis='rate';cut=row['coordinates']['rate']
                left=((m0,m1),(r0,cut));right=((m0,m1),(cut,r1))
            split={'parent':parent,'axis':axis,'cut':cut,'children':[],
                   'committed':False,'stage':'FIRST_CHILD'}
            row['split']=split;journal['current_split']=split
            first=_cell(plan,arithmetic,journal,left,parent)
            split['children'].append(first);split['stage']='SECOND_CHILD'
            bound=_snapshot(arithmetic,journal)
            second=_cell(plan,arithmetic,journal,right,parent)
            split['children'].append(second);split['stage']='READY_TO_COMMIT'
            replacement=[index for index in active if index!=parent]+[first,second]
            journal['active_cells']=replacement
            split['committed']=True
            split['stage']='COMMITTED';journal['current_split']=None
            bound=_snapshot(arithmetic,journal)
        return _result(journal,'TOLERANCE_MET',bound)
    except BaseException as error:
        journal['status']='FAILED'
        journal['first_error']={'type':type(error).__name__,'message':str(error)}
        raise
    finally:
        journal['arithmetic_operations']=arithmetic.operations
        journal['maximum_fraction_bits']=arithmetic.maximum_bits
