"""Seven new fixed constructions; SOURCE_ONLY until separately frozen execution.

Expected rationals are paper-derived; no old oracle, optimizer, or root routine.
"""
from fractions import Fraction as F
from finite_terminal_control import Terminal,Action,Branch,Problem
from information_partition import InformationProblem
from sequence_cell_control import solve_sequence_cells


def hidden_problem(*,observable=False,beta=F(1,4)):
    nodes=(Branch((Action('observe',((F(1,3),1),(F(2,3),2))),)),
           Branch((Action('left',((F(1),3),)),Action('right',((F(1),4),)))),
           Branch((Action('right',((F(1),5),)),Action('left',((F(1),6),)))),
           Terminal(F(0)),Terminal(F(-2)),Terminal(F(0)),Terminal(F(-1)))
    identities=('entry','h1','h2',None,None,None,None) if observable else (
                'entry','h','h',None,None,None,None)
    return InformationProblem(Problem(nodes,beta,F(1),F(-2),F(0),F(3,2)),identities)


def scale_problem():
    nodes=[Branch((Action('observe',tuple((F(1,10),1+i) for i in range(10))),))]
    for i in range(10):
        nodes.append(Branch((Action('keep',((F(1),11+2*i),)),
                             Action('raise',((F(1),12+2*i),)))))
    for _ in range(10):
        nodes.extend((Terminal(F(-1)),Terminal(F(0))))
    return InformationProblem(Problem(tuple(nodes),F(1,2),F(1),F(-1),F(0),F(5,4)),
                              ('entry',)+tuple('I%02d'%i for i in range(10))+(None,)*20)


def degenerate_problem():
    return InformationProblem(Problem((Terminal(F(-3,4)),),F(1,2),F(1),F(-3,4),
                                      F(-3,4),F(2)),(None,))


def qualify(report):
    if type(report) is not dict or report:
        raise ValueError('fresh qualification report')
    report.update(status='ENTERED',calls=[],checks=[],calls_entered=0,calls_returned=0,
                  current_case=None,current_check=None,first_error=None,old_qualification_replays=0,
                  h_calls=0,model_calls=0,provider_calls=0,square_root_calls=0)

    def check(name,actual,expected):
        report['current_check']=name
        row={'name':name,'actual':actual,'expected':expected}
        report['checks'].append(row)
        row['passed']=actual==expected
        if not row['passed']:
            raise AssertionError(name)

    def run(name,problem,tolerance,limit,expected):
        row={'name':name,'input':problem,'tolerance':tolerance,'max_cells':limit,
             'journal':{},'status':'ENTERED','first_error':None}
        report['calls'].append(row);report['current_case']=name;report['calls_entered']+=1
        try:
            returned=solve_sequence_cells(problem,tolerance,row['journal'],max_cells=limit)
            row['returned']=returned;row['status']='RETURNED';report['calls_returned']+=1
            for key,value in expected.items():
                actual=row['journal']['arithmetic_operations'] if key=='checked_calls' else returned[key]
                check(name+'.'+key,actual,value)
            check(name+'.declared_scope',returned['scope'],'complete_declared_free_information_class')
            for key in ('physical_information_admitted','physical_law_admitted',
                        'action_completeness_admitted','paid_cost_admitted'):
                check(name+'.'+key,returned[key],False)
            check(name+'.zero_old_solver',row['journal']['old_solver_calls'],0)
            check(name+'.zero_policy_enumeration',row['journal']['complete_policy_enumerations'],0)
            check(name+'.zero_root',row['journal']['square_root_calls'],0)
            row['status']='CHECKED'
            return row
        except BaseException as error:
            failure={'type':type(error).__name__,'message':str(error)}
            row['first_error']=failure;row['status']='FAILED'
            if report['first_error'] is None:
                report['first_error']={'case':name,**failure}
            report['status']='FAILED'
            raise

    try:
        s1=run('S01',scale_problem(),F(1,16),127,
               {'status':'TOLERANCE_MET','global_lower':F(-17,288),'global_upper':F(0),
                'gap_upper':F(17,288),'cells_completed':1,'cell_attempts':1,'checked_calls':303})
        check('S01.policy_count',s1['returned']['selected_policy']['policy_count'],1024)
        check('S01.sequence_count',s1['returned']['selected_policy']['sequence_count'],22)
        check('S01.assignment',s1['returned']['selected_policy']['assignment'],
              (('entry','observe'),)+tuple(('I%02d'%i,'raise') for i in range(10)))
        s2=run('S02',hidden_problem(),F(1,8),127,
               {'status':'TOLERANCE_MET','global_lower':F(-127,180),'global_upper':F(-427,720),
                'gap_upper':F(9,80),'cells_completed':1,'cell_attempts':1,'checked_calls':101})
        check('S02.assignment',s2['returned']['selected_policy']['assignment'],(('entry','observe'),('h','left')))
        check('S02.reordered_physical_indices',s2['returned']['selected_policy']['choices'],{0:0,1:0,2:1})
        check('S02.policy_count',s2['returned']['selected_policy']['policy_count'],2)
        check('S02.sequence_count',s2['returned']['selected_policy']['sequence_count'],4)
        s3=run('S03',hidden_problem(observable=True),F(1,8),127,
               {'status':'TOLERANCE_MET','global_lower':F(-13,120),'global_upper':F(0),
                'gap_upper':F(13,120),'cells_completed':1,'cell_attempts':1,'checked_calls':103})
        check('S03.assignment',s3['returned']['selected_policy']['assignment'],
              (('entry','observe'),('h1','left'),('h2','right')))
        check('S03.physical_indices',s3['returned']['selected_policy']['choices'],{0:0,1:0,2:0})
        check('S03.policy_count',s3['returned']['selected_policy']['policy_count'],4)
        check('S03.sequence_count',s3['returned']['selected_policy']['sequence_count'],6)
        s4=run('S04',hidden_problem(beta=F(0)),F(0),127,
               {'status':'MEAN_OPTIMAL','global_lower':F(-2,3),'global_upper':F(-2,3),
                'gap_upper':F(0),'cells_completed':0,'cell_attempts':0,'checked_calls':48})
        check('S04.no_rate',s4['returned']['selected_policy']['rate'],None)
        check('S04.tie_label',s4['returned']['selected_policy']['assignment'],(('entry','observe'),('h','left')))
        s5=run('S05',degenerate_problem(),F(0),127,
               {'status':'TOLERANCE_MET','global_lower':F(-3,4),'global_upper':F(-3,4),
                'gap_upper':F(0),'cells_completed':1,'cell_attempts':1,'checked_calls':58})
        check('S05.original_nontight_scale',s5['journal']['domain']['old_scale_upper'],F(2))
        check('S05.effective_scale',s5['journal']['domain']['effective_scale_upper'],F(1))
        check('S05.rate_degeneracy',s5['journal']['domain']['rate_interval'],(F(1,4),F(1,4)))
        check('S05.mean_degeneracy',s5['journal']['domain']['mean_interval'],(F(-3,4),F(-3,4)))
        check('S05.empty_assignment',s5['returned']['selected_policy']['assignment'],())
        check('S05.terminal_prefix',s5['journal']['cells'][0]['oracle']['coefficients'],[F(-39,64)])
        s6=run('S06',hidden_problem(),F(0),1,
               {'status':'CELL_BUDGET_LIMIT','global_lower':F(-127,180),'global_upper':F(-427,720),
                'gap_upper':F(9,80),'cells_completed':1,'cell_attempts':1,'checked_calls':101})
        check('S06.not_tolerance_met',s6['returned']['tolerance_met'],False)
        check('S06.parent_cut',s6['returned']['active_cells'],(0,))
        check('S06.completed_snapshot_count',len(s6['journal']['bound_snapshots']),1)
        check('S06.no_pending_child',s6['journal']['current_split'],None)
        s7=run('S07',hidden_problem(),F(1,20),127,
               {'status':'TOLERANCE_MET','global_lower':F(-223,320),'global_upper':F(-53,80),
                'gap_upper':F(11,320),'cells_completed':3,'cell_attempts':3,'checked_calls':223})
        cells=s7['journal']['cells'];snapshots=s7['journal']['bound_snapshots']
        check('S07.left_H',cells[1]['lower_candidate'],F(-2207,2880))
        check('S07.left_U',cells[1]['upper'],F(-527,720))
        check('S07.local_U_below_global_L',cells[1]['upper']<cells[0]['lower_candidate'],True)
        check('S07.parent_until_two_children',snapshots[1]['active_cells'],(0,))
        check('S07.complete_child_cut',snapshots[2]['active_cells'],(1,2))
        check('S07.selected_right',s7['returned']['selected_cell'],2)
        check('S07.one_committed_split',cells[0]['split']['children'],[1,2])
        report['current_case']='TOTAL'
        totals={'checked_calls':sum(row['journal']['arithmetic_operations'] for row in report['calls']),
                'cells':sum(row['journal']['cells_completed'] for row in report['calls']),
                'oracle_calls':sum(row['journal']['cells_completed']+int('mean_oracle' in row['journal'])
                                   for row in report['calls'])}
        report['totals']=totals
        check('TOTAL.calls_entered',report['calls_entered'],7)
        check('TOTAL.calls_returned',report['calls_returned'],7)
        check('TOTAL.checked_calls',totals['checked_calls'],937)
        check('TOTAL.complete_cells',totals['cells'],8)
        check('TOTAL.complete_oracles',totals['oracle_calls'],9)
        report.update(status='PASS',current_case=None,current_check=None)
        return report
    except BaseException as error:
        failure={'type':type(error).__name__,'message':str(error),
                 'case':report['current_case'],'check':report['current_check']}
        if report['first_error'] is None:
            report['first_error']=failure
        if report['calls'] and report['calls'][-1]['name']==report['current_case']:
            row=report['calls'][-1]
            if row['first_error'] is None:
                row['first_error']=failure;row['status']='FAILED_CHECK'
        report['status']='FAILED'
        raise
