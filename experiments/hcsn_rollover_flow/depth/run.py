"""Rebuild paired CPU experiments. Tested with GNU C++17 and a 64-bit CPU."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
from .certificate import certify
from .fixture import fixture

HERE=Path(__file__).resolve().parent
conditions=[
    ('primary',2,1,.00024),('fine',4,1,.00024),('float',2,0,.00050),
    ('stress1',2,1,.0015),('stress2',2,1,.003)]
names=['HX','leaky','hard','bit']


def compute(tmp):
    table=tmp/'table.tmp'
    fixture(table)
    for name in ['path','response']:
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(HERE/f'{name}.cpp'),
                        '-o',str(tmp/name)],check=True)
    def launch(name,binary,args):
        with (tmp/f'{name}.tmp').open('w') as f:
            subprocess.run([str(tmp/binary),str(table),*map(str,args)],stdout=f,check=True)
    for name,sub,q,eta in conditions:
        launch(name,'path',['bench',0,8,sub,q,eta])
    launch('ablation','path',['ablate',0,8,2,1,.00024])
    for name,mode,n,s in [('tree','tree',8,2),('gradient','gradient',8,2),('gradfine','gradient',2,4)]:
        launch(name,'response',[mode,n,s])


def collate(tmp,out):
    out.mkdir(exist_ok=True,parents=True)
    def read(name):
        with (tmp/f'{name}.tmp').open() as f:
            return list(csv.reader(f))
    def write(name,fields,rows):
        with (out/f'{name}.csv').open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(fields.split())
            w.writerows(rows)
    timings=[]
    quality=[]
    summary=[]
    for name,sub,q,amp in conditions:
        rows=read(name)
        assert len(rows)==32
        for m,label in enumerate(names):
            cases=sorted(r for r in rows if int(r[1])==m)
            assert [int(r[0]) for r in cases]==list(range(8))
            for lane,model,steps,quant,loops,elapsed,prefix,terminal,esc,low,high,*counts in cases:
                assert int(steps)==sub and int(quant)==q and counts==['1024']*4
                if not name.startswith('stress') or label=='bit':
                    assert int(prefix)==int(terminal)==int(esc)==0
                timings.append([name,lane,label,loops,elapsed])
                quality.append([name,lane,label,steps,quant,amp,prefix,terminal,esc,low,high,*counts])
            summary.append([name,label,32768-sum(int(r[6]) for r in cases),32-sum(int(r[7]) for r in cases),
                            sum(int(r[8]) for r in cases),max(float(r[9]) for r in cases),
                            min(float(r[10]) for r in cases)])
    write('quality','case lane model steps_per_unit six_bit eta prefix_errors final_errors band_violations max_target_zero min_target_one n00 n01 n10 n11',quality)
    write('summary','case model prefix_correct_of_32768 final_correct_of_32 band_violations max_target_zero min_target_one',summary)
    write('timing','case lane model repeats seconds_per_four_paths',timings)
    intervention=[[int(t) for t in row] for row in read('ablation')]
    assert len(intervention)==8192
    rows=[]
    for i in range(1,1025):
        totals=[0,0,0]
        for lane in range(8):
            r=intervention[1024*lane+i-1]
            assert r[:4]==[lane,i,2,2]
            for k in range(3):
                totals[k]+=r[k+2]
        rows.append([i,*totals])
    write('ablation','position flipped_of_32 predicted_flips recomputed_suffix_gates',rows)
    trees=read('tree')
    assert len(trees)==32 and all(r[2:]==['11','4096','0'] for r in trees)
    write('tree','lane model depth gates_for_four_trees errors',[[r[0],names[int(r[1])],*r[2:]] for r in trees])
    deriv=read('gradient')+read('gradfine')
    assert len(deriv)==80
    for r in deriv:
        assert float(r[8])<5.e-7 and float(r[9])<1.e-8 and float(r[10])<1.e-10
        assert int(r[7])==9 and float(r[4])<0
    write('gradient','lane row model steps_per_unit log10_gain max_abs_local count_above_one fd_checks quote_scaled_error gate_scaled_error primal_difference',
          [[*r[:2],names[int(r[2])],*r[3:]] for r in deriv])
    (out/'certificate.json').write_text(json.dumps(certify(),indent=2)+'\n')
    print('Median milliseconds per scalar path, main 6-bit mode')
    for label in names:
        dt=median(float(r[4])/4 for r in timings if r[0]=='primary' and r[2]==label)
        print(label,dt*1.e3)


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--output',type=Path,default=HERE)
    target=args.parse_args().output
    with tempfile.TemporaryDirectory() as d:
        compute(Path(d))
        collate(Path(d),target)
