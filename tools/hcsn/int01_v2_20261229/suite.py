"""Also exercise every non-physical library test in the same freshly built binary."""
def separate_suite(binary,work,listing):
    names=sorted(re.findall(r'^(.+): test$',listing,re.M))
    skip='cell_journal::tests::temporal::mixed::physical::'
    omitted=sorted([CASE,skip+'consume_actual_twogeneration_frames_through_typed_cell_journals'])
    included=[n for n in names if skip not in n]
    v2=[n for n in names if n.startswith(('temporal_trace_v2::tests::','cell_journal::tests::temporal::v2::'))]
    original=[n for n in names if n not in v2]
    ensure(len(names)==len(set(names))==347 and len(v2)==13 and len(included)==345,'suite inventory')
    ensure(sorted(set(names)-set(included))==omitted,'precise fixture exclusion')
    ensure(index_id(original)=='c13ed24e9e67a2c4223a0d42e870595209e7cbececad4f5b6374c573d45b7758','legacy tests')
    print('V2_SUITE',len(included),len(v2),flush=True)
    out,suite=monitor(binary,work,work/'suite.log')
    actual=re.findall(r'^test (.*?) \.\.\. (ok|ignored|FAILED)\b',out,re.M)
    if suite['returncode'] or suite['stop'] or not suite['tmpfs'] or not suite['temporary_cases_removed']:
        raise RuntimeError((suite,out[-2400:].replace(str(work),'<trial>').replace(str(Path.home()),'<home>')))
    verify_coverage(included,[n for n,_ in actual],suite)
    ensure(all(status=='ok' for _,status in actual) and
           re.search(r'test result: ok\. 345 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out',out),'suite results')
    return dict(passed=345,failed=0,filtered=2,ignored=0,measured=0,all_names=index_id(names),
                passed_names=index_id(sorted(actual)),previous_inventory=index_id(original),
                added=index_id(v2),v2_tests=len(v2),excluded=omitted,diagnostics=suite)
