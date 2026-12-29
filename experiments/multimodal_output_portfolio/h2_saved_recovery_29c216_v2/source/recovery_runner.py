"""One explicitly authorized saved-data stage; never dispatches another job."""
from pathlib import Path
import argparse,fcntl,json,os,resource,sys,time,traceback
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'vendor/r1/source'))
sys.path.insert(0,str(HERE))
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R
from h2_saved_runner import Budget,Writer,configure,producer_source
from recovery_admission import binding as admit_binding,plan as admit_plan,history,original_controls
from recovery_source import inventory as source_inventory


def main():
    entry=time.monotonic();p=argparse.ArgumentParser()
    for name in ('root','source-sha','binding','binding-sha','stage','output','plan','plan-sha'):
        p.add_argument('--'+name,required=True)
    for name in ('task','completions','completions-sha'):p.add_argument('--'+name)
    a=p.parse_args();io.require(a.stage in R.RESOURCE,'fixed new saved consumer stage')
    limits=R.RESOURCE[a.stage];environment=configure(limits);budget=Budget(entry,limits)
    root=Path(a.root).resolve(strict=True);out=Path(a.output)
    io.require(root==Path(R.SOURCE_ROOT) and a.plan==R.PLAN_PATH and a.plan_sha==R.PLAN_PIN['sha256'],
        'new owned source and unchanged exact original plan')
    error=None;secondary=[];returned=None;journal=None;writer=None;before=None
    archive=None;journal_pin=None;index_after=None;old_before=None;lockfd=None
    try:
        budget.work();io.require(out.parent==Path(R.OUTPUT_ROOT) and out.parent.is_dir(),
            'new installed owned output parent')
        ident='join' if a.stage=='join' else a.task
        io.require(out.name==ident and (a.stage=='join' or ident in R.FRESH_IDS),
            'no original stage output/key is reused')
        lockfd=os.open(out.parent/'STAGES.lock',os.O_RDWR|os.O_CREAT|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
        fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB);os.fsync(lockfd);io.sync_dir(out.parent)
        from h2_saved_inventory import walk_files
        total=files=0;traversal={}
        for path,name,word in walk_files(out.parent,budget.work,file_cap=500000,
                byte_cap=C.GLOBAL_OUTPUT_CAP,metrics=traversal):
            total+=word[2];files+=1
        out=io.exclusive_dir(out);writer=Writer(out,budget,total)
        writer.json('GLOBAL_OUTPUT_BEFORE.json',{'bytes':total,'files':files,'traversal':traversal,
            'exclusive_lock':str(out.parent/'STAGES.lock'),'max_parallel_new_stages':1})
        writer.json('REQUEST.json',vars(a));writer.json('ENVIRONMENT.json',environment)
        before=source_inventory(root,a.source_sha,budget.work);writer.json('SOURCE_BEFORE.json',before)
        b=admit_binding(a.binding,a.binding_sha,a.source_sha)
        writer.raw('ROOT_BINDING.original.json',io.read(a.binding,1<<20))
        writer.json('ORIGINAL_INTERRUPTION_HISTORY.json',history(root))
        from recovery_resource import admit as admit_resource
        admit_resource(a.stage,writer,budget.work)
        old_before=original_controls(root,writer,numpy_required=a.stage in ('graph','join'),
            full_source=a.stage=='join')
        journal=io.Journal(out/'JOURNAL.jsonl',budget.work,writer.reserve)
        plan,index=admit_plan(root)
        if a.stage=='join':
            io.require(a.task is None and type(a.completions) is str and type(a.completions_sha) is str,
                'one explicit complete hybrid normal binding')
            writer.raw('COMPLETIONS.original.json',io.read(a.completions,C.PLAN_CAP))
            from h2_saved_admission import historical
            writer.json('HISTORICAL_MATH_ADMISSION.json',historical(root/'vendor/r1',writer.raw,budget.work))
            io.source_inventory(R.OLD_SOURCE_ROOT,R.OLD_SOURCE_SHA)
            from recovery_join import join_completed
            returned=join_completed(root,a.source_sha,a.binding,a.binding_sha,plan,index,
                a.completions,a.completions_sha,writer.raw,journal,budget.work)
        else:
            io.require(a.completions is None and a.completions_sha is None,'worker cannot consume invented completions')
            matches=[t for t in plan['tasks'] if t['id']==a.task]
            io.require(len(matches)==1 and matches[0]['kind']==a.stage,'one exact original task slice')
            task=matches[0];prefix=None
            if a.task==R.INTERRUPTED_ID:
                from recovery_prefix import preserve
                prefix=preserve(index,task,writer,budget.work)
            from recovery_tasks import run_task
            returned=run_task(a.stage,task,plan,index,journal,budget.work)
            if prefix is not None:returned['interrupted_prefix']=prefix
        # Drop the full INDEX before source hashing and the small output ZIP.
        del index,plan
        budget.work();writer.json('RESULT.json',returned)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        budget.begin_close()
        if writer is not None:
            def close_step(name,fn):
                budget.close()
                try:
                    value=fn();budget.close();return value
                except BaseException as exc:
                    secondary.append({'phase':name,'error':{'type':type(exc).__name__,'message':str(exc)}})
                    budget.close();return None
            if error is not None:close_step('error',lambda:writer.json('ERROR.json',error))
            if journal is not None:
                journal.checkpoint=budget.close;journal_pin=close_step('journal_close',journal.close)
            after=close_step('source_after',lambda:source_inventory(root,a.source_sha,budget.close))
            if after is not None:
                close_step('source_after_original',lambda:writer.json('SOURCE_AFTER.json',after))
                if not io.exact(before,after):secondary.append({'phase':'source_after','error':'source changed'})
            index_after=close_step('index_after',lambda:io.stream_pin(Path(C.MATH_ROOT)/'evidence/INDEX.json',
                C.INDEX_CAP,budget.close))
            if index_after is not None and not io.exact(index_after,C.INDEX_PIN):
                secondary.append({'phase':'index_after','error':'original INDEX changed'})
            if a.stage=='join' and old_before is not None:
                old_after=close_step('producer_source_after',lambda:producer_source(C.OLD_SOURCE))
                if old_after is not None:
                    close_step('producer_source_after_original',lambda:writer.json('PRODUCER_SOURCE_AFTER.json',old_after))
                    if not io.exact(old_after,old_before):secondary.append({'phase':'producer_source_after','error':'changed'})
            if returned is None:close_step('missing_return',lambda:writer.json('RESULT.json',{'complete':False,'error':error}))
            usage=resource.getrusage(resource.RUSAGE_SELF)
            passed=error is None and not secondary and returned is not None and journal_pin is not None
            process={'schema':'ndu.H2.saved-recovery-stage.process.v2','profile':R.PROFILE,
                'passed_before_archive':passed,'reader_source_manifest_sha256':a.source_sha,
                'binding_sha256':a.binding_sha,'stage':a.stage,'task':a.task,'error':error,
                'preservation_errors':list(secondary),'journal':journal_pin,'index_after':index_after,
                'wall_seconds':time.monotonic()-entry,'user_cpu_seconds':usage.ru_utime,
                'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
                'work_expired':budget.work_expired,'absolute_closing_deadline':budget.close_end,
                'deadline_is_monotonic_process_local':True,'fixed_limits':limits,
                'original_job_restarted':False,'new_scientific_calls':0}
            close_step('process',lambda:writer.json('PROCESS.json',process))
            if not secondary:
                def preserve():
                    writer.reserve_external(C.ZIP_CAP)
                    value=io.small_archive(out,out.with_name(out.name+'.original.zip'),budget.close)
                    writer.external-=C.ZIP_CAP-value['archive']['bytes'];return value
                archive=close_step('archive',preserve)
            passed=passed and not secondary and archive is not None
            receipt={'schema':'ndu.H2.saved-recovery-stage.receipt.v2','profile':R.PROFILE,'passed':passed,
                'reader_source_manifest_sha256':a.source_sha,'binding_sha256':a.binding_sha,'output':str(out),
                'stage':a.stage,'task':a.task,'error':error,'preservation_errors':list(secondary),
                'archive':archive,'old_outer_passed':False,'old_readback_passed':False,
                'original_interrupted_job':R.INTERRUPTED_JOB,'original_terminal_outcome':'unknown',
                'original_job_restarted':False,'new_scientific_calls':0}
            budget.close();raw=io.encoded(receipt);writer.reserve_external(len(raw))
            pin=io.write(out.with_name(out.name+'.RECEIPT.json'),raw,C.FILE_CAP)
            budget.close();print(json.dumps({'passed':passed,'receipt_sha256':pin['sha256']},separators=(',',':')),flush=True)
            budget.close();os._exit(0 if passed else 1)
        budget.close();print(json.dumps({'passed':False,'error':error,'receipt_available':False}),flush=True)
        budget.close();os._exit(1)


if __name__=='__main__':main()
