"""Run exactly one fixed nine-process Rust integration test on a verified ordinary filesystem."""
import re
CASE='cell_journal::tests::temporal::mixed::next_snapshot::cold::rebuild_mixed_successor_in_independent_processes'
FS=('ext4','xfs','btrfs')


def exact_only(binary,work,env,listing):
    names=sorted(re.findall(r'^(.+): test$',listing,re.M))
    ensure(len(names)==len(set(names))==332 and names.count(CASE)==1,'expected COLD case')
    print('EXACT_DISK',len(names),CASE,media(work)[1],flush=True)
    out,record=monitor(binary,work,work/'cold.log',CASE)
    actual=re.findall(r'^test (.*?) \.\.\. (ok|ignored|FAILED)\b',out,re.M)
    if (record['returncode'] or record['stop'] or record['started']!=1 or record['nested_count']
        or record['tmpfs'] or not record['temporary_cases_removed'] or actual!=[(CASE,'ok')]
        or not re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 331 filtered out',out)):
        tail=out[-2300:].replace(str(work),'<trial>').replace(str(Path.home()),'<home>')
        raise RuntimeError((record,tail))
    return out,dict(exact=record,exact_name=CASE,listed=len(names),all_listed=index_id(names),
                    build_medium=media(work)[1],test_medium=media(work)[1],temporary_home=True,
                    fixture_workers=9,power_cut=False,persistence_qualification=False,
                    test_args=['--test-threads=1','--color','never','--format','pretty','--exact',CASE])
