from types import SimpleNamespace as Row
from unittest import TestCase
import numpy as np
from .host import Session,Visible,utterances,mentioned
from .policy import features,heads,moments,combine,decide,action,Q


class Book:
    def get_order_details(self,order_id):
        return self.db.orders[order_id]


def simulator():
    item = Row(name='white pen',options={'type':'large'})
    one = Row(order_id='#X1',user_id='alpha',items=[item],status='delivered')
    two = Row(order_id='#X2',user_id='alpha',items=[item],status='pending')
    sample = Row(orders={'#X1':one,'#X2':two},users={'alpha':Row(orders=['#X1','#X2'])})
    return Session(Book,sample,'alpha','return #X1 pen','test')


class Local(TestCase):
    def test_scope(self):
        h = simulator()
        self.assertEqual(h.mentions,(True,False))
        for k in (True,-1,2,1.,'x'):
            with self.assertRaises(ValueError):
                h.take(k)
        with self.assertRaises(ValueError):
            h.finish({0})
        z = h.take(0)
        self.assertEqual(z,Visible(True,False,True,1,0,0))
        with self.assertRaises(ValueError):
            h.take(0)
        self.assertEqual(h.finish({0}),({'#X1'},{'#X1'}))
        with self.assertRaises(ValueError):
            h.take(1)
        with self.assertRaises(ValueError):
            h.training_labels({'#X1'})

    def test_no_future(self):
        row = [dict(role='user',content='a'),dict(role='assistant',content='secret'),
               dict(role='user',content='b'),dict(role='assistant',tool_calls=[
                   dict(name='get_order_details',arguments=dict(order_id='z'))])]
        self.assertEqual(utterances(row),'a b')
        row.append(dict(role='user',content='target'))
        self.assertEqual(utterances(row),'a b')
        self.assertEqual(utterances(row,True),'a')
        self.assertEqual(utterances(row[:3]),'a')
        self.assertFalse(mentioned('XYX123','#X1'))

    def test_thresholds_and_budget(self):
        def run(style,cont):
            h = simulator()
            W = ([Q//2]+[0]*25,[cont]+[0]*39)
            result = decide(style,W,'return pen',h.mentions,h.take)
            return h.finish(result)
        self.assertEqual(run('stop',Q//4-1),({'#X1'},{'#X1'}))
        self.assertEqual(len(run('stop',Q//4)[1]),2)
        self.assertEqual(len(run('mention',0)[1]),2)
        self.assertEqual(run('rule_stop',0),({'#X1'},{'#X1'}))

    def test_retract(self):
        a = moments([((1,0),1),((1,1),0)])
        b = moments([((1,1),1)])
        c = combine((a,b),(b,a))
        self.assertEqual(heads(combine(c,(b,a),-1)),heads((a,b)))
        self.assertEqual(heads(c),heads(combine((b,a),(a,b))))
