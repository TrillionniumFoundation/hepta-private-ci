"""Authored examples for debugging, including explicitly unanswerable cases. No independent validation."""
import json,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from planner import Planner,EquationCell,Field,image,from_layers
DEV=[
('盒子里原有12支铅笔,拿走3支,又放入7支。现在还剩多少支？','16'),
('A tank initially held 30 L. It lost 12 L then 5 L was added. How much water remains in liters?','23'),
('A machine makes 7 toys per hour for 3 hours. How many toys in total?','21'),
('每小时行驶60千米，行驶2小时，路程是多少米？','120000'),
('With 2 boxes of 6 pens each, how many pens?','12'),
('Jay read 12 pages. Kate read 5 more pages than Jay. How many did they read together?','29'),
('每箱有16杯水，买来3箱。送出4杯后还剩多少杯？','44'),
('每小时产120件。工作30分钟，一共产多少件？','60'),
('一台设备传输速度为8 MB/s，持续2分钟，总共传输多少 MB？','960'),
('一台设备每秒下载4 MB，下载60 MB需要多少秒？','15'),
('A 20 GB drive has 4 GB in use. How much space is free in GB?','16'),
('A car covered 90 km in 1.5 hours. What was its speed in km per hour?','60'),
('25件衣服平均分给5人。每人获得多少件？','5'),
('分给朋友7颗，最后还剩11颗。原来有多少颗？','18'),
('After selling 4 pens, Dan now has 5 pens. How many did he have originally?','9'),
('A book costs $8. She bought 4 books. What is the total price in dollars?','32'),
('每件售价15元，买4件，付了100元。应找回多少元？','40'),
('一杯水300毫升，另一杯200毫升。共有多少升？','1/2'),
('20块糖拿走6块，后来放回3块，还剩多少块？','17'),
('A $24 shirt is discounted by 25%. How much is the final price?','18'),
('把 3.5 公里换算成多少米？','3500'),
('A bag has 3 balls, a second bag has 5 balls. How many in total?','8'),
('There are 4 boxes with 8 apples each and 2 boxes with 5 apples each. How many apples in all?','42'),
('A budget of $25 pays for 3 tickets at $6 each. How much is left?','7'),
('Li has 15 pencils. Dan has 4 fewer than Li. How many pencils does Dan have?','11'),
('一块硬盘容量100 GB，已用40 GB，又写入3 GB，剩余空间多少 GB？','57'),
('The counter has 12, gets 5, and has 6 remaining. How many now?',None),
('两辆车共行驶500米，第一辆车行驶多少米？',None),
('一箱装20件，另一箱装若干件，总共多少件？',None),
('一杯有20毫升水，另一杯有5克面粉，总共多少毫升？',None),
('A cart has 4 items and an unknown number of boxes. How many items are there?',None),
('A bus used 10 liters to go 35 km. How much money did this cost?',None),
('Share 12 coins equally among 0 people. How many coins per person?',None)]
def debug(work):
    w=image(work,'05')
    f=Field(w)
    z=Counter()
    with EquationCell(work/'deps',*from_layers(w)) as h:
        for i,(s,y) in enumerate(DEV):
            p=Planner(f)
            v=p.answer(s,h)
            z['right' if v==y else 'wrong' if v is not None else 'silent']+=1
            if v!=y:
                print(i,s,v,y,p.path,p.status,p.want,p.factor)
                print([(a.role,a.axis,a.prior,a.post) for a in p.terms],p.query,p.q)
        print(z,sorted(f.used))
if __name__=='__main__':debug(Path(sys.argv[1]))
