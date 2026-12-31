"""Pre-deployment, hand-authored inputs only."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from predict_frames import DecimalCell,infer
def main(root):
    prompts=[
       "Jin has 15.0 red pens and 12.0 green pens. How many pens in all?",
       "Jin has 21 pens. Mira has 8 pens. How many more pens does Jin have than Mira?",
       "A ticket costs $3.50 each. I bought 5 tickets. How much did I pay in total?",
       "We divided 84 pears equally among 7 people. How many pears did each get?",
       "I had 13 pens and 5 pens. I sold 4 pens. How many pens are left?",
       "There are 3 pens and 5 pens. They cost $2 each. How much did they cost altogether?",
       "A ship is blue. What time is it?",
       "A ball costs $1.20. A note costs $2.15. What is the total cost?",
       "I have 5 books and 9 books and 2 books. How many books in all?",
       "He owned 84 toys. He gave 3 toys away. He sold 19 toys. How many toys are left?",
       "I have 2 m and 12 cm. How many centimeters in all?"]
    target=['27','13','17.5','12','14','16',None,'3.35','16','62',None]
    with DecimalCell(root/'deps',root/'tiers/1B') as cell:
        z=infer(prompts,cell,root/'tiers/S10.f32')
    outcomes=z['events']['main']
    print(json.dumps(dict(items=[dict(guess=row,expected=y,match=row[0]==y) for row,y in zip(outcomes,target,strict=True)],
                  report=z['report']),sort_keys=True,indent=1))
if __name__=='__main__':main(Path(sys.argv[1]))
