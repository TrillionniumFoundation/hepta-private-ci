import unittest,random,json
from exit_cross import decompose,CELLS,METRICS,HERE,END,EXIT,response
from check_exit import block,audit
from test_counter import Tokenizer,SPACE


class Score:
    @staticmethod
    def outcome(ids,limit,thinking,tok,target):
        ids=ids[:limit]
        done=ids[-1] in END
        pos=ids.index(EXIT)+1 if thinking else 0
        label=tok.decode(ids[pos:-1] if done else ids[pos:]).strip()
        return dict(stop=int(done),correct=int(done and label==target),
                    format=int(done and len(label)==1 and label.isdecimal()))


class Exit(unittest.TestCase):
    def test_reply(self):
        tok=Tokenizer()
        pre=[SPACE]*64+[EXIT,SPACE]
        for ids,goal in [([15,END[1]],1),([16,END[0]],0),([15,15],0),([END[0]],0)]:
            row=response(Score,tok,pre,ids,0)
            self.assertEqual(row['correct'],goal)
            self.assertEqual(row['tokens'],len(ids))

    def test_all_binary_interventions(self):
        rng=random.Random(577)
        for _ in range(64):
            data={k:[dict.fromkeys(METRICS,rng.randrange(2)) for i in range(40)] for k in CELLS}
            for key in data:
                for row in data[key]:
                    row['tokens']+=1
            result=decompose(data)
            result.update(same_prefix=0,natural={})
            block(result,40)

    def test_sealed(self):
        src=HERE/'exit.json'
        if not src.is_file():
            self.skipTest('requires the exit receipt')
        result=json.loads(src.read_bytes())
        reference=json.loads((HERE/'counter.json').read_bytes())
        audit(result,reference)
        result['groups']['all']['effects']['correct']['twice_answer']+=1
        with self.assertRaises(AssertionError):
            audit(result,reference)


if __name__=='__main__':
    unittest.main()
