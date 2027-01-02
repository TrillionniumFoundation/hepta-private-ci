"""Independent perfect-recall sequence admission and fixed-utility optimization.

The old tree admission and Arithmetic are unchanged. The old information
enumeration entry is not called or weakened; this is a new structural entry.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction as F
from finite_terminal_control import Arithmetic, Terminal, Branch, admit
from information_partition import InformationProblem

MAX_SEQUENCES = 32
MAX_INFORMATION_CHARS = 64


def require(condition, message):
    if not condition:
        raise ValueError(message)


@contextmanager
def scope(arithmetic, row, name):
    previous, stage = arithmetic.journal, arithmetic.stage
    row['checked_before'] = arithmetic.operations
    arithmetic.journal, arithmetic.stage = row, name
    try:
        yield
    finally:
        row['checked_after'] = arithmetic.operations
        row['maximum_fraction_bits'] = arithmetic.maximum_bits
        arithmetic.journal, arithmetic.stage = previous, stage


@dataclass(frozen=True)
class Group:
    identity: str
    parent: int
    labels: tuple
    children: tuple
    members: tuple


@dataclass(frozen=True)
class SequencePlan:
    problem: InformationProblem
    sequences: tuple
    groups: tuple
    node_sequence: tuple
    node_action_indices: tuple
    chance: tuple
    policy_count: int


def admit_sequence(problem, arithmetic, journal):
    require(type(journal) is dict and not journal, 'fresh sequence admission journal')
    journal.update(status='ENTERED', input=problem, original_tree={}, histories=[],
                   sequences=[()], groups=[], current_node=None, current_edge=None,
                   policy_product=[], first_error=None)
    try:
        require(type(problem) is InformationProblem, 'original InformationProblem required')
        require(type(arithmetic) is Arithmetic, 'shared original Arithmetic required')
        with scope(arithmetic,journal['original_tree'],'original_tree_admission'):
            admit(problem.tree,arithmetic)
        nodes, identities = problem.tree.nodes, problem.node_information
        require(type(identities) is tuple and len(identities) == len(nodes),
                'one original information entry per node')
        histories=[None]*len(nodes); histories[0]=()
        node_sequences=[None]*len(nodes); node_sequences[0]=0
        chance=[None]*len(nodes); chance[0]=F(1)
        node_indices=[None]*len(nodes)
        journal.update(histories=histories,node_sequence=node_sequences,chance=chance,
                       node_action_indices=node_indices)
        sequences=journal['sequences']; sequence_index={():0}
        groups=journal['groups']; by_identity={}; count=1
        with scope(arithmetic,journal,'sequence_structure_and_chance'):
            for index,node in enumerate(nodes):
                journal['current_node']=index
                journal['current_edge']=None
                history=histories[index]; identity=identities[index]
                require(history is not None and chance[index] is not None, 'forward history prefix')
                if type(node) is Terminal:
                    require(identity is None, 'terminal information must be None')
                    continue
                require(type(node) is Branch, 'original Branch required')
                require(type(identity) is str and 0<len(identity)<=MAX_INFORMATION_CHARS,
                        'bounded information identity')
                require(all(old!=identity for old,_ in history), 'information revisited on one history')
                labels=tuple(sorted(action.name for action in node.actions))
                indices={action.name:i for i,action in enumerate(node.actions)}
                node_indices[index]=tuple((label,indices[label]) for label in labels)
                if identity in by_identity:
                    group=groups[by_identity[identity]]
                    require(group['labels']==labels, 'information action labels mismatch')
                    require(group['history']==history, 'perfect recall prefix mismatch')
                    group['members'].append(index)
                else:
                    children=[]
                    for label in labels:
                        prefix=history+((identity,label),)
                        require(prefix not in sequence_index, 'sequence already assigned')
                        child=len(sequences)
                        require(child<MAX_SEQUENCES, 'sequence structure cap')
                        sequences.append(prefix); sequence_index[prefix]=child; children.append(child)
                    group={'identity':identity,'history':history,'parent':node_sequences[index],
                           'labels':labels,'children':tuple(children),'members':[index]}
                    by_identity[identity]=len(groups); groups.append(group)
                    count*=len(labels)
                    require(count.bit_length()<=65, 'finite policy-product accounting bound')
                    journal['policy_product'].append((identity,len(labels),count))
                child_by_label=dict(zip(group['labels'],group['children']))
                for ai,action in enumerate(node.actions):
                    for ei,(probability,child) in enumerate(action.transitions):
                        edge={'node':index,'action':ai,'label':action.name,'edge':ei,
                              'child':child,'probability':probability,'parent_chance':chance[index]}
                        journal['current_edge']=edge
                        require(histories[child] is None, 'duplicate original history assignment')
                        histories[child]=history+((identity,action.name),)
                        node_sequences[child]=child_by_label[action.name]
                        edge['returned_chance']=arithmetic.mul(chance[index],probability)
                        chance[child]=edge['returned_chance']
            journal['current_edge']=None
        require(len(sequences)<=len(nodes), 'sequence count exceeds unfolded node count')
        frozen_groups=tuple(Group(g['identity'],g['parent'],g['labels'],g['children'],tuple(g['members']))
                            for g in groups)
        plan=SequencePlan(problem,tuple(sequences),frozen_groups,tuple(node_sequences),
                          tuple(node_indices),tuple(chance),count)
        journal.update(status='ADMITTED_DECLARED_FREE_INFORMATION_CLASS',current_node=None,
                       policy_count=count,sequence_count=len(sequences),
                       old_enumeration_entry_called=False,physical_information_admitted=False,
                       physical_law_admitted=False,paid_cost_admitted=False)
        return plan
    except BaseException as error:
        journal['status']='FAILED';journal['first_error']={'type':type(error).__name__,'message':str(error)}
        raise


def optimize_sequence(plan, arithmetic, journal, *, rate=None, center=None, mean_only=False):
    """Internal oracle: plan must be the current admit_sequence return object.

    This function does not admit an externally reconstructed SequencePlan.
    The public cell solver owns admission and never accepts such a plan.
    """
    require(type(journal) is dict and not journal, 'fresh sequence oracle journal')
    journal.update(status='ENTERED', rate=rate, center=center, mean_only=mean_only,
                   parameters={}, coefficients=[], terminal_rows=[], current_terminal=None,
                   reverse_rows=[], current_sequence=None, assignment=[], first_error=None)
    try:
        require(type(plan) is SequencePlan, 'current admitted sequence plan required')
        require(type(arithmetic) is Arithmetic and type(mean_only) is bool,
                'original shared arithmetic and Boolean mode required')
        tree=plan.problem.tree; parameters=journal['parameters']
        with scope(arithmetic,parameters,'fixed_utility_parameters'):
            if mean_only:
                require(tree.beta==0 and rate is None and center is None, 'mean mode requires beta zero')
                parameters.update(linear=F(1),constant=F(0))
            else:
                arithmetic.checked(rate); arithmetic.checked(center)
                require(tree.beta>0 and rate>0 and tree.lower<=center<=tree.upper,
                        'positive quadratic rate and supported center required')
                parameters['twice_rate']=arithmetic.mul(F(2),rate)
                parameters['linear_offset']=arithmetic.mul(parameters['twice_rate'],center)
                parameters['linear']=arithmetic.add(F(1),parameters['linear_offset'])
                parameters['beta_delta']=arithmetic.mul(tree.beta,tree.delta)
                parameters['center_square']=arithmetic.mul(center,center)
                parameters['center_delta']=arithmetic.add(parameters['center_square'],tree.delta)
                parameters['rate_term']=arithmetic.mul(rate,parameters['center_delta'])
                parameters['beta_square']=arithmetic.mul(tree.beta,tree.beta)
                parameters['beta_square_delta']=arithmetic.mul(parameters['beta_square'],tree.delta)
                parameters['four_rate']=arithmetic.mul(F(4),rate)
                parameters['reciprocal_term']=arithmetic.div(parameters['beta_square_delta'],parameters['four_rate'])
                parameters['first_difference']=arithmetic.sub(parameters['beta_delta'],parameters['rate_term'])
                parameters['constant']=arithmetic.sub(parameters['first_difference'],parameters['reciprocal_term'])
        coefficients=[F(0)]*len(plan.sequences); journal['coefficients']=coefficients
        for index,node in enumerate(tree.nodes):
            if type(node) is not Terminal:
                continue
            sequence=plan.node_sequence[index]
            row={'node':index,'sequence':sequence,'chance':plan.chance[index],
                 'payoff':node.payoff,'coefficient_before':coefficients[sequence]}
            journal['terminal_rows'].append(row);journal['current_terminal']=row
            with scope(arithmetic,row,'terminal_sequence_coefficient'):
                if mean_only:
                    row['utility']=node.payoff
                else:
                    row['square']=arithmetic.mul(node.payoff,node.payoff)
                    row['linear']=arithmetic.mul(parameters['linear'],node.payoff)
                    row['penalty']=arithmetic.mul(rate,row['square'])
                    row['utility']=arithmetic.sub(row['linear'],row['penalty'])
                row['weighted']=arithmetic.mul(row['chance'],row['utility'])
                row['coefficient_after']=arithmetic.add(coefficients[sequence],row['weighted'])
                coefficients[sequence]=row['coefficient_after']
            row['complete']=True
        journal['current_terminal']=None
        values=[None]*len(plan.sequences); local_choices={}
        children=[[] for _ in plan.sequences]
        for index,group in enumerate(plan.groups):
            children[group.parent].append(index)
        journal.update(sequence_values=values,local_choices=local_choices)
        for sequence in range(len(plan.sequences)-1,-1,-1):
            row={'sequence':sequence,'coefficient':coefficients[sequence],
                 'groups':[],'partial_values':[],'current_group':None}
            journal['reverse_rows'].append(row);journal['current_sequence']=row
            value=coefficients[sequence]
            with scope(arithmetic,row,'reverse_sequence_value'):
                for group_index in children[sequence]:
                    group=plan.groups[group_index]
                    action_values=tuple((label,child,values[child])
                                        for label,child in zip(group.labels,group.children))
                    current={'identity':group.identity,'action_values':action_values}
                    row['groups'].append(current);row['current_group']=current
                    require(all(v is not None for _,_,v in action_values),'reverse sequence dependency')
                    chosen=0
                    for index in range(1,len(action_values)):
                        if action_values[index][2]>action_values[chosen][2]:
                            chosen=index
                    current['chosen_index']=chosen
                    current['chosen_label']=group.labels[chosen]
                    current['returned_value']=action_values[chosen][2]
                    local_choices[group.identity]=chosen
                    value=arithmetic.add(value,current['returned_value'])
                    row['partial_values'].append(value)
                row['current_group']=None;row['returned_value']=value
                values[sequence]=value
            row['complete']=True
        journal['current_sequence']=None
        realization=[0]*len(plan.sequences);realization[0]=1
        choices={};journal.update(realization=realization,choices=choices,current_assignment=None)
        for group in plan.groups:
            parent=realization[group.parent]
            chosen=local_choices[group.identity] if parent else 0
            row={'identity':group.identity,'parent_sequence':group.parent,'parent_realization':parent,
                 'label':group.labels[chosen],'child_sequence':group.children[chosen],
                 'off_path_canonicalized':not bool(parent),'node_choices':[]}
            journal['assignment'].append(row);journal['current_assignment']=row
            for index,child in enumerate(group.children):
                realization[child]=parent*int(index==chosen)
            for node in group.members:
                action_index=dict(plan.node_action_indices[node])[group.labels[chosen]]
                choices[node]=action_index;row['node_choices'].append((node,action_index))
        journal['current_assignment']=None
        reconstruction={'partial_sums':[],'current_sequence':None}
        journal['objective_reconstruction']=reconstruction
        value=F(0)
        with scope(arithmetic,reconstruction,'selected_realization_objective'):
            for index,coefficient in enumerate(coefficients):
                reconstruction['current_sequence']=(index,realization[index],coefficient)
                if realization[index]:
                    value=arithmetic.add(value,coefficient)
                    reconstruction['partial_sums'].append((index,value))
            reconstruction['returned_expectation']=value
            require(value==values[0],'selected realization does not reproduce sequence optimum')
            reconstruction['with_constant']=arithmetic.add(parameters['constant'],value)
            reconstruction['current_sequence']=None
        result={'value':reconstruction['with_constant'],'choices':choices,
                'assignment':tuple((row['identity'],row['label']) for row in journal['assignment']),
                'rate':rate,'center':center,'mean_only':mean_only,
                'sequence_count':len(plan.sequences),'policy_count':plan.policy_count,
                'scope':'complete_declared_free_information_class',
                'physical_information_admitted':False,'physical_law_admitted':False,
                'action_completeness_admitted':False,'paid_cost_admitted':False}
        journal.update(status='COMPLETE',returned_result=result)
        return result
    except BaseException as error:
        journal['status']='FAILED'
        journal['first_error']={'type':type(error).__name__,'message':str(error)}
        raise
