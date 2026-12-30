"""Run task_desk.py with hand-built inert fixtures only. Python 3.11+."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPT=Path(__file__).resolve().with_name('task_desk.py')


def obj(service,method,**fields):
    return {'service':service,'method':method,'parameters':fields}


def packed(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8')


def check(ok):
    if not ok:
        raise AssertionError('fixture failure')


def run(data):
    with tempfile.TemporaryDirectory(prefix='desk-check-',dir=Path.cwd()) as scratch:
        outcome=subprocess.run([sys.executable,'-I','-B',str(SCRIPT)],
                input=data,capture_output=True,cwd=scratch,timeout=30,check=False)
        check(not list(Path(scratch).iterdir()))
        return outcome


def main():
    weather=obj('Weather_1','GetWeather',city='合成城',date='2030-02-03')
    restaurant=obj('Restaurants_2','ReserveRestaurant',restaurant_name='演示餐厅',
                   location='示例城',number_of_seats='2',date='2030-02-03',time='18:10')
    music=obj('Music_3','PlayMedia',track='合成轨道 🎵',artist='A & B',device='Kitchen')
    valid=[[],[weather,restaurant,music],[music,music,obj('Movies_3','FindMovies')],
           [obj('合成服务','演示方法',**{'字段乙':' 界面  ','字段甲':'同音','空字符串':'',
                '标点':'<合成> & "A"','控制':'\x00\t\r\n','文字':'e\u0301 / é / 🧩'})],
           [obj('Local','Long',**{'字':'文'*32768+'🎵','另':'尾'})],
           [obj('Local','Scroll',**{'字段'+str(i):str(i) for i in range(40)})]]
    rejected=[b'{}',b'[null]',b'[{}]',b'[{"service":"x","method":"m","parameters":[]}]',
              b'[{"service":"x","method":"m","parameters":{"k":"x","k":"y"}}]',
              b'[{"service":"x","service":"y","method":"m","parameters":{}}]',
              packed([obj('x','m',k=42)]),packed([dict(weather,unexpected=True)]),
              packed([weather,obj('x','m',k=None)]),b'[{"service":"x","method":"m","parameters":{"k":"\\ud800"}}]',
              b'[',b'\xff']
    for batch in valid:
        data=packed(batch)
        out=run(data)
        check(out.returncode==0 and out.stdout==data+b'\n' and json.loads(out.stdout)==batch)
    for data in rejected:
        out=run(data)
        check(out.returncode!=0 and not out.stdout and out.stderr.startswith(b'task_desk failed ('))
    print(json.dumps(dict(valid_batches=len(valid),rejected_batches=len(rejected),
        clicked_rows=sum(len(rows) for rows in valid),
        parameter_rows=sum(len(x['parameters']) for rows in valid for x in rows),
        empty_workspaces=len(valid)+len(rejected),passed=True),sort_keys=True))


if __name__=='__main__':
    main()
