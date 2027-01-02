"""Read saved Cargo/nextest outputs; never run their binaries."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import custody as C
import clock_common as K

BAD_XML={'failure','error','skipped','rerunFailure','rerunError','flakyFailure','flakyError'}

def listing(raw,protocol):
    x=C.strict(raw);C.need(set(x['rust-suites'])=={K.PACKAGE},'one exact root library suite')
    suite=x['rust-suites'][K.PACKAGE];C.need(suite['kind']=='lib' and suite['status']=='listed','real compiled library listing')
    selected=[];filtered=[];ignored=[]
    for name,r in suite['testcases'].items():
        C.need(type(r['ignored']) is bool and r['filter-match']['status'] in ('matches','mismatch'),'actual complete listing fields')
        if r['filter-match']['status']=='matches':
            C.need(r['ignored'] is False,'selected tests cannot be ignored');selected.append(name)
        else:filtered.append(name)
        if r['ignored']:ignored.append(name)
    expected=protocol['expected_tests']['tests']
    C.need(sorted(selected)==sorted(expected) and len(selected)==7 and
           x['test-count']==len(suite['testcases'])==len(selected)+len(filtered),'exact7 plus full excluded inventory')
    return {'selected':sorted(selected),'filtered':sorted(filtered),'ignored_outside_selection':sorted(ignored),
            'binary_path':suite['binary-path'],'not_test_execution':True}

def junit_and_logs(xml,stdout,stderr,listed):
    tree=ET.fromstring(xml);cases=list(tree.iter('testcase'))
    C.need(len(cases)==7 and len({(c.attrib['classname'],c.attrib['name']) for c in cases})==7 and
           {(c.attrib['classname'],c.attrib['name']) for c in cases}=={(K.PACKAGE,n) for n in listed['selected']},'seven exact original JUnit names')
    C.need(not any(n.tag in BAD_XML for c in cases for n in c.iter()),'no selected skip/failure/retry')
    C.need(tree.attrib.get('tests')=='7' and all(tree.attrib.get(k)=='0' for k in ('errors','failures','skipped')),'original JUnit totals')
    text=(stdout+b'\n'+stderr).decode(errors='replace');text=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',text)
    passes=[s for s in text.splitlines() if re.search(r'^\s*PASS\s+\[',s)]
    C.need(len(passes)==7 and all(sum(n in line for line in passes)==1 for n in listed['selected']),'all seven original PASS lines')
    summaries=[s for s in text.splitlines() if 'Summary' in s and re.search(r'\btests? run:',s)]
    count=len(listed['filtered']);tail=rf', {count} skipped' if count else r'(?:, 0 skipped)?'
    pattern=rf'^\s*Summary\s+\[[^\]\r\n]+\]\s+7 tests? run:\s*7 passed(?: \((?P<slow>[0-9]+) slow\))?{tail}\s*$'
    C.need(any(re.fullmatch(pattern,s) for s in summaries),'complete original nextest summary')
    return {'passed':7,'selected_ignored':0,'selected_skipped':0,'selected_retries':0,
            'filtered_not_executed':count,'summary_lines':summaries,'original_JUnit':C.pin(xml)}

def default_library_artifacts(raw,source,target):
    records=[C.strict(line) for line in raw.splitlines() if line.startswith(b'{')]
    finished=[r for r in records if r.get('reason')=='build-finished']
    C.need(len(finished)==1 and finished[0].get('success') is True,'actual default lib build finished')
    rows=[r for r in records if r.get('reason')=='compiler-artifact' and
          r.get('target',{}).get('name')=='codex_hepta_infer_worker_host' and r['target'].get('kind')==['lib'] and
          r.get('profile',{}).get('test') is False]
    C.need(len(rows)==1 and rows[0]['filenames'],'one selected ordinary library artifact record')
    paths=[]
    for value in rows[0]['filenames']:
        p=Path(value).resolve(strict=True);C.need(p.is_relative_to(target) and p.suffix in ('.rlib','.rmeta','.so','.a'),'bound ordinary library product')
        paths.append(p)
    C.need(len(paths)==len(set(paths))<=8,'finite unique root library outputs')
    return paths,rows[0]
