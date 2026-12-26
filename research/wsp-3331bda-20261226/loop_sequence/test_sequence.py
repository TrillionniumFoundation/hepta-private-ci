"""Fast checks independent of the multi-minute exhaustive reports. Run with Python -B."""
import ast
import unittest
from collections import Counter
from snapshot import HERE, arrays, np, up, sources, VERIFIED, json, sha256
import moves
import parity
import four
import rounds


def read(name):
    return json.loads((HERE/(name+'.json')).read_bytes())


class SequenceTests(unittest.TestCase):
    def test_sources(self):
        for name in ('moves','parity','witness','four','rounds'):
            report=read(name)
            self.assertEqual(report['source'],sources(*report['source']))
            self.assertEqual(report['verified'],VERIFIED)

    def test_all_vocabulary_messages(self):
        codes=np.array([[1,0],[0,1],[-1,-1]])
        for task in ('hanoi','checker'):
            disk=task=='hanoi'
            cfg=up.load(task)['cfg']
            E=arrays(task)['emb.tok']
            messages=E@arrays(task)['L0.Wv']
            for idx,token in enumerate(cfg['io']['vocab']):
                expected=np.zeros_like(messages[idx])
                marker=0

                def put(slot,change):
                    start=2*(int(slot)-int(disk))
                    expected[start:start+2]+=change

                if idx<cfg['end_id']:
                    piece,src,dst=ast.literal_eval(token)
                    if disk:
                        put(piece,codes[dst]-codes[src])
                        marker=int(piece==1)
                    else:
                        value=codes['RB_'.index(piece)]
                        put(src,codes[2]-value)
                        put(dst,value-codes[2])
                        marker=int(piece=='B')
                elif token.startswith('INIT('):
                    slot,s=token[5:-1].split(',')
                    put(slot,codes[int(s) if disk else 'RB_'.index(s)])
                elif token.startswith('N='):
                    expected[-1]=1
                else:
                    self.assertTrue(token.startswith('GOAL(') or token in ('END','SEP'))
                np.testing.assert_array_equal(messages[idx],expected)
                self.assertEqual(E[idx,0],marker)
                np.testing.assert_array_equal(E[idx,1:len(expected)+1],expected)
                self.assertFalse(E[idx,len(expected)+1:].any())

    def test_gate_factorization_and_reset(self):
        for task in ('hanoi','checker'):
            d=arrays(task)
            cfg=up.load(task)['cfg']
            mean=np.flatnonzero(d['L0.Wo'].any(0))
            A,B,b=d['L0.W1'],d['L0.W2'],d['L0.b1']
            M=4*cfg['max_tokens']
            gate=np.flatnonzero(np.any(abs(A)>2,axis=0))
            self.assertEqual(np.count_nonzero(A[:,gate]),280 if task=='hanoi' else 1134)
            self.assertEqual(len(gate),3*(len(mean)-1))
            for k,j in enumerate(gate[::2]):
                self.assertEqual(gate[2*k+1],j+1)
                e=np.zeros(A.shape[0])
                a=k//3*2
                e[mean[a:a+2]]=np.array([(M,0),(0,M),(-M,-M)])[k%3]
                e[mean[-1]]=-M//2
                np.testing.assert_array_equal(A[:,j],e)
                np.testing.assert_array_equal(A[:,j+1],e)
                np.testing.assert_array_equal(b[j:j+2],[0,-1])
                out=np.zeros_like(e)
                out[mean[-1]+1+k]=1
                np.testing.assert_array_equal(B[j],out)
                np.testing.assert_array_equal(B[j+1],-out)
            reset=np.setdiff1d(np.flatnonzero(A[mean].any(0)),gate)
            self.assertEqual(len(reset),2*len(mean))
            self.assertEqual(np.count_nonzero(B[:,mean]),2*len(mean))
            self.assertFalse(d['emb.tok'][:,mean].any())
            for k,j in enumerate(reset):
                e=np.zeros(A.shape[0])
                e[mean[k//2]]=1-2*(k%2)
                np.testing.assert_array_equal(A[:,j],e)
                np.testing.assert_array_equal(B[j],-e)
                self.assertEqual(b[j],0)

    def test_moves_original_prefix_compact(self):
        report=read('moves')['tasks']
        with moves.kernel() as fn:
            for task in ('checker','hanoi'):
                net=moves.Stream(task,fn)
                row=report[task]
                self.assertEqual(sum(r['moves'] for r in row['rows']),
                                 2097130 if task=='hanoi' else 23780)
                for n in (1,2,3,6,8):
                    prompt=up.prompt(task,net.io,str(n))
                    tokens=up.generate(net.net,prompt)
                    self.assertIsNone(net.net['cfg']['max_new'])
                    self.assertLess(len(tokens)+len(prompt),net.net['cfg']['max_tokens'])
                    expected=tokens+[net.end]
                    for arm in ('mean','compact','compact_bf16'):
                        seq,peak=net.generate(n,arm)
                        np.testing.assert_array_equal(seq,expected)
                        digest=sha256(seq.astype('<u2').tobytes()).hexdigest()
                        self.assertEqual(digest,row['rows'][n-1]['sha256_with_eos'])
                        if arm=='compact':
                            self.assertEqual(peak,row['rows'][n-1]['peak'])
                    for arm in ('short','one','deleted','suppress_eos','small_mean'):
                        self.assertFalse(np.array_equal(net.generate(n,arm)[0],expected))
                self.assertEqual(row['ablation']['bf16']['exact'],0 if task=='hanoi' else 18)
                self.assertEqual(row['ablation']['compact_bf16']['exact'],12 if task=='hanoi' else 40)

    def test_parity_exhaustive_and_stopping(self):
        parity.check_connections()
        io=parity.MODEL['cfg']['io']
        self.assertEqual(up.generate(parity.MODEL,up.prompt('parity',io,'')),[0])
        with self.assertRaises(ValueError):
            up.generate(parity.MODEL,up.prompt('parity',io,'1'*4096))
        total=Counter()
        for r in read('parity')['short'].values():
            total.update(r['correct'])
        self.assertEqual(dict(total),dict(full=1022,half=511,one=512,minus_one=511,
                                         no_offset=512,no_xor_knee=520))
        for n in (3,11,37):
            toks=up.prompt('parity',io,'1'+'0'*(n-1))
            self.assertEqual(up.generate(parity.MODEL,toks),[1])
            for t in (1,2,n-1):
                self.assertEqual(int(up.forward(parity.MODEL,toks,0,t).argmax()),0)
            v=np.eye(n,1,dtype='u1')
            trace=parity.evolve(parity.operator(n,np.float64)[0],v)
            self.assertEqual(trace['last_stop'],[2])
            self.assertEqual(trace['last_value'],[0])
            self.assertEqual(trace['first_fixed'],[None])
            self.assertEqual(trace['decoded'],[1])

    def test_long_parity_reports(self):
        p=read('parity')['long']
        self.assertEqual([p[k]['correct'] for k in ('f64','f32','center','scale','both')],[8,4,5,7,8])
        self.assertEqual(p['f32']['first_bad'],1977)
        for k,m in read('witness')['result'].items():
            self.assertEqual(p[k]['decoded'],m['decoded'])
            self.assertEqual(m['compressed_disagree'],0)
        arms=read('four')['results']
        self.assertEqual([arms[k]['random']+arms[k]['single']
                          for k in ('base','key','three','table','four')],[12,15,23,32,32])
        self.assertEqual(arms['four']['official_layers'],32)
        self.assertEqual(arms['four']['disagreements'],0)

    def test_all_causal_predecessors_and_binary_values(self):
        p,q,k,A,details=four.inspect('four')
        for key,value in details.items():
            self.assertEqual(value,read('four')['results']['four'][key])
        np.testing.assert_array_equal(p['emb.pos'],parity.BASE['emb.pos'].astype('f4'))
        np.testing.assert_array_equal(q[:,0],128*(np.arange(4096)-1))
        np.testing.assert_array_equal(k[:,0],np.arange(4096)-2048)
        np.testing.assert_array_equal(k[:,1],np.arange(4096)**2)
        self.assertEqual(details['changes'],4)
        self.assertLess(details['integer_limit_checked'],2**24)
        self.assertGreaterEqual(details['min_gap'],32)
        self.assertLess(details['max_leak'],1e-10)
        target=np.maximum(np.arange(4096)-1,0)
        np.testing.assert_array_equal(np.asarray(A.argmax(axis=1)).ravel(),target)
        self.assertEqual(A.getnnz(axis=1).max(),3)
        # Every possible Boolean assignment on each nonzero attention row.
        # Sorting the CSR columns gives at most 3 positions, so 8 patterns suffice.
        values=np.zeros((4096,3),dtype='f4')
        for i in range(4096):
            l,r=A.indptr[i:i+2]
            values[i,:r-l]=A.data[l:r]
        for j in range(8):
            bits=np.array([(j>>k)&1 for k in range(3)],dtype='f4')
            message=(values*bits).sum(axis=1)
            winner=bits[np.argmax(values,axis=1)]
            for bit in (0.,1.):
                answer=np.where(winner>0,1-bit,bit)
                np.testing.assert_array_equal(parity.xor_gate(bit,message),answer)
                for old in (0.,1.):
                    h=p['emb.pos']+p['emb.tok'][int(bit)]
                    h[:,2]=old
                    h[:,3]=message
                    updated=h+np.maximum(h@p['L0.W1']+p['L0.b1'],0)@p['L0.W2']
                    np.testing.assert_array_equal(updated[:,2],answer)
                    self.assertFalse(updated[:,3].any())


    def test_dynamic_offset_and_early_stop(self):
        r=read('rounds')
        self.assertEqual(r['changes'],13)
        self.assertEqual(r['short_dense'],1022)
        self.assertEqual([v['distance'] for v in r['stats']],[1<<k for k in range(12)])
        self.assertEqual(sum(v['pairs'] for v in r['stats']),12*4096*4097//2)
        for key,expected in [('full',(52,52,624)),('early',(52,52,584)),
                             ('short',(34,18,572)),('fixed',(33,2,624)),('shift_only',(31,2,624))]:
            arm=r['arms'][key]
            self.assertEqual(tuple(sum(a[k] for a in arm.values())
                                   for k in ('last','all_positions','rounds')),expected)
        # Uncached, unpatched upstream layer using the new round parameters.
        for size in (1,2,3,8,9,31,32,33):
            v=np.zeros(size,dtype='u1')
            self.assertEqual(rounds.trace(v,None,'early')['rounds'],0)
            for position in range(size):
                v[position]=1
                stop=rounds.trace(v,None,'early')
                self.assertEqual(stop['rounds'],(size-position-1).bit_length())
                self.assertEqual(stop['all_positions'],1)
                v[position]=0
        x=np.eye(17,1,dtype='u1').ravel()
        self.assertEqual(rounds.trace(x,None,'short')['last'],0)
        self.assertEqual(rounds.trace(x,None,'full')['last'],1)


if __name__=='__main__':
    unittest.main()
