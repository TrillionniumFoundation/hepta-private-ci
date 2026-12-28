"""Small scoped exact-word DAG custody for codec arguments/returns, not live tapes."""
from fractions import Fraction
import hashlib
import struct
import numpy as np
from rm_io import need, pin, canonical, parse, same
import route_contract as C

class Capture:
    def __init__(self, files):
        self.files = files; self.records = []; self.blobs = {}; self.bytes = 0
        self.phase = 'source'

    def blob(self, raw):
        need(type(raw) is bytes and len(raw) <= 16 << 20, 'Complete scoped word body')
        d = pin(raw); key = d['sha256']
        if key not in self.blobs:
            need(self.bytes + len(raw) <= C.TYPED_CAP, 'Complete typed body cap')
            stored = self.files.put('generated/BLOB_'+key+'.bin',raw)
            self.blobs[key] = stored; self.bytes += len(raw)
        else:
            need(self.files.read(self.blobs[key]['path'],16 << 20) == raw, 'Full CAS collision/word check')
        return d

    def read_blob(self, d):
        need(type(d) is dict and set(d) == {'bytes','sha256'}, 'Exact typed blob reference')
        desc = self.blobs[d['sha256']]
        same({k:desc[k] for k in ('bytes','sha256')},d,'Complete registered word body')
        raw = self.files.read(desc['path'],16 << 20)
        same(pin(raw),d,'Full typed blob readback')
        return raw

    def snapshot(self, label, value):
        need(type(label) is str and len(label) <= 160 and len(self.records) < 128,
             'Finite exact typed capture namespace')
        self.files.budget.work_check()
        nodes = []; seen = {}; active = set(); pool = 0
        def scalar(v):
            if v is None or type(v) in (bool,str):
                if type(v) is str: need(len(v.encode()) <= 65536, 'String cap')
                return {'scalar':v}
            if type(v) is int:
                need(v.bit_length() <= 4096, 'Exact bounded integer')
                return {'int':str(v)}
            if type(v) is float: return {'f64_le':struct.pack('<d',v).hex()}
            if type(v) is Fraction:
                need(max(abs(v.numerator).bit_length(),v.denominator.bit_length()) <= 4096,'Exact bounded Fraction')
                return {'fraction':[str(v.numerator),str(v.denominator)]}
            return None
        def walk(v, depth=0):
            nonlocal pool
            self.files.budget.work_check()
            need(depth <= 48, 'Typed depth cap')
            cell = scalar(v)
            if cell is not None: return cell
            t = type(v); ident = id(v)
            need(ident not in active, 'Cyclic structures are not in this profile')
            if ident in seen: return {'ref':seen[ident]}
            i = len(nodes); need(i < 8192, 'Scoped complete node cap')
            seen[ident] = i; nodes.append(None); active.add(ident)
            row = {'id':i}
            if t is bytes:
                row.update(kind='bytes',data=self.blob(v)); pool += len(v)
            elif t is np.ndarray:
                need(v.dtype.str == '<f8' and v.ndim <= 3 and v.nbytes <= 1 << 20,
                     'Only complete finite-profile F64 arrays')
                raw = v.tobytes(order='C')
                row.update(kind='array',dtype=v.dtype.str,shape=list(v.shape),
                           c_contiguous=bool(v.flags.c_contiguous),f_contiguous=bool(v.flags.f_contiguous),
                           writeable=bool(v.flags.writeable),data=self.blob(raw)); pool += len(raw)
            elif t is tuple and len(v) > 32 and all(type(x) is int and -(1<<63)<=x<1<<63 for x in v):
                need(len(v) <= 65536,'Complete integer-sample tuple cap')
                raw = struct.pack('<'+str(len(v))+'q',*v)
                row.update(kind='int_tuple',length=len(v),data=self.blob(raw)); pool += len(raw)
            elif t in (tuple,list):
                need(len(v) <= 65536,'Complete sequence cap')
                row.update(kind='tuple' if t is tuple else 'list',items=[walk(x,depth+1) for x in v])
            elif t is dict:
                need(len(v) <= 4096,'Complete mapping cap')
                row.update(kind='dict',items=[[walk(k,depth+1),walk(x,depth+1)] for k,x in v.items()])
            else:
                from memory_codec import Memory
                from natural400_media import ObservedPacket
                fields = {Memory:('mode','raw','values','missing','sha256'),
                          ObservedPacket:('memories','identity')}
                need(t in fields,'Only two real input codec dataclasses, never a model class')
                row.update(kind='codec_class',name=t.__module__+'.'+t.__name__,
                           fields=[[k,walk(getattr(v,k),depth+1)] for k in fields[t]])
            need(pool <= 16 << 20,'Complete capture pool cap')
            nodes[i] = row; active.remove(ident)
            return {'ref':i}
        root = walk(value)
        doc = {'schema':C.PROFILE+'.typed-dag','sequence':len(self.records)+1,
               'phase':self.phase,'label':label,'root':root,'nodes':nodes,
               'per_record_object_aliases_preserved':True,'live_models_restored':False}
        raw = canonical(doc); need(len(raw) <= 2 << 20,'Complete node stream cap')
        need(self.bytes+len(raw) <= C.TYPED_CAP,'Complete typed evidence cap')
        desc = self.files.put('generated/TYPED_%04d.json' % doc['sequence'],raw)
        self.bytes += len(raw)
        observed = parse(self.files.read(desc['path'],2 << 20))
        # Independent comparison against the still-present actual request/return.
        reverse = {}; forward = {}; reached = set(); verifying = set()
        def compare(v, cell, depth=0):
            need(depth <= 48,'Readback depth')
            s = scalar(v)
            if s is not None:
                same(s,cell,'Scalar type and exact original word'); return
            need(type(cell) is dict and set(cell)=={'ref'},'Only explicit reference cells')
            i = cell['ref']; need(type(i) is int and 0 <= i < len(observed['nodes']),'Complete reference range')
            need(i not in verifying,'No decoded cycle')
            if i in reverse:
                need(reverse[i] is v,'Original alias is the same object'); return
            need(id(v) not in forward,'Distinct nodes cannot split an original alias')
            need(i not in verifying,'No decoded cycle'); verifying.add(i); reverse[i]=v; forward[id(v)]=i; reached.add(i)
            n = observed['nodes'][i]; need(n['id']==i,'Ordered node id')
            k = n['kind']; t=type(v)
            if k=='bytes': need(t is bytes and self.read_blob(n['data'])==v,'Complete bytes')
            elif k=='array':
                need(t is np.ndarray and v.dtype.str==n['dtype'] and list(v.shape)==n['shape']
                    and bool(v.flags.c_contiguous)==n['c_contiguous'] and bool(v.flags.f_contiguous)==n['f_contiguous']
                    and bool(v.flags.writeable)==n['writeable'] and self.read_blob(n['data'])==v.tobytes(order='C'),
                    'Exact full array words, shape, type and layout')
            elif k=='int_tuple':
                b=self.read_blob(n['data'])
                need(t is tuple and len(v)==n['length'] and len(b)==8*len(v)
                     and tuple(x[0] for x in struct.iter_unpack('<q',b))==v
                     and all(type(x) is int for x in v),'Exact original Python integer tuple')
            elif k in ('tuple','list'):
                need(t is (tuple if k=='tuple' else list) and len(v)==len(n['items']),'Sequence type/length')
                for x,c in zip(v,n['items']): compare(x,c,depth+1)
            elif k=='dict':
                need(t is dict and len(v)==len(n['items']),'Mapping size')
                for (a,b),(ca,cb) in zip(v.items(),n['items']):compare(a,ca,depth+1);compare(b,cb,depth+1)
            elif k=='codec_class':
                need(t.__module__+'.'+t.__name__==n['name'],'Same actual codec class')
                for f,c in n['fields']:compare(getattr(v,f),c,depth+1)
            else: raise ValueError('Unknown retained node')
            verifying.remove(i)
        compare(value,observed['root'])
        need(len(reached)==len(nodes),'All and only reachable complete graph nodes')
        ack={'durable':True,'sequence':doc['sequence'],'sha256':desc['sha256'],
             'representation':C.PROFILE+'.typed-dag','phase_id':self.phase}
        self.records.append({'label':label,'phase':self.phase,'file':desc,'ack':ack})
        return ack

    def close(self):
        # No numeric functions or new codec calls. Verify every complete stored word.
        for d in (*self.blobs.values(),*(r['file'] for r in self.records)):
            same(self.files.read(d['path'],16 << 20,keep=False),
                 {k:d[k] for k in ('bytes','sha256')},'Final full typed byte readback')
        value={'records':self.records,'blobs':self.blobs,'bytes':self.bytes,
               'complete_per_return_comparison_before_ACK':True,'live_object_reconstruction':False}
        return self.files.json('TYPED_INDEX.json',value)

class SamplerJournal:
    def __init__(self,files):self.files=files;self.rows=[];self.bytes=0
    def retain(self,label,value):
        from sampler.contract import encoded
        self.files.budget.work_check()
        need(len(self.rows)<608,'Fixed complete sampler return count')
        raw=encoded(value)
        cap=10<<10 if label.startswith('sampler.exp.') else 512<<10
        need(len(raw)<=cap and self.bytes+len(raw)<=C.JOURNAL_CAP,'Complete strict-law record cap')
        desc=self.files.put('generated/SAMPLER_%04d.json'%(len(self.rows)+1),raw)
        need(self.files.read(desc['path'],cap)==raw,'Full sampler original return readback')
        ack={'durable':True,'sequence':len(self.rows)+1,'sha256':desc['sha256'],
             'value_sha256':desc['sha256'],'value_bytes':len(raw)}
        self.rows.append({'label':label,'file':desc,'ack':ack});self.bytes+=len(raw)
        return ack
    def close(self):
        for r in self.rows:
            d=r['file'];same(self.files.read(d['path'],512<<10,keep=False),
                {k:d[k] for k in ('bytes','sha256')},'Full sampler journal close')
        return self.files.json('SAMPLER_INDEX.json',{'records':self.rows,'bytes':self.bytes,
            'internal_arithmetic_steps_are_not_individual_fsync_ACKs':True})
