"""Offline replay of both weight compilers. No ADB and no signing."""
import sys,json,importlib.util,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from dish_compile import compile_packet,sha,check
from dish_expected import reference
def replay(out,base=HERE,large=HERE.parent.parent,pizza=HERE.parent):
    paths={x:large/('scope_'+x+'.npz')for x in ('0.1B','0.5B')}
    for mode in ('plain','gate'):
        guard=mode=='gate'
        src=base/mode
        target=out/mode;target.mkdir(mode=0o700)
        r=compile_packet(pizza,paths,target,guard)
        check(r==json.loads((src/'compiled.json').read_bytes()))
        scores=reference(pizza,guard)
        check(scores==json.loads((src/'expected.json').read_bytes()))
        spec=importlib.util.spec_from_file_location(mode,src/'dish_driver.py')
        driver=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        for name,pin in driver.PINS.items():check(sha((src/name).read_bytes())==pin)
        inputs=[(target/n).read_bytes()for n in ('packet.json','order.bin')]
        values=driver.expected_fields(*inputs)
        summary=json.loads((src/'observed.json').read_bytes())
        check(summary['summary']['cleanup']=='confirmed_absent' and summary['summary']['success'])
        check(summary['observed']==values)
        for stage,record in scores['phases'].items():
            check(all(values[stage][k]==v for k,v in record.items()))
            lines=['INSTRUMENTATION_RESULT: '+k+'='+v for k,v in values[stage].items()]
            check(driver.parse(('\n'.join(lines+['INSTRUMENTATION_CODE: -1'])+'\n').encode(),values[stage])==values[stage])
            bad=[lines+lines[:1],lines[1:],lines+['INSTRUMENTATION_RESULT: new=yes']]
            for neg in bad:
                try:driver.parse(('\n'.join(neg+['INSTRUMENTATION_CODE: -1'])+'\n').encode(),values[stage])
                except ValueError:continue
                raise RuntimeError('unmatched phase')
        for i in (0,1):
            wrong=inputs.copy()
            wrong[i]=bytes([wrong[i][0]^1])+wrong[i][1:]
            try:driver.expected_fields(*wrong)
            except ValueError:continue
            raise RuntimeError('mutated input')
        print(mode,scores['records'],scores['steps'],'aggregate checks passed')
if __name__=='__main__':
    replay(Path(sys.argv[1]).resolve())
