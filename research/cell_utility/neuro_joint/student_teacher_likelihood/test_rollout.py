from unittest import TestCase
from unittest.mock import patch

from . import rollout as r,test_device

d,np=r.d,r.np


class Rollout(TestCase):
    def test_access(self):
        with r.dev.compiled() as (dll,_),patch.object(r.f,"select",side_effect=lambda plan,peer:peer):
            a=test_device.synthetic(dll)
            nodes=[r.dev.Node(a) for _ in range(2)]
            ranks=np.array([19599,19599],dtype=np.uint16)
            tags=np.zeros(2,dtype=np.uint8)
            model=np.arange(19600)
            r.reset(nodes,11)
            self.assertEqual(r.request(nodes,11,0),d.ASK)
            self.assertIsNone(r.route(nodes,11,0,d.ASK,None,None,ranks,tags))
            self.assertEqual(r.request(nodes,11,1),d.USE)
            self.assertEqual(r.route(nodes,11,1,d.USE,None,model,ranks,tags).tolist(),ranks.tolist())
            self.assertEqual(r.request(nodes,11,2),d.USE)
            self.assertIsNone(r.route(nodes,11,2,d.USE,None,None,ranks,tags,False))
            self.assertEqual(r.request(nodes,11,3),d.LOCAL)
            self.assertIsNone(r.route(nodes,11,3,d.LOCAL,None,None,None,None))
