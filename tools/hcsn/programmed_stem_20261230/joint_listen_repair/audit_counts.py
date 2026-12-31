"""Independent arithmetic checks using the standard library and released aggregates only."""
from pathlib import Path
import json,base64,hashlib,struct
D=Path(__file__).resolve().parent


def need(ok):
    if not ok:raise ArithmeticError('unexpected counter')


def load(name):return json.loads((D/(name+'.json')).read_bytes())


def sha(b):return hashlib.sha256(b).hexdigest()


def confirm(table,n,clean=None):
    for k,row in table.items():
        prior=clean if k=='fixed' else table['prior']
        if k in ('contrast','replay'):continue
        need(sum(row[x]for x in ('correct','wrong','refused'))==n)
        need(row['correct']<=row['forced'] and row['wrong']<=n-row['forced'])
        a,b=row['forced_pair']
        c,d=row['issued_pair']
        need(a>=c>=0 and b>=d>=0)
        if k=='abstain':
            need(row['forced_pair']==prior['forced_pair']and row['forced']==prior['forced'])
            need(row['forced_changed']==0)
            need(row['wrong']==prior['wrong']-row['wrong_to_refused'])
            need(row['correct']==prior['correct']-row['correct_to_refused'])
            need(row['refused']==prior['refused']+row['issued_changed'])
            continue
        need(row['refused']==prior['refused'])
        win=prior['forced_pair'][0]-a
        loss=b-prior['forced_pair'][1]
        fixed=prior['issued_pair'][0]-c
        error=d-prior['issued_pair'][1]
        need(win>=fixed>=0 and loss>=error>=0)
        need(row['forced']==prior['forced']+win-loss)
        need(row['correct']==prior['correct']+fixed-error)
        need(row['fired']==row['forced_changed']==win+loss+row['other_top_changed'])
        need(row['issued_changed']==fixed+error+row['other_changed'])
        if k=='main'and 'contrast' in table:
            for tag,u,v in [('top',win,loss),('candidate',fixed,error)]:
                pair=table['contrast'][tag]
                need((pair['wins'],pair['losses'])==(u,v))
                need(abs(pair['delta_pp']-100*(u-v)/n)<1.e-10)


def run():
    lines=(D/'FREEZE.sha256').read_text().splitlines()
    for line in lines:
        h,n=line.split()
        need(sha((D/n).read_bytes())==h)
    packet=base64.b64decode((D/'L8R1.b64').read_text().strip(),validate=True)
    aux=base64.b64decode((D/'PATCH.b64').read_text().strip(),validate=True)
    layout=load('LAYOUT')
    need(len(packet)==1152 and sha(packet)==layout['L8R1.b64']['sha256'])
    need(sha(packet[:1120])==packet[1120:].hex() and packet[:4]==b'L8R1')
    need(packet[60:72]==aux and sha(aux)==layout['PATCH.b64']['sha256'])
    need(list(struct.unpack('<H10B',aux))==layout['fields'])
    z=b'LST1'+packet[4:60]+struct.pack('<3f',.96,30,3775)+packet[72:1120]
    need(sha(z+hashlib.sha256(z).digest())==layout['upstream'])
    pred=load('PREDICT')
    report=load('SCORES')
    need(sha((D/'PREDICT.json').read_bytes())==report['prediction_digest'])
    need(pred['n']+len(pred['missing'])==576)
    need(pred['n']==report['main']['n']+report['extra']['n'])
    checks=0
    for window in ('main','extra'):
        case=report[window]
        need(sum(case['by_digit'])==case['n'])
        for task,heads in case['runs'].items():
            for key,table in heads.items():
                confirm(table,case['n'],case['runs']['clean'][key]['prior'])
                checks+=1
    for group,heads in load('DEV_CONTRAST').items():
        for table in heads.values():
            confirm(table,1800 if group=='fit'else 480)
    need(all(v==pred['n']for v in pred['api'].values()))
    return dict(files_locked=len(lines),audited_panels=checks,source=pred['source'],
                recordings=pred['n'],prediction_arrays=len(pred['predictions']))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
