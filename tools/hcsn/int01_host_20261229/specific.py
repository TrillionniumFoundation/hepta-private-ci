"""Only run the designated consumer test. Do not use test data for model execution."""


def run_selected(binary,work,listing):
    names=sorted(re.findall(r'^(.+): test$',listing,re.M))
    ensure(len(names)==len(set(names))==333 and names.count(CASE)==1,'expected single new case')
    print('REPLAY',len(names),CASE,'input_bytes',len(DATA),flush=True)
    payload=work/'verified-hcsn-stream.json'
    with payload.open('xb') as h:
        h.write(DATA)
    payload.chmod(0o400)
    out,record=monitor(binary,work,work/'physical.log',CASE)
    actual=re.findall(r'^test (.*?) \.\.\. (ok|ignored|FAILED)\b',out,re.M)
    if (record['returncode'] or record['stop'] or record['started']!=1 or record['nested_count']
        or not record['tmpfs'] or not record['temporary_cases_removed'] or actual!=[(CASE,'ok')]
        or not re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 332 filtered out',out)):
        tail=out[-2800:].replace(str(work),'<trial>').replace(str(Path.home()),'<home>')
        raise RuntimeError((record,tail))
    observed=json.loads((work/'consumed-frames.json').read_bytes())
    ensure(observed['input_bytes_sha256']==sha(DATA) and payload.read_bytes()==DATA,'record integrity')
    ensure(len(observed['records'])==len(json.loads(DATA)),'model count')
    return out,dict(exact=record,exact_name=CASE,listed=len(names),all_listed=index_id(names),
                    build_medium=media(work)[1],temporary_home=True,persistence_qualification=False,
                    actual_forwards_in_consumer=0,observed=observed,
                    test_args=['--test-threads=1','--color','never','--format','pretty','--exact',CASE])
