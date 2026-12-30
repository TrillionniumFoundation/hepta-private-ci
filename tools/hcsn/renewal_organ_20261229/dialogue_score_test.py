"""Synthetic-only tests. No data path, model process, or source sample is opened."""
from fractions import Fraction
from math import comb
from unittest.mock import patch
import json
import unittest
import dialogue_score as d

WX='Weather_1.GetWeather'
REST='Restaurants_2.ReserveRestaurant'
PLAY='Music_3.PlayMedia'


def ref(key=WX,field=('missing',None),known=True):
    return dict(scope='single',service_intent=key,
                seven=d.protocol._project(key,d.protocol.TARGET7,d.protocol.NEAR7),
                sixty_four=d.protocol._project(key,d.protocol.TARGET64,d.protocol.NEAR64),
                known_service=known,transactional=key in (REST,PLAY),
                required_slots_present=False,field=field)


WIN=bytes((1,1,2,1,0,0,63,1,0))
LOSE=bytes((2,1,1,1,63,0,44,1,0))
SAME=bytes((2,2,2,0,63,63,63,0,0))


def wins(n=10):
    return [(True,i,WIN,ref()) for i in range(n)]


def event(service,name,values=None,slots=None):
    return dict(service=service,state=dict(active_intent=name,slot_values=values or {}),slots=slots or [])


class Synthetic(unittest.TestCase):
    def test_exact_sign(self):
        for n in range(31):
            for gains in range(n+1):
                den=1<<n
                fraction=Fraction(sum(comb(n,j) for j in range(gains,n+1)),den)
                got=d.binomial(gains,n-gains)
                self.assertEqual(got['p_le_0_025'],fraction<=Fraction(1,40))
                self.assertEqual(got['p_one_sided'],float(fraction))
        self.assertFalse(d.binomial(5,0)['p_le_0_025'])
        self.assertTrue(d.binomial(6,0)['p_le_0_025'])
        tiny=d.binomial(5000,0)
        self.assertIsNone(tiny['p_one_sided'])
        self.assertIn('E-1506',tiny['p_scientific'])

    def test_joint_first_only(self):
        scored=d.evaluate(wins(6)+[(False,i,LOSE,ref()) for i in range(12)])
        self.assertTrue(scored['gate']['passed'])
        self.assertEqual(scored['first']['all']['seven']['main']['net'],6)
        self.assertEqual(scored['later']['all']['sixty_four']['main']['net'],-12)
        self.assertEqual(scored['later']['dedup']['n'],12)
        self.assertFalse(d.evaluate([])['gate']['passed'])

    def test_one_width_blocks(self):
        row=WIN[:4]+SAME[4:]
        g=d.evaluate([(True,i,row,ref()) for i in range(10)])['gate']
        self.assertTrue(g['seven']['passed'])
        self.assertFalse(g['sixty_four']['passed'])
        self.assertEqual(g['decision'],'keep_parent')

    def test_group_blocks(self):
        r=ref(PLAY,('not_applicable',None),False)
        row=bytes((3,5,5,1,44,44,44,0,0))
        out=d.evaluate(wins(15)+[(True,18,row,r)])
        n=out['gate']['seven']
        self.assertTrue(n['paired']['p_le_0_025'])
        self.assertFalse(n['passed'])
        self.assertEqual(n['declining_groups'],[PLAY])
        self.assertEqual(out['first']['all']['seven']['macro_service_intent']['new'],0.5)
        self.assertEqual(out['first']['all']['seven']['mapped_strata']['unseen']['n'],1)

    def test_macro_service_vs_class(self):
        r1=ref('Media_3.FindMovies',('not_applicable',None))
        r2=ref('Movies_3.FindMovies',('not_applicable',None))
        rows=wins(1)+[(True,1,bytes((5,5,5,0,54,54,54,0,0)),r1)]
        rows.extend((True,i+2,SAME,r2) for i in range(3))
        result=d.evaluate(rows)['first']['all']['seven']
        self.assertAlmostEqual(result['macro_service_intent']['new'],2/3)
        self.assertAlmostEqual(result['macro_target']['new'],(1+1/4)/2)

    def test_dedup_blocks(self):
        rows=[(True,0,WIN,ref()) for i in range(9)]+[(True,1,LOSE,ref())]
        g=d.evaluate(rows)['gate']['sixty_four']
        self.assertTrue(g['paired']['p_le_0_025'])
        self.assertFalse(g['passed'])
        self.assertEqual((g['dedup_n'],g['dedup_net']),(2,0))
        self.assertEqual(d.normalize('  AbC-2!  '),d.normalize('abc 2'))

    def test_nonmapped_before_dedup(self):
        rows=[(True,0,WIN,dict(scope='none')),(True,0,SAME,ref()),
              (True,1,WIN,dict(scope='multi')),(True,2,WIN,ref('Movies_1.FindMovies')),
              (True,3,SAME,ref('Media_3.PlayMovie'))]
        out=d.evaluate(rows)['first']
        c=out['all']['seven']
        self.assertEqual(c['main']['n'],1)
        self.assertEqual(c['main']['strong'],0)
        self.assertIsNone(c['main']['strong_accuracy'])
        self.assertEqual(c['scope']['near']['strong_rate'],1)
        self.assertEqual(c['scope']['outside']['strong_rate'],0)
        self.assertEqual(c['scope']['multi']['n'],1)
        self.assertEqual(out['dedup']['seven']['main']['n'],0)

    def test_seat_and_relative_slots(self):
        row=bytes((0,0,1,1,0,0,0,0,4))
        day=WIN[:8]+bytes([27])
        out=d.evaluate([(True,0,row,ref(REST,('party',4),False)),
                        (True,1,row,ref(REST,('party',2),False)),
                        (True,2,row,ref(REST,('missing',None),False)),
                        (True,3,day,ref(WX,('weather_relative',27))),
                        (True,4,day,ref(WX,('other_date',None)))])['first']['all']['fields']
        self.assertEqual(out['restaurant']['rate_given_representable'],.5)
        self.assertEqual(out['restaurant']['counts']['extraneous_if_missing'],1)
        self.assertEqual(out['restaurant']['counts']['seven_new_and_field'],1)
        self.assertEqual(out['weather']['counts']['sixty_four_strong_and_field'],1)
        self.assertEqual(out['weather']['represented_hits_per_explicit'],.5)
        self.assertEqual(out['weather']['rate_given_representable'],1)

    def test_bad_semantics(self):
        for pos,value in [(0,7),(1,7),(2,7),(3,2),(4,64),(5,64),(6,64),(7,2),(8,32),
                          (2,4),(6,19),(3,0),(7,0)]:
            row=bytearray(WIN)
            row[pos]=value
            with self.assertRaises(ValueError):
                d.verify_row(bytes(row))
        with self.assertRaises(ValueError):
            d.verify_row(WIN[:-1])

    def test_bad_seal(self):
        key=['001']
        uid=d.digest(b'one')
        args={'001':{'uids':uid,'rows':WIN.hex()}}
        raw=json.dumps(args).encode()
        self.assertEqual(d.predictions(raw,{'sha256':d.digest(raw)},key)['001'][1],WIN)
        with self.assertRaises(ValueError):
            d.predictions(raw+b' ',{'sha256':d.digest(raw)},key)
        for payload in [b'{}',b'{"001":{},"001":{}}',
                        json.dumps({'001':{'uids':uid,'rows':'00'}}).encode(),
                        json.dumps({'001':{'uids':'a','rows':WIN.hex()}}).encode()]:
            with self.assertRaises(ValueError):
                d.predictions(payload,{'sha256':d.digest(payload)},key)

    def test_uid_order(self):
        ids=[d.digest(bytes([i])) for i in (1,2)]
        source=[(v,True,'Synthetic') for v in ids]
        pin=d.digest(''.join(ids).encode())
        self.assertEqual(len(d.align(iter(source),(pin,WIN*2))),2)
        for records,rows in [(source[::-1],WIN*2),(source,WIN)]:
            with self.assertRaises(ValueError):
                d.align(iter(records),(pin,rows))

    def test_artificial_in_memory_protocol(self):
        # Construct all frame dictionaries here. Only the metadata check is replaced by a mock.
        turns=[dict(speaker='SYSTEM',utterance='fixture'),
               dict(speaker='USER',utterance='x tomorrow',frames=[
                   event('Weather_1','GetWeather',{'date':['synthetic date'],'city':['fixture']},
                         [dict(slot='date',start=2,exclusive_end=10)])]),
               dict(speaker='USER',utterance='z',frames=[event('Weather_1','NONE')]),
               dict(speaker='USER',utterance='u',frames=[event('Weather_1','GetWeather'),
                                                        event('Weather_1','GetWeather')])]
        raw=json.dumps([{'turns':turns}]).encode()
        listing={'test/dialogues_%03d.json'%i:(d.protocol.object_id('blob',raw),len(raw))
                 for i in range(1,35)}
        entry=d.protocol.plan(listing)[0]
        contract=dict(mappings={WX:dict(required=['city'],seen_service=True,transactional=False)})
        uid=[d.digest(f'{d.protocol.COMMIT}/{entry[0]}/0/{i}'.encode()) for i in range(1,4)]
        preds={'001':(d.digest(''.join(uid).encode()),WIN[:8]+bytes([27])+SAME*2)}
        class Memory:
            def __truediv__(self,name):
                return self
            def read_bytes(self):
                return raw
        with patch.object(d.protocol,'metadata',return_value=(None,listing)):
            records=list(d.verified_records(Memory(),[entry],listing,contract,preds))
        self.assertEqual(len(records),3)
        self.assertEqual(records[0][-1]['field'],('weather_relative',27))
        self.assertTrue(records[0][-1]['required_slots_present'])
        self.assertEqual([r[0] for r in records],[True,False,False])
        self.assertEqual([r[-1]['scope'] for r in records],['single','none','multi'])
        out=d.evaluate(records)
        self.assertEqual(out['first']['all']['fields']['weather']['correct'],1)
        self.assertNotIn('tomorrow',json.dumps(out))


if __name__=='__main__':
    unittest.main(verbosity=2)
