import unittest
import numpy as np
from . import massive_eval as e, massive_cell as m


class Multi(unittest.TestCase):
    def test_code(self):
        x=m.codes(2048)
        self.assertEqual(x.shape,(2048,32))
        # Differences of event indices are exactly the non-constant XOR differences.
        self.assertLessEqual(float((x[1:]@x[0]).max()),.50000001)
        self.assertTrue(np.allclose(np.linalg.norm(x,axis=1),1))
        with self.assertRaises(ValueError):
            m.codes(2049)

    def test_antagonism(self):
        rules,w=m.content()
        reader=m.Matcher(rules)
        self.assertEqual(reader.active("zh","English only"),[])
        self.assertEqual(reader.active("fr","Taxi taxi"),reader.active("fr","taxi"))
        for lang,case,winner in [
           ("en","please play a podcast","play_podcasts"),("zh","现在几点","datetime_query"),
           ("es","apaga las luces","iot_hue_lightoff"),("fr","Éteins les lampes","iot_hue_lightoff"),
           ("fr","Quelle heure est-il à Lima ?","datetime_convert"),
           ("fr","Allume la lampe et éteins la lampe.",None),("fr","Taxi et podcast",None),
           ("fr","Volume, volume, volume et non le trafic","transport_traffic"),
           ("zh","出租车和咖啡",None),("es","zzzz",None)]:
            answer=e.predict(lang,[case],w)[0]["main"][0]
            self.assertEqual(int(answer),-1 if winner is None else m.ORDER.index(winner))

    def test_vote(self):
        for row,out in [([1,-1,-1,-1],-1),([2,2,1,1],-1),([0,1,2,3],-1),
                        ([0,0,1,-1],0),([13,13,13,14],13),([-1,-1,-1,-1],-1)]:
            self.assertEqual(e.vote(row),out)

    def test_bank(self):
        for scale in m.SCALES:
            base,t,n,j=m.tables(scale)
            self.assertEqual(int((base!=t).sum()),946)
            self.assertTrue(np.array_equal(t[:n],base[:n]))
            self.assertFalse(t[n:,:j].any())
            self.assertFalse(t[:n,j:].any())

    def test_counts(self):
        y=np.array([0,1,2,3,4])
        z=np.array([[0,0,0,0],[1,1,3,-1],[2,-1,-1,-1],[1,1,1,1],[-1,-1,-1,-1]])
        reports={l:dict(main=z[:,i]) for i,l in enumerate(m.LANG)}
        record=e.assemble(y,reports)
        self.assertEqual(record["correct_languages"],[2,1,1,0,1])
        self.assertEqual(record["all_missed"],1)
        self.assertEqual(record["unanimous_wrong"],1)
        self.assertEqual(record["vote"]["correct"],2)


if __name__=="__main__":
    unittest.main()
