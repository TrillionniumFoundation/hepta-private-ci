"""Finite full-belief alpha compilation and separately normalized Bayes values."""
import itertools
import json
from collections import defaultdict
from fractions import Fraction as F


def word(x):
    return F(float(x))


def key(state):
    return json.dumps(state,sort_keys=True,separators=(',',':'),allow_nan=False)


class Compiler:
    def __init__(self, model, world, context, eta, counts):
        self.world,self.ctx,self.eta,self.counts = world,context,F(eta),counts
        self.public = world['public']
        self.n = len(model['coordinates'])
        assert self.n == 33 and model['family'] == 'renewal' and model['core']['kind'] == 'full_distribution_ctmc'
        self.positive = tuple(F(x>0) for x in model['coordinates'])
        self.cost,self.multiplier = F(1,100),F(5)
        self.row_change = defaultdict(F)
        tables = {(x['dt'],x['drive']):self.normalize(x['matrix'],'transition') for x in model['core']['tables']}
        assert all(len(t)==33 and all(len(row)==33 for row in t) for t in tables.values())
        self.transition = [tables[(dt,drive)] for dt,drive in zip(self.public['duration'],self.public['drive'])]
        confusion = self.normalize(model['confusion'],'confusion')
        assert len(confusion)==2 and all(len(row)==2 for row in confusion)
        self.emission = []
        for reliability in self.public['reliability']:
            r = word(reliability)
            noise = ((r,1-r),(1-r,r))
            self.emission.append(tuple(tuple(sum(noise[int(sign)][j]*confusion[j][y] for j in (0,1))
                for y in (0,1)) for sign in self.positive))
        self.failure = word(self.public['failure_probability'])
        self.lookup = {key(s):i for i,s in enumerate(world['states'])}
        assert len(self.lookup) == len(world['states'])
        self.max_bits = 0
        self.branch_cache,self.cache,self.deadline = {},{}, {6:self.positive}
        for t in range(5,-1,-1):
            self.deadline[t] = self.backward(t,self.deadline[t+1])

    def normalize(self, rows, label):
        output = []
        for row in rows:
            row = tuple(map(word,row));total = sum(row,F(0))
            assert total > 0 and all(x >= 0 for x in row)
            self.row_change[label] = max(self.row_change[label],abs(total-1))
            output.append(tuple(x/total for x in row))
            self.counts['normalized_rows'] += 1
        return tuple(output)

    def checked(self, value):
        bits = max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        assert bits <= 65536,'Fraction bit budget exceeded'
        self.max_bits = max(self.max_bits,bits)
        return value

    def backward(self, tick, vector):
        self.counts['exact_backward_matvecs'] += 1
        self.counts['exact_backward_multiply_adds'] += self.n*self.n
        return tuple(self.checked(sum((x*y for x,y in zip(row,vector)),F(0))) for row in self.transition[tick])

    def dot(self, mass, vector):
        self.counts['exact_belief_dot_calls'] += 1
        self.counts['exact_belief_dot_multiply_adds'] += sum(bool(x) for x in mass)
        return self.checked(sum((x*y for x,y in zip(mass,vector) if x),F(0)))

    def branches(self, index, action):
        cache_key = (index,action)
        if cache_key in self.branch_cache:
            return self.branch_cache[cache_key]
        state = self.world['states'][index]
        assert self.ctx.legal(self.public,state) == self.world['masks'][index]
        due = self.ctx.due_request(self.public,state,action)
        outcomes = [(None,tuple(F(1) for _ in range(self.n)))]
        if due is not None:
            outcomes = [(dict(failure=True,observation_tick=due),tuple(self.failure for _ in range(self.n)))]
            outcomes += [(dict(observation=y,observation_tick=due),
                tuple((1-self.failure)*row[y] for row in self.emission[due-1])) for y in (0,1)]
        assert all(sum(event[j] for _,event in outcomes) == 1 for j in range(self.n))
        result = []
        for completion,emission in outcomes:
            after = self.ctx.successor(self.public,state,action,completion)
            self.counts['original_successor_calls'] += 1
            child = self.lookup[key(after)]
            fees = {word(edge[2]) for edge in self.world['raw_laws']['learned']['edges'][index][action-1] if edge[1] == child}
            assert len(fees) == 1
            fee = next(iter(fees))
            assert fee == word(after['charges']-state['charges']) and fee >= 0
            result.append((child,fee,emission))
            self.counts['original_successor_fee_equalities'] += 1
        self.branch_cache[cache_key] = tuple(result)
        return tuple(result)

    def terminals(self, index, fee):
        assert 0 <= fee <= 2
        u0 = -fee-self.multiplier*max(fee-self.eta,F(0))
        plus = 1-fee-self.multiplier*max(fee-1-self.eta,F(0))
        minus = -1-fee-self.multiplier*max(fee+1-self.eta,F(0))
        probability = self.deadline[self.world['states'][index]['tick']]
        return {0:[tuple(u0-self.cost for _ in probability)],
            4:[tuple(plus*(1-p)+minus*p-self.cost for p in probability)],
            5:[tuple(plus*p+minus*(1-p)-self.cost for p in probability)]}

    def compile(self, index, fee, depth):
        token = (index,fee,depth)
        if token in self.cache:
            return self.cache[token]
        assert len(self.cache) < 4096,'node budget'
        groups = self.terminals(index,fee)
        state = self.world['states'][index]
        if depth:
            for action in (1,2,3):
                if not self.world['masks'][index][action]:
                    continue
                projected = []
                for child,cost,emission in self.branches(index,action):
                    child_groups = self.compile(child,self.checked(fee+cost),depth-1)
                    child_vectors = [v for a in sorted(child_groups) for v in child_groups[a]]
                    projected.append([self.backward(state['tick'],tuple(e*x for e,x in zip(emission,v))) for v in child_vectors])
                raw_count = 1
                for row in projected:
                    raw_count *= len(row)
                assert raw_count <= 4096,'Cartesian vector budget'
                vectors,seen = [],set()
                for choice in itertools.product(*projected):
                    vector = tuple(self.checked(sum(x,F(0))-self.cost) for x in zip(*choice))
                    self.counts['alpha_cross_sum_vectors'] += 1
                    if vector not in seen:
                        assert all(-24 <= x <= 1 for x in vector)
                        seen.add(vector);vectors.append(vector)
                groups[action] = vectors
        assert sum(map(len,groups.values())) <= 4096,'node vector budget'
        self.cache[token] = groups
        self.counts['compiled_nodes'] += 1
        self.counts['compiled_vectors'] += sum(map(len,groups.values()))
        assert sum(sum(map(len,g.values())) for g in self.cache.values()) <= 16384,'root total vector budget'
        return groups

    def advance(self, mass, tick):
        self.counts['exact_forward_matvecs'] += 1
        self.counts['exact_forward_multiply_adds'] += sum(bool(x) for x in mass)*self.n
        return tuple(self.checked(sum((mass[i]*self.transition[tick][i][j]
            for i in range(self.n) if mass[i]),F(0))) for j in range(self.n))

    def bayes_values(self, index, fee, depth, mass):
        assert all(x >= 0 for x in mass) and sum(mass,F(0)) == 1
        self.counts['normalized_Bayes_nodes'] += 1
        probability = self.dot(mass,self.deadline[self.world['states'][index]['tick']])
        high = 1-fee-self.multiplier*max(fee-1-self.eta,F(0))
        low = -1-fee-self.multiplier*max(fee+1-self.eta,F(0))
        rows = {0:-fee-self.multiplier*max(fee-self.eta,F(0))-self.cost,
            4:(1-probability)*high+probability*low-self.cost,
            5:probability*high+(1-probability)*low-self.cost}
        if depth:
            tick = self.world['states'][index]['tick']
            predicted = self.advance(mass,tick)
            for action in (1,2,3):
                if not self.world['masks'][index][action]:
                    continue
                value = -self.cost
                total = F(0)
                for child,cost,emission in self.branches(index,action):
                    raw = tuple(x*y for x,y in zip(predicted,emission))
                    probability = self.checked(sum(raw,F(0)))
                    total += probability
                    if probability:
                        posterior = tuple(x/probability for x in raw)
                        continuation = self.bayes_values(child,self.checked(fee+cost),depth-1,posterior)
                        value += probability*max(continuation.values())
                        self.counts['normalized_Bayes_positive_branches'] += 1
                assert total == 1
                rows[action] = self.checked(value)
        return rows

    def historical_mass(self, index, prior):
        observations = {r['observation_tick']:r['observation'] for r in self.world['states'][index]['history']}
        mass = tuple(prior)
        for tick in range(self.world['states'][index]['tick']):
            mass = self.advance(mass,tick)
            if tick+1 in observations:
                mass = tuple(x*row[observations[tick+1]] for x,row in zip(mass,self.emission[tick]))
                total = sum(mass,F(0));assert total > 0
                mass = tuple(x/total for x in mass)
        assert sum(mass,F(0)) == 1
        return mass

    def action_values(self, groups, mass):
        return {a:max(self.dot(mass,v) for v in vectors) for a,vectors in groups.items()}

    @staticmethod
    def action(values):
        best = 0
        for action in sorted(values):
            if values[action] > values[best]:
                best = action
        return best

    def export(self):
        rows = []
        for (index,fee,depth),groups in sorted(self.cache.items()):
            rows.append(dict(state=index,fee=str(fee),depth=depth,
                actions={str(a):[[str(self.checked(x)) for x in v] for v in groups[a]] for a in sorted(groups)}))
        return dict(schema='hepta-fixed-eta-alpha-head-reference-v1',dimensions=33,
            value_semantics='V includes current and future decision costs; full deadline-six terminal label',
            coefficient_arithmetic='exact rational checkpoint-word row-normalized reference',
            architecture='max of full-belief dot products per legal action',nodes=rows)
