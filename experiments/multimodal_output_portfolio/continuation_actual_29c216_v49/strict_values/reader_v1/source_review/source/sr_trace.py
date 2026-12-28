"""Audit recorded primitive interfaces and elementary saved relations only.

The 128-term exp/log sums and polynomial root tests are NOT recomputed.
Their completed return records remain explicitly conditional on the pinned
producer proof/source; this module verifies their custody and consumers.
"""
from collections import Counter
from sr_words import (S, need, integer, interval as iv, saved, unbox, point,
                      add, sub, neg, scale, divide_int, div, mul, total, meet,
                      nearest_one_plus_rho, ceildiv)

LAYOUT = 'ordered [kind,complete-return] entries; signed hex endpoints / 2^192'
WIDE = ['exp-point', 'exp-point', 'exp-interval', 'exp-nonpositive-wide']


class Traces:
    def __init__(self, check):
        self.check = check; self.counts = Counter(); self.ln2 = None
        self.primitive_returns = 0; self.opaque_series = self.saved_root_endpoints = 0

    def audit(self, label, body, request):
        trace = body['complete_primitive_trace']; rows = trace.get('returns')
        need(set(trace) == {'layout', 'returns', 'pending'} and trace['layout'] == LAYOUT
             and trace['pending'] is None and type(rows) is list and 0 < len(rows) <= 1024,
             'Complete local primitive trace')
        if label == 'ln2':
            expected = ['ln2-series']
        elif label.endswith('.C0.0') or '.C0.' in label:
            expected = ['proved-real-range', 'exp-point', 'exp-point', 'exp-interval',
                        'endpoint-tanh-squared', 'proved-real-range', 'endpoint-signed-cubic',
                        'proved-real-range', 'finite-n2-C0']
        else:
            n = len(request['saved_logs'])
            one = WIDE * n + ['log-point', 'log-point', 'log-interval', 'logsumexp']
            expected = one + one + ['proved-real-range', 'raw-normalized-ce']
        self.check(label + '.complete_primitive_order', [r[0] for r in rows] == expected)
        for index, pair in enumerate(rows):
            need(type(pair) is list and len(pair) == 2, 'Original trace pair')
            kind, v = pair; self.primitive_returns += 1; self.counts[kind] += 1
            self._one(label, index, rows, kind, v)
        last = rows[-1][1]
        if label == 'ln2':
            self.ln2 = iv(last[1]); expected_return = {'dyadic192': saved(self.ln2)}
        elif rows[-1][0] == 'finite-n2-C0':
            self._c0(label, last, request, rows)
            expected_return = {'dyadic192': last['value']}
        else:
            self._ce(label, last, request, rows)
            expected_return = {'raw': {'dyadic192': last['raw']},
                               'normalized': {'dyadic192': last['normalized']},
                               'raw_mass_offset': {'dyadic192': last['mass_offset']}}
        self.check(label + '.completed_return_comes_from_final_primitive', body['returned'] == expected_return)
        return body['returned']

    def _one(self, label, index, rows, kind, v):
        ok = True; p = label + '.primitive.' + str(index) + '.' + kind
        if kind == 'exp-point':
            need(type(v) is list and len(v) == 9, 'Saved exp-point shape')
            x = integer(v[0]); t, partial, term, nxt = map(iv, v[1:5]); tail = integer(v[5])
            base = iv(v[6]); squares = [iv(x) for x in v[7]]; out = iv(v[8])
            previous = base
            square_chain = True
            for squared in squares:
                square_chain = square_chain and squared == mul(previous, previous)
                previous = squared
            ok = (-64*S <= x <= 64*S and t == (abs(x)//64, ceildiv(abs(x),64))
                  and len(squares) == 6 and tail >= 0 and base == (partial[0], partial[1]+tail)
                  and nxt == divide_int(mul(term,t),129) and tail == ceildiv(nxt[1]*130,129)
                  and square_chain
                  and term[0] >= 0 and nxt[0] >= 0 and all(z[0] > 0 for z in (base, *squares))
                  and out == (div((S,S), squares[-1]) if x < 0 else squares[-1]))
            self.opaque_series += 1
        elif kind in ('exp-interval', 'log-interval'):
            need(type(v) is list and len(v) == 3, 'Saved primitive interval shape')
            inp, out = iv(v[0]), iv(v[2]); refs = v[1]
            need(type(refs) is list and len(refs) == 2 and all(type(r) is int and 0 <= r < index for r in refs),
                 'Prior complete endpoint references')
            a, b = (rows[r] for r in refs); wanted = kind.replace('interval', 'point')
            ai, bi = iv(a[1][-1]), iv(b[1][-1])
            ok = a[0] == b[0] == wanted and integer(a[1][0]) == inp[0] and integer(b[1][0]) == inp[1]
            ok = ok and refs == [index-2,index-1] and out == (ai[0],bi[1])
        elif kind == 'exp-nonpositive-wide':
            need(type(v) is list and len(v) == 5, 'Saved wide-exp shape')
            inp, reduced, out, bounded = iv(v[0]),iv(v[1]),iv(v[3]),iv(v[4])
            squares = [iv(x) for x in v[2]]
            previous = iv(rows[index-1][1][2]); square_chain = True
            for squared in squares:
                square_chain = square_chain and squared == mul(previous, previous)
                previous = squared
            ok = (-1024*S <= inp[0] <= inp[1] <= 0 and reduced == divide_int(inp,64)
                  and rows[index-1][0] == 'exp-interval' and rows[index-1][1][0] == saved(reduced)
                  and len(squares) == 6 and square_chain and all(x[0] >= 0 for x in squares)
                  and squares[-1] == out and bounded == meet(out,0,S))
        elif kind == 'ln2-series':
            need(type(v) is list and len(v) == 2, 'Saved ln2 shape')
            d, out = v; need(type(d) is list and len(d) == 5, 'Saved series summary')
            t,square,partial,power = map(iv,d[:4]); tail=integer(d[4])
            ok = (t == (S//3,ceildiv(S,3)) and square == mul(t,t) and power[0] >= 0
                  and tail == ceildiv(2*power[1]*S*S,257*(S*S-t[1]*t[1]))
                  and iv(out) == (partial[0],partial[1]+tail))
            self.opaque_series += 1
        elif kind == 'log-point':
            need(type(v) is list and len(v) == 5 and self.ln2 is not None, 'Saved initialized log-point')
            x,k,mantissa,d,out = v; x=integer(x); m=iv(mantissa)
            need(type(k) is int and type(d) is list and len(d)==5, 'Saved log reduction')
            t,square,partial,power=map(iv,d[:4]); tail=integer(d[4])
            mant = (x//(1<<k),ceildiv(x,1<<k)) if k>=0 else (x<<-k,x<<-k)
            ok = ((1<<64) <= x <= (1<<320) and k == x.bit_length()-1-192 and m==mant
                  and t==div(sub(m,(S,S)),add(m,(S,S))) and 0<=t[0]<=t[1]<=S//2
                  and square==mul(t,t) and power[0]>=0
                  and tail==ceildiv(2*power[1]*S*S,257*(S*S-t[1]*t[1]))
                  and iv(out)==add((partial[0],partial[1]+tail),scale(self.ln2,k)))
            self.opaque_series += 1
        elif kind == 'logsumexp':
            args=[iv(x) for x in v['arguments']]; anchor=integer(v['anchor'])
            shifted=[iv(x) for x in v['shifted']]; exps=[iv(x) for x in v['exp']]
            n=len(args); block=rows[index-(4*n+3):index-3]
            ok = (0<n<=94 and all(x[1]-x[0]<=S for x in args)
                  and len(block)==4*n and anchor==max(x[1] for x in args)
                  and shifted==[sub(x,(anchor,anchor)) for x in args]
                  and len(exps)==n and all(block[4*i+3][0]=='exp-nonpositive-wide'
                    and block[4*i+3][1][0]==saved(shifted[i])
                    and block[4*i+3][1][4]==saved(exps[i]) for i in range(n))
                  and iv(v['mass'])==total(exps) and iv(v['mass'])[0]>0
                  and rows[index-1][0]=='log-interval' and rows[index-1][1][0]==v['mass']
                  and rows[index-1][1][2]==v['log_mass']
                  and iv(v['value'])==add((anchor,anchor),iv(v['log_mass'])))
        elif kind == 'proved-real-range':
            need(type(v) is list and len(v)==4, 'Saved proved intersection')
            bounds=iv(v[2]); ok=iv(v[3])==meet(iv(v[1]),*bounds)
        elif kind == 'endpoint-tanh-squared':
            need(type(v) is list and len(v)==5, 'Saved tanh outer shape')
            z,ab,e,t,out=map(iv,v); low=0 if z[0]<=0<=z[1] else min(abs(x) for x in z)
            raw_t=div(sub(e,(S,S)),add(e,(S,S))); clipped=(max(0,raw_t[0]),raw_t[1])
            ok=(ab==(low,max(abs(x) for x in z)) and rows[index-1][0]=='exp-interval'
                and rows[index-1][1][0]==saved(scale(ab,2)) and rows[index-1][1][2]==saved(e)
                and t==clipped and out==mul(t,t))
        elif kind == 'endpoint-signed-cubic':
            need(type(v) is list and len(v)==5 and type(v[3]) is list and len(v[3])==2,
                 'Two original signed cubic endpoint summaries')
            rhs,a,k=map(iv,v[:3]); ok=(-2*S<=rhs[0]<=rhs[1]<=2*S and a[0]==a[1]>=S and k[0]==k[1]>=0)
            bounds=[]
            for target,d in zip(rhs,v[3]):
                need(type(d) is list and len(d)==6, 'Complete final signed bracket')
                t,lo,hi,fl,fh=(integer(x) for x in d[:5]); bits=d[5]
                ok=ok and t==target and -2*S<=lo<=hi<=2*S and hi-lo<=1 and fl<=0<=fh
                ok=ok and type(bits) is str and len(bits)==194 and set(bits)<=set('01')
                bounds.append((lo,hi)); self.saved_root_endpoints += 1
            ok=ok and iv(v[4])==(bounds[0][0],bounds[1][1])
        elif kind in ('finite-n2-C0','raw-normalized-ce'):
            need(type(v) is dict, 'Completed enclosing mathematical cell')
        else:
            raise ValueError('Unregistered primitive kind: '+str(kind))
        self.check(p,ok)

    def _ce(self,label,v,request,rows):
        logs=[point(x) for x in request['saved_logs']]
        values=[unbox(x) for x in request['propagated_values']]
        lses=[x[1] for x in rows if x[0]=='logsumexp']; ranges=[x[1] for x in rows if x[0]=='proved-real-range']
        n,d=iv(v['numerator_lse']),iv(v['denominator_lse'])
        norm=neg(divide_int(sub(n,d),4)); bounded=meet(norm,min(x[0] for x in values),max(x[1] for x in values))
        self.check(label+'.CE_request_and_raw_mass_chain',request['eta']==4
          and len(logs)==len(values)>0 and all(-4*S<=x[0]<=x[1]<=4*S for x in values)
          and request['raw_and_normalized_both_retained'] is True
          and v['logs']==[saved(x) for x in logs] and v['values']==[saved(x) for x in values]
          and len(lses)==2 and lses[0]['arguments']==[saved(sub(l,scale(q,4))) for l,q in zip(logs,values)]
          and lses[1]['arguments']==[saved(x) for x in logs]
          and lses[0]['value']==v['numerator_lse'] and lses[1]['value']==v['denominator_lse']
          and iv(v['raw'])==neg(divide_int(n,4)) and iv(v['normalized'])==bounded
          and iv(v['mass_offset'])==neg(divide_int(d,4)) and len(ranges)==1
          and ranges[0]==['normalized CE lies between its exact input values',saved(norm),
                          saved((min(x[0] for x in values),max(x[1] for x in values))),saved(bounded)])

    def _c0(self,label,v,request,rows):
        e=request['event']; children=[unbox(x) for x in request['children']]
        w=[point(x) for x in e['raw_weights']]; mass=total(w); prob=[div(x,mass) for x in w]
        mean_raw=total([mul(p,y) for p,y in zip(prob,children)])
        lo,hi=min(x[0] for x in children),max(x[1] for x in children)
        mean=meet(mean_raw,lo,hi)
        inc=[point(x) for x in e['increments']]; span=sub(inc[1],inc[0]); z=div(sub(children[1],children[0]),span)
        nearest_one_plus_rho(e['rho']['f64_le'],v['derived_a_f64_le_not_claimed_captured'])
        a=point({'f64_le':v['derived_a_f64_le_not_claimed_captured']}); k=point(e['kappa']); amplitude=point(e['amplitude'])
        self.check(label+'.C0_saved_input_and_coefficients',v['children']==[saved(x) for x in children]
          and v['raw_weights']==[saved(x) for x in w] and iv(v['mass'])==mass
          and v['probabilities']==[saved(x) for x in prob] and iv(v['mean'])==mean
          and v['increments']==[saved(x) for x in inc] and iv(v['span'])==span and iv(v['z'])==z
          and v['a_definition']==request['a_definition']=='rn64_one_plus_rho'
          and iv(v['a'])==a and v['rho_f64_le']==e['rho']['f64_le']
          and iv(v['kappa'])==k and iv(v['amplitude'])==amplitude
          and iv(v['rhs'])==sub(mean,mul(amplitude,iv(v['risk']))))
        ranges=[x[1] for x in rows if x[0]=='proved-real-range']
        tanh=rows[4][1]; cubic=rows[6][1]
        self.check(label+'.C0_tanh_cubic_return_and_range_edges',
          len(children)==len(w)==len(inc)==2 and -S//4<=lo<=hi<=S
          and a[0]==a[1]>=S and k[0]==k[1]>=0 and span[0]>0
          and ranges==[
            ['exact normalization makes the two-atom mean convex',saved(mean_raw),saved((lo,hi)),saved(mean)],
            ['0 <= tanh^2(z) <= 1',tanh[4],saved((0,S)),v['risk']],
            ['a>=1,k>=0 and rhs in [-1/2,1]',cubic[4],saved((-S//2,S)),v['value']]]
          and tanh[0]==v['z'] and cubic[:3]==[v['rhs'],v['a'],v['kappa']]
          and v['scope']=='two-atom Cov(x,u)/Var(x)=delta_u/delta_x; no native return reused as a real oracle')

    def finish(self):
        expected={'exp-point':520,'exp-interval':260,'exp-nonpositive-wide':252,
          'log-point':192,'log-interval':96,'logsumexp':96,'ln2-series':1,
          'proved-real-range':72,'endpoint-tanh-squared':8,'endpoint-signed-cubic':8,
          'finite-n2-C0':8,'raw-normalized-ce':48}
        self.check('all136.exact_saved_primitive_count',dict(self.counts)==expected
                   and self.primitive_returns==1561 and self.opaque_series==713
                   and self.saved_root_endpoints==16)
        return {'primitive_returns':self.primitive_returns,'counts':dict(self.counts),
          'series_summaries_retained_and_outer_relations_checked':self.opaque_series,
          'series_128_term_accumulations_recomputed':0,
          'cubic_saved_endpoint_brackets_checked':self.saved_root_endpoints,
          'cubic_polynomial_or_bisection_evaluations_recomputed':0,
          'all_288027_original_arithmetic_operations_independently_verified':False}
