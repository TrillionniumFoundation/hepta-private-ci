"""Synthetic-only binding controls; no NPZ load or real candidate construction."""
import copy
from fractions import Fraction
import hashlib
import json
import unittest
from unittest.mock import patch

import numpy as np
import bound_storage_gap as bound


def records(groups):
    return {group: {name: {'shape':list(a.shape), 'dtype':str(a.dtype),
                          'sha256':hashlib.sha256(a.tobytes(order='C')).hexdigest()}
                    for name,a in sorted(arrays.items())}
            for group,arrays in sorted(groups.items())}


def binding_for(groups):
    identities = records(groups)
    parent = json.dumps(identities['original_fields'],sort_keys=True,separators=(',',':')).encode('ascii')
    return {'schema':bound.SCHEMA, 'parent_id':hashlib.sha256(parent).hexdigest(),
            'groups':identities,
            'u_binary64_bits_hex':format(int(groups['candidate_aux']['u'].view(np.uint64)[0]),'016x'),
            'proxy_energy':{'numerator_hex':'0x1','denominator_hex':'0x1'}}


def fixture():
    d = 5
    fields = {'base_w1':np.zeros((d,d),np.float32), 'base_b1':np.zeros(d,np.float32),
              'a1':np.zeros((1,d),np.float32), 'b1':np.zeros((4,1),np.float32),
              'base_w3':np.zeros(d,np.float32), 'base_b3':np.zeros(1,np.float32),
              'a3':np.zeros((1,d),np.float32), 'b3':np.zeros((1,1),np.float32),
              'base_ln_weight':np.ones(d,np.float32), 'base_ln_bias':np.zeros(d,np.float32)}
    final = {name:a.copy() for name,a in fields.items()}
    final['base_w1'][4,0] = 1.
    groups = {'coefficients':{'a0':np.array([1.,0.,0.,0.,0.]), 'a1':np.zeros(d,np.float64),
                              'v':np.zeros(d,np.float64), 'w':np.ones(1,np.float64)},
              'analytic':{'C':np.full((1,1),6.,np.float64), 'D':np.zeros((1,1),np.float64)},
              'original_fields':fields, 'final_fields':final,
              'candidate_aux':{'u':np.array([1.],np.float64), 'selected_rows':np.array([4],np.int64)}}
    return groups, binding_for(groups)


class BindingControls(unittest.TestCase):
    def test_bound_exact_hand_case_and_unchanged_inputs(self):
        groups, binding = fixture()
        before = records(groups)
        trace = {}
        out = bound.bind_and_audit(groups,binding,trace=trace)
        self.assertEqual(out['ten_field_update_sq'],Fraction(1))
        self.assertEqual(out['audit']['total']['storage_gap_sq'],Fraction(0))
        self.assertEqual(records(groups),before)
        self.assertEqual(trace['status'],'completed')
        self.assertEqual(trace['work'],out['work'])
        self.assertEqual(trace['work']['other_fields_compared'],8)
        self.assertEqual(trace['work']['audit_calls_attempted'],1)
        self.assertEqual(trace['work']['audit_calls_completed'],1)
        self.assertEqual(trace['work']['array_identity_completions'],56)
        self.assertEqual(trace['work']['core_source_checks_completed'],2)
        self.assertFalse(out['file_provenance_verified_here'])
        self.assertEqual(json.loads(json.dumps(trace,allow_nan=False)),trace)

    def test_tampered_array_parent_and_public_u_rejected(self):
        for kind in ('array','parent','u'):
            groups,binding = fixture()
            if kind=='array':groups['final_fields']['base_w1'][4,0]=2.
            if kind=='parent':binding['parent_id']='0'*64
            if kind=='u':binding['u_binary64_bits_hex']='0'*16
            trace={}
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                bound.bind_and_audit(groups,binding,trace=trace)
            self.assertEqual(trace['status'],'failed')
            self.assertEqual(trace['work']['audit_calls_attempted'],0)

    def test_changed_other_field_fails_even_with_updated_array_manifest(self):
        for negative_zero in (False,True):
            groups,binding=fixture()
            groups['final_fields']['base_ln_bias'][0]=-0.0 if negative_zero else 1.0
            binding=binding_for(groups)
            trace={}
            with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
            self.assertEqual(trace['work']['audit_calls_attempted'],0)
            self.assertEqual(trace['status'],'failed')

    def test_proxy_mismatch_keeps_partial_core_work(self):
        groups,binding=fixture()
        binding['proxy_energy']['numerator_hex']='0x2'
        trace={}
        with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
        self.assertEqual(trace['work']['audit_calls_attempted'],1)
        self.assertEqual(trace['work']['audit_calls_completed'],0)
        self.assertEqual(trace['core_trace']['status'],'failed')
        self.assertEqual(trace['core_trace']['work']['body_entries_completed'],25)
        self.assertEqual(trace['core_trace']['work']['head_entries_completed'],5)

    def test_late_input_mutation_is_detected_after_completed_core(self):
        groups,binding=fixture()
        original=bound.storage_gap.audit_storage_gap
        def mutate_after(*args,**kwargs):
            out=original(*args,**kwargs)
            groups['final_fields']['base_b1'][0]=1.
            return out
        trace={}
        with patch.object(bound.storage_gap,'audit_storage_gap',side_effect=mutate_after):
            with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
        self.assertEqual(trace['status'],'failed')
        self.assertEqual(trace['work']['audit_calls_completed'],1)
        self.assertEqual(trace['core_trace']['status'],'completed')
        self.assertEqual(trace['work']['array_identity_completions'],56)

    def test_host_endian_and_core_identity_fail_before_array_audit(self):
        groups,binding=fixture()
        for owner,name,value in ((bound.sys,'byteorder','big'),(bound,'CORE_SHA256','0'*64)):
            trace={}
            with patch.object(owner,name,value):
                with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
            self.assertEqual(trace['status'],'failed')
            self.assertEqual(trace['work']['array_identity_attempts'],0)
            self.assertEqual(trace['work']['audit_calls_attempted'],0)

    def test_strided_and_unaligned_views_keep_canonical_identity(self):
        for kind in ('strided','unaligned'):
            groups,binding=fixture()
            expected=records(groups)
            for arrays in groups.values():
                for name,a in list(arrays.items()):
                    if kind=='strided':
                        memory=np.zeros(tuple(2*x for x in a.shape),dtype=a.dtype)
                        view=memory[tuple(slice(None,None,2) for _ in a.shape)]
                    else:
                        memory=bytearray(a.nbytes+1)
                        view=np.ndarray(a.shape,dtype=a.dtype,buffer=memory,offset=1)
                    view[...] = a
                    arrays[name]=view
            self.assertEqual(records(groups),expected)
            out=bound.bind_and_audit(groups,binding,trace={})
            self.assertEqual(out['ten_field_update_sq'],Fraction(1))
            self.assertEqual(out['audit']['total']['storage_gap_sq'],Fraction(0))

    def test_schema_shapes_hex_and_trace_reuse_rejected(self):
        changes=[]
        groups,binding=fixture();binding['groups']['coefficients']['w']['shape']=[True];changes.append((groups,binding))
        groups,binding=fixture();del groups['analytic']['D'];changes.append((groups,binding))
        groups,binding=fixture();binding['proxy_energy']['denominator_hex']='0x0';changes.append((groups,binding))
        groups,binding=fixture();binding['proxy_energy']={'numerator_hex':'0x2','denominator_hex':'0x2'};changes.append((groups,binding))
        groups,binding=fixture();binding['proxy_energy']['numerator_hex']='0X1';changes.append((groups,binding))
        groups,binding=fixture();groups['original_fields']['base_b3']=np.zeros(2,np.float32);binding=binding_for(groups);changes.append((groups,binding))
        for groups,binding in changes:
            trace={}
            with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
            self.assertEqual(trace['status'],'failed')
            self.assertEqual(trace['work']['audit_calls_attempted'],0)
        groups,binding=fixture()
        trace={'existing':True}
        with self.assertRaises(ValueError):bound.bind_and_audit(groups,binding,trace=trace)
        self.assertEqual(trace,{'existing':True})


if __name__=='__main__':
    unittest.main(verbosity=2)
