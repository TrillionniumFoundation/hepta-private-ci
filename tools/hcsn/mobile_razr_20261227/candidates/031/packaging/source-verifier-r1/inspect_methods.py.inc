def inspect_methods(p,inputs,run,f,b):
    inspector={'path':str(INSPECTOR),'bytes':INSPECTOR_BYTES,'sha256':INSPECTOR_SHA};inputs.check(inspector)
    exports=[]
    for package in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree','jdk.internal.org.objectweb.asm.util'):
        exports+=['--add-exports','java.base/'+package+'=ALL-UNNAMED']
    out=run.root/'inspector-classes';out.mkdir();java=f['tools']['java']
    run.command('compile-semantic-inspector',[java,'-m','jdk.compiler/com.sun.tools.javac.Main',*exports,'-d',out,INSPECTOR])
    before_raw=run.command('inspect-actual030',[java,*exports,'-cp',out,'CurrentHistoryBytecodeAudit031',f['parent']['compiled_jar']['path']])
    after_raw=run.command('inspect-actual031',[java,*exports,'-cp',out,'CurrentHistoryBytecodeAudit031',b['compiled_jar']['path']])
    before,after_all=methods(before_raw),methods(after_raw)
    helper=q.PREFIX+'PublicCurrentHistoryRead';new_helper={k:v for k,v in after_all.items() if k[0]==helper}
    after={k:v for k,v in after_all.items() if k[0]!=helper}
    need(not any(k[0]==helper for k in before) and len(new_helper)==4,'exact new lexical helper method cohort')
    delta=[{'class':k[0],'method':k[1],'before':k in before,'after':k in after} for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]
    expected=[{'class':row['entry'][:-6],'method':row['method'],'before':not row['new_method'],'after':True} for row in f['method_proof']['classes']]
    expected.sort(key=lambda row:(row['class'],row['method']))
    need(delta==expected,'independent actual030 ->031 semantic method delta differs')
    unchanged=sum(k in after and after[k]==v for k,v in before.items())
    need(unchanged==322 and len(set(after)-set(before))==2 and not set(before)-set(after),'existing method retention differs')
    report={'schema':'hepta.031.actual-semantic-method-comparison.v1','passed':True,'parent':f['parent']['compiled_jar'],
        'candidate':b['compiled_jar'],'inspector':inspector,'method_delta':delta,'unchanged_existing_methods':unchanged,
        'modified_existing_methods':1,'added_methods_in_existing_classes':2,'new_class_method_count':4,'removed_methods':0,
        'preserved_prepared_input_overlay_count':8,'prepared_input_basis':'all 2826 unrelated entries and all 322 non-allowlisted methods of changed original classes remain equal',
        'old029_async_scope_preserved':True,'old030_monitor_completion_preserved':True,'main028_guidance_preserved':True,
        'donor_delivery':q.ref(b['functional_delivery']),'phone_operations':0}
    return run.write('METHOD-DELTA.json',p.encoded(report))

