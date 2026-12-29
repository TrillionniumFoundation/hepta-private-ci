"""Purely artificial local data. No workflow queries, no outcomes from the panel."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from unittest import TestCase, main

import gate as g
import preflight as f

ROWS = g.TABLE['rows']
R = ROWS[0]['repo']
START, END, STOP = g.w.START, g.w.END, g.w.CUTOFF
MID = '2026-12-29T12:00:00Z'
LATER = '2026-12-29T13:00:00Z'
LAST = '2026-12-30T14:59:59Z'


def event(i=0, j=0, **changes):
    src = ROWS[i]
    number = 8_000_000_000 + 1000*i+j
    return dict(repository=dict(id=g.w._ids[src['repo']], full_name=src['repo']),
                head_branch=src['branch'], event='push', workflow_id=src['workflow'],
                id=9_000_000_000_000+number, run_number=number, run_attempt=1,
                head_sha=f'{number:040x}', created_at=START, updated_at=MID,
                status='completed', conclusion='success') | changes


def page(*rows):
    return [dict(page=1, total_count=len(rows), workflow_runs=list(rows))]


def snapshot(at=STOP, n=0, failures=0):
    return {row['repo']: dict(observed_at=at,
            pages=page(event(i, conclusion='failure' if i<failures else 'success')) if i<n else page())
            for i,row in enumerate(ROWS)}


def case(at, *rows, first=None):
    s = snapshot(at)
    s[R]['pages'] = page(*rows)
    if first:
        s[R]['attempts'] = {str(first['id']):first}
    return s


def run(*snapshots):
    return g.audit(snapshots, STOP)


def original(*snapshots):
    prior = None
    for s in snapshots:
        prior = g.original.join(g.TABLE, s, max(v['observed_at'] for v in s.values()), prior)
    return prior


class Feasibility(TestCase):
    def test_small_exhaustive(self):
        # Compare state reduction with ALL 729 assignments, independently computing deletions.
        for metric in ('brier','cost5'):
            pairs = [[f.delta(p,q,metric,y) for y in (0,1)]
                     for p,q in [(.35,.2),(.8,.05),(.12,.21),(.01,.07),(.02,.92),(.9,.25)]]
            targets = []
            for labels in product((None,0,1),repeat=6):
                if labels.count(None)>2 or min(labels.count(k) for k in (0,1))<1:
                    continue
                v = [row[y] for row,y in zip(pairs,labels) if y is not None]
                omit = [sum(v[:i]+v[i+1:])/(len(v)-1) for i in range(len(v))]
                targets.append((sum(v)/len(v),max(omit)))
            self.assertEqual(f.bounds(pairs,4,1), tuple(map(min,zip(*targets))))

    def test_report(self):
        d = f.report()
        self.assertEqual(d,json.loads((f.HERE/'feasibility.json').read_bytes()))
        self.assertEqual(d['label_and_missing_patterns'],227526817130)
        self.assertTrue(d['observational_rule_impossible'])
        stats=d['comparisons']
        for b in f.REFERENCES:
            self.assertGreater(Fraction(stats[b+'_brier']['exact_lowest_mean']),0)
            self.assertEqual(stats[b+'_cost5']['lowest_worst_leave_one_out'],0)
        self.assertEqual(stats['0.1B_cost5']['discordant_actions'],[])
        self.assertEqual(stats['jeffreys_transition_cost5']['discordant_actions'],['apache/kafka'])

    def test_independent_brier_lower_bound(self):
        # Relax all constraints except at least five failures. A missing row
        # contributes zero to the sum. Use the best non-failure for each row
        # and then pay the five cheapest upgrades to failure, plus any
        # remaining negative upgrades. A positive lower bound on the sum
        # divided by 26 also bounds the average over any smaller subset.
        stats = f.report()['comparisons']
        for ref in f.REFERENCES:
            nonfail, increments = [], []
            for row in ROWS:
                p, q = (row['p_failure'][name] for name in (f.PRIMARY,ref))
                base = min(0, Fraction(p**2-q**2))
                nonfail.append(base)
                increments.append(Fraction((p-1)**2-(q-1)**2)-base)
            increments.sort()
            lower = sum(nonfail)+sum(increments[:5])+sum(min(x,0) for x in increments[5:])
            self.assertGreater(lower,0)
            self.assertEqual(lower/26,Fraction(stats[ref+'_brier']['exact_lowest_mean']))

    def test_scorer_threshold(self):
        p = next(r['p_failure']['jeffreys_transition'] for r in ROWS if r['repo']=='apache/kafka')
        self.assertEqual(6*p,1.)
        self.assertEqual(g.original.policy([p],[0])[0]['c5']['false_positive'],1)


class Evidence(TestCase):
    def test_initial_attempt(self):
        later = event(run_attempt=2, updated_at=LATER)
        unknown = case(STOP, later, event(j=1))
        self.assertEqual(run(unknown)['reason_counts']['attempt_unavailable'],1)
        first = event(conclusion='failure')
        good = case(STOP, later, event(j=1), first=first)
        self.assertEqual(original(good)['facts'][R]['y'],1)
        self.assertFalse(run(good)['evidence_review_required'])
        bad = case(STOP,later, first=event(head_sha='a'*40))
        self.assertEqual(run(bad)['reason_counts']['attempt_mismatch'],1)
        self.assertTrue(run(bad)['evidence_review_required'])

    def test_attempt_decrease(self):
        old = case(LATER,event(run_attempt=2,updated_at=LATER))
        new = case(STOP,event(updated_at=LATER))
        self.assertEqual(original(old,new)['facts'][R]['status'],'observed')
        self.assertIn('attempt_decreased',run(old,new)['anomalies_by_source'][R])

    def test_erased_by_error(self):
        old = case(MID,event())
        middle = case(LATER)
        middle[R]['pages'] = [dict(error=True)]
        new = case(STOP,event(conclusion='failure'))
        self.assertEqual(original(old,new)['facts'][R]['reason'],'previous_fact_changed')
        self.assertEqual(original(old,middle,new)['facts'][R]['y'],1)
        self.assertIn('first_attempt_terminal_changed',run(old,middle,new)['anomalies_by_source'][R])
        same = case(STOP,event())
        self.assertFalse(run(old,middle,same)['evidence_review_required'])

    def test_disappears_then_returns(self):
        a = case(MID,event())
        b = case(LATER)
        c = case(STOP,event())
        self.assertEqual(original(a,b)['facts'][R]['reason'],'previous_run_missing')
        self.assertEqual(original(a,b,c)['facts'][R]['status'],'observed')
        self.assertIn('previously_seen_run_missing',run(a,b,c)['anomalies_by_source'][R])

    def test_partial_page(self):
        old = case(MID,event())
        old[R]['pages'][0]['total_count'] = 51
        new = case(STOP,event(j=1))
        self.assertEqual(original(old,new)['facts'][R]['status'],'observed')
        self.assertIn('previously_seen_run_missing',run(old,new)['anomalies_by_source'][R])

    def test_nonbinary_changed(self):
        old = case(MID,event(conclusion='neutral'),event(j=1))
        middle = case(LATER)
        middle[R]['pages'] = []
        new = case(STOP,event(),event(j=1))
        self.assertEqual(original(old,middle,new)['facts'][R]['status'],'observed')
        issues = run(old,middle,new)['anomalies_by_source'][R]
        self.assertIn('first_attempt_terminal_changed',issues)
        self.assertIn('first_target_changed',issues)

    def test_historical_reuse(self):
        old_id = g.HISTORY[0]['events'][0]['run_id']
        fake = case(STOP,event(id=old_id))
        self.assertEqual(original(fake)['facts'][R]['status'],'observed')
        self.assertIn('historical_id_or_number_reused',run(fake)['anomalies_by_source'][R])

    def test_changed_or_shared_run(self):
        a = case(MID,event(status='in_progress',conclusion=None))
        b = case(STOP,event(head_sha='c'*40))
        self.assertIn('identity_changed_or_shared',run(a,b)['anomalies_by_source'][R])
        x = snapshot(STOP,2)
        x[R]['pages'] = page(event(),event(j=1, id=event(i=1)['id']))
        self.assertTrue(run(x)['evidence_review_required'])

    def test_empty_and_skips(self):
        empty = case(STOP)
        self.assertEqual(run(empty)['coverage'],{'empty':26})
        self.assertFalse(run(empty)['sample_eligible'])
        self.assertFalse(run(empty)['original_rule_met'])
        no_page = case(STOP)
        no_page[R]['pages'] = []
        self.assertEqual(run(no_page)['coverage'],{'empty':25,'unknown':1})
        skipped = case(STOP,event(conclusion='timed_out'))
        self.assertEqual(run(skipped)['reason_counts']['only_nonbinary'],1)
        later = case(STOP,event(j=1),event(conclusion='skipped'))
        self.assertEqual(original(later)['facts'][R]['run']['run_id'],event(j=1)['id'])
        pending = case(STOP,event(j=1),event(status='in_progress',conclusion=None))
        self.assertEqual(run(pending)['reason_counts']['incomplete_at_cutoff'],1)

    def test_after_close_growth(self):
        self.assertFalse(run(case(MID),case(STOP,event()))['evidence_review_required'])
        self.assertIn('post_creation_window_set_changed',
                      run(case(END),case(STOP,event()))['anomalies_by_source'][R])

    def test_exclusive_dates(self):
        for item, reason in [(event(created_at=END,updated_at=END),'outside_window'),
                             (event(created_at='2026-12-29T08:59:59Z'),'outside_window'),
                             (event(updated_at=STOP),'late_or_uncertain_completion')]:
            self.assertEqual(run(case(STOP,item))['reason_counts'][reason],1)
        good = case(STOP,event(created_at='2026-12-30T08:59:59Z',updated_at=LAST))
        self.assertEqual(run(good)['coverage']['observed'],1)
        one_early = snapshot(STOP,26,5)
        one_early[R]['observed_at'] = LAST
        res = run(one_early)
        self.assertFalse(res['final_window'])
        self.assertIsNone(res['sample_eligible'])
        self.assertIsNone(res['original_rule_met'])

    def test_clock_and_projection(self):
        with self.assertRaises(ValueError):
            g.audit([case(STOP)],LAST)
        with self.assertRaises(ValueError):
            run(case(LATER),case(MID))
        with self.assertRaises(ValueError):
            run(case('2026-02-30T00:00:00Z'))
        with self.assertRaises(ValueError):
            run(case(STOP,event(display_title='remove')))
        with self.assertRaises(ValueError):
            g.read('{"x":1,"x":2}')
        with self.assertRaises(ValueError):
            g.read('{"x":NaN}')


class Scoring(TestCase):
    def test_eligibility(self):
        for n,k,ok in [(0,0,False),(1,1,False),(20,5,False),(21,4,False),(21,5,True),
                       (21,16,True),(21,17,False),(26,0,False),(26,26,False),(26,5,True)]:
            with self.subTest(n=n,k=k):
                result = run(snapshot(STOP,n,k))
                self.assertEqual(result['sample_eligible'],ok)
                self.assertFalse(result['original_rule_met'])
                self.assertTrue(result['rule_impossible_from_forecasts'])
                self.assertFalse(result['evidence_review_required'])

    def test_arithmetic_drift(self):
        base = original(snapshot(STOP,26,5))
        for key in ('sign_p','mean','robust'):
            bad = deepcopy(base)
            pair = bad['evaluation']['comparisons']['0.1B_cost5']
            pair[key] = not pair[key] if key=='robust' else pair[key]+.01
            with self.assertRaises(ValueError):
                g.verify_score(bad,ROWS)
        bad = deepcopy(base)
        bad['evaluation']['metrics']['hcsn_modes']['c5']['false_negative'] += 1
        with self.assertRaises(ValueError):
            g.verify_score(bad,ROWS)
        bad = deepcopy(base)
        bad['evaluation']['meets_observational_rule'] = True
        with self.assertRaises(ValueError):
            g.verify_score(bad,ROWS)


if __name__ == '__main__':
    main()
