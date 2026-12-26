"""Cross-check per-problem terminals, exact fees and cohort coverage against the frozen roster."""
from collections import defaultdict
import csv
import json
from fractions import Fraction as Q
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from protocol import chain_source, initialize, request, project, measurement, require, HERE, digest
from power import observed
from roster import FAMILY, IDS, MEMBERS, STUDENT, SOURCE, USE, SPEC, selected


def fixed_bound(known, remaining, lower_cost, upper_cost):
    require(0 <= remaining <= 1 and lower_cost <= upper_cost, 'bound')
    return known - Q(5,4)*remaining - upper_cost, known + Q(5,4)*remaining - lower_cost


def rows_from_csv(root):
    groups = selected(root)
    expected = {(name.split('-')[0], file):name
                for name, entries in groups.items() for file, _ in entries}
    equal = json.loads((HERE/'equivalence.json').read_bytes())
    for file, identity in equal['source'].items():
        require(digest((STUDENT/file).read_bytes()) == identity, 'changed learner')
    study = json.loads((STUDENT/'results.json').read_bytes())
    require(all(d['winner']==0 for d in study['fit'].values()),'post-hoc comparator changed')
    table = defaultdict(dict)
    with (STUDENT/'episodes.csv').open() as file:
        for row in csv.DictReader(file):
            if row['group']=='stress':
                continue
            key = row['domain'], row['file']
            require(expected[key] == row['group'] and row['arm'] not in table[key], 'episode')
            table[key][row['arm']] = row
    require(table.keys()==expected.keys(), 'missing problems')
    checked, early = defaultdict(list), {}
    for (domain,name), arms in table.items():
        p, c = arms['parent'], arms['candidate']
        require(dict(p,arm='candidate')==c, 'expected same transcript')
        require(p['fingerprint']==equal['domains'][domain]['fingerprint'], 'different learner')
        expansions, calls = int(p['expanded']), int(p['calls'])
        require(0<=expansions<=2048 and 0<=calls<=256, 'physical step limits')
        require(p['status'] in ('success','miss','unsolved','illegal','malformed','truncated'),
                'unrecognized terminal')
        checked[p['group']].append((Q(p['status']!='success'), Q(expansions+8*calls,16384)))
    for n in (4,8,16,32):
        known, unknown = Q(0),Q(0)
        skipped, evaluated = 0,0
        for (domain,name), arms in table.items():
            a,b = [arms[t+str(n)] for t in ['solo','mix']]
            weight = Q(1,len(IDS)*len(groups[a['group']]))
            same = equal['domains'][domain]['prefix_diagnostic'][str(n)]['equal_unbound']
            require(same == (a['fingerprint']==b['fingerprint']), 'underlying rules differ')
            if same:
                require(dict(a,arm=b['arm']) == b,'same model, changed output')
                skipped += 1
            else:
                unknown += weight
                evaluated += 1
                def burden(row):
                    return Q(row['status']!='success') + Q(int(row['expanded'])+8*int(row['calls']),16384)
                known += weight*(burden(a)-burden(b))
        early[n] = dict(skipped=skipped,remaining=evaluated,
                        before=list(map(str,fixed_bound(Q(0),unknown,Q(0),Q(1,100)))),
                        after=list(map(str,fixed_bound(known,Q(0),Q(0),Q(1,100)))))
    rows, gains = [], []
    with (STUDENT/'paired.csv').open() as stream:
        reader = csv.reader(stream)
        require(next(reader)=='cluster_id parent_loss candidate_loss parent_cost candidate_cost'.split(),
                'columns')
        for i,(row,group) in enumerate(zip(reader,IDS,strict=True)):
            expected = [sum(values)/len(values) for values in zip(*checked[group],strict=True)]
            values = [Q(x) for x in row[1:]]
            require(row[0]==group and values==[expected[0]]*2+[expected[1]]*2,'paired outcome')
            rows.append(measurement(MEMBERS[i], *values))
            gains.append(values[0]-values[1]+values[2]-values[3])
    return rows, gains, early


def run(base, chain, root, fresh):
    if fresh:
        initialize(base,FAMILY)
        require(request(base,FAMILY,['reserve',0,SPEC])[0]=='reserved','prior')
    prior = project(chain, request(base,FAMILY,['read',0])[1])
    require(prior['risk_spent']=='1/40' and prior['trials'][0]['outstanding']==len(IDS),'already used')
    rows, gains, early = rows_from_csv(root)
    require(request(base,FAMILY,['grades',0,SOURCE,USE,0,rows])[0]=='graded','grade')
    final = project(chain,request(base,FAMILY,['read',0],peers=(1,3,4))[1])
    power = observed(chain,gains)
    require(power['verification_margin']['0']['wealth']==final['trials'][0]['wealth'],'capital')
    return dict(study_design='predeclared 44 groups / 123 problems', prior=prior, final=final,
                input_sha256={f:digest((STUDENT/f).read_bytes()) for f in ['episodes.csv','paired.csv']},
                sensitivity=power, posthoc_prefix_diagnostic=early)


if __name__=='__main__':
    chain = chain_source(sys.argv[1])
    with TemporaryDirectory() as temp:
        fresh = len(sys.argv)==3
        base = Path(temp)/'family' if fresh else Path(sys.argv[3])
        print(json.dumps(run(base,chain,Path(sys.argv[2]),fresh),sort_keys=True,indent=2))
