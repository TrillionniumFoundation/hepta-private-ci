import copy
from pathlib import Path
import tempfile
import unittest
import numpy as np
from . import graph as g


class GraphChecks(unittest.TestCase):
    def test_profile(self):
        for size,(d,n,count,_,_) in g.SIZES.items():
            original = g.original_layout(size)
            self.assertEqual(sum(int(np.prod(shape)) for _,shape in original),count)
            self.assertEqual(len(original),16+8*n)
            desc = g.specification(size,'stem')
            self.assertEqual(desc['stored_scalars'],d*d+66*d+28)
            self.assertEqual(desc['edit_coordinates'],4*d)
            self.assertEqual(len(desc['numerical_parts']),3)
            self.assertLessEqual(max(v['layout']['bytes'] for v in desc['numerical_parts']),g.LIMIT)
            event = g.specification(size,'event','b'*64)
            self.assertEqual(event['stored_scalars'],3)
            self.assertEqual(len(event['numerical_parts']),2)

    def test_raw(self):
        part = g.layouts('0.1B','event')[0]['layout']
        raw = np.array([.25,.75],'<f4').tobytes()
        vals = g.payload(raw,part,g.digest(raw))
        self.assertEqual(vals['MEM.scale'].item(),.25)
        self.assertEqual(vals['LEARN.scale'].item(),.75)
        for altered in [raw[:-1],raw+b'0',np.array([0,np.nan],'<f4').tobytes()]:
            with self.assertRaises(ValueError):
                g.payload(altered,part,g.digest(altered))
        malformed = copy.deepcopy(part)
        malformed['variables'][1]['byte_offset'] = 0
        with self.assertRaises(ValueError):
            g.payload(raw,malformed,g.digest(raw))

    def test_named_layout(self):
        spec = g.specification('1B','stem')
        info = dict(spec=spec,spec_sha256=g.digest(g.canonical(spec)),
                    content=[dict(index=i,layout_sha256=part['layout_sha256'])
                             for i,part in enumerate(spec['numerical_parts'])])
        g.verify_descriptor(info,'1B','stem',None)
        spec['numerical_parts'][0]['layout']['encoding'] = 'F32LE'
        info['spec_sha256'] = g.digest(g.canonical(spec))
        with self.assertRaises(ValueError):
            g.verify_descriptor(info,'1B','stem',None)

    def test_noncanonical(self):
        for data in [b'{}',b'{"x":3,"x":4}\n',b'{"x":NaN}\n']:
            with self.assertRaises(ValueError):
                g.parse(data)

    def test_exact_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/'x'
            p.write_bytes(b'12345')
            digest = g.digest(b'12345')
            self.assertEqual(g.exact_bytes(p,digest,5),b'12345')
            with self.assertRaises(ValueError):
                g.exact_bytes(p,digest,4)
            with self.assertRaises(ValueError):
                g.exact_bytes(p,g.digest(b'1234'),5)

    def test_event(self):
        x = np.array([.25,.5,1.],'<f4')
        data = dict(probe=dict(features_f32le=x.tobytes().hex(),
                               issued_f32le=np.float32(.625).tobytes().hex()))
        arrays = {'MEM.scale':np.array([.5],'<f4'),'LEARN.scale':np.array([.75],'<f4'),
                  'PRED.intercept':np.array([.125],'<f4')}
        self.assertEqual(g.event_output(data,arrays)['prediction'],.625)
        arrays['MEM.scale'][0] = .75
        with self.assertRaises(ValueError):
            g.event_output(data,arrays)
