"""Render and inspect only the project's own isolated test form."""
from pathlib import Path
import json,os,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from calendar_form.contract import require,canonical,digest,envelope,decode
from calendar_form.verify import expected,audit
from calendar_form.store import Store,Port
from neuron_task.events import materialize


def session(items,channel,path):
    from calendar_form.desktop import Driver,View,isolated
    isolated()
    store=Store(path)
    view=None
    try:
        view=View(Port(store))
        io=Driver(view)
        seq=rev=serial=checks=0
        rows=[]
        stack=[]
        record=[]
        def confirm(snapshot):
            nonlocal checks
            require(audit(path)==((rev,serial),snapshot))
            checks+=1
        def submit(item):
            nonlocal seq
            seq+=1
            return io.submit(seq,rev,item)
        def visible():
            status,live=io.filter('F5')
            require(status=='all' and live==rows)
            confirm(live)
            return live
        confirm(rows)
        for item in items:
            require(item['status']=='draft' and item['session']==channel and item['slot']//2+1==channel)
            live=visible()
            request=materialize(item,live)
            if request=='undo':
                require(stack and stack[-1][-1]==item['slot'])
                before,number,_=stack.pop()
                require(submit(request)==('undone',before))
                rev+=1
                serial,rows=number,before
                result='undone'
                view_rows=before
            else:
                result,next_id,future,wanted=expected(rows,serial,request)
                status,view_rows=submit(request)
                require((status,view_rows)==(result,wanted))
                if status in ('added','removed'):
                    stack.append((rows,serial,item['slot']))
                    rev+=1
                serial,rows=next_id,future
            confirm(rows)
            require(io.replay()==('rejected',rows))
            confirm(rows)
            record.append(dict(index=item['index'],task=item['operation'],slot=item['slot'],outcome=result,
                               revision=rev,shown=len(view_rows),after=digest(rows),request=digest(request)))
        for key,obj in [('F6','alarm'),('F7','calendar')]:
            require(io.filter(key)==(obj,[x for x in rows if x['object']==obj]))
            confirm(rows)
        pending=len(stack)
        while stack:
            before,number,_=stack.pop()
            require(submit('undo')==('undone',before))
            rev+=1
            serial,rows=number,before
            confirm(rows)
        require(not rows and not serial and submit('undo')==('no_history',[]))
        require(not visible())
        return envelope(session=channel,events=record,cleanup=pending,checks=checks,empty=True,
                        external_actions=0,stale_frame_rejected=len(record),fixed_keys=io.keys,
                        typed_hex_characters=io.typed)
    finally:
        if view is not None:
            view.root.destroy()
        store.close()


def worker(data):
    from calendar_form.desktop import isolated
    isolated()
    require(type(data) is list and 1<=len(data)<=32)
    require(all(type(item) is dict and set(item)=={'index','operation','status','slot','session'}
                and item['session'] in (1,2) for item in data))
    require([q['index'] for q in data]==sorted({q['index'] for q in data}))
    with tempfile.TemporaryDirectory(prefix='records-') as private:
        out=[]
        for s in (1,2):
            requests=[x for x in data if x['session']==s]
            require(requests)
            out.append(session(requests,s,Path(private)/f'session{s}.sqlite'))
        return envelope(sessions=out,isolated=True,external_actions=0)


def launch(requests):
    with tempfile.TemporaryDirectory(dir=HERE,prefix='private-display-') as folder:
        env={'PATH':'/usr/bin:/bin','HOME':folder,'TMPDIR':folder,'OFFLINE_FORM':'isolated-v1',
             'XDG_CONFIG_HOME':folder,'XDG_CACHE_HOME':folder,'PYTHONDONTWRITEBYTECODE':'1',
             'LANG':'C.UTF-8'}
        cmd=['/usr/bin/xvfb-run','-a','-s','-screen 0 1100x700x24 -noreset -nolisten tcp',
             '/usr/bin/python3','-B',str(HERE/'interaction.py'),'--private']
        body=subprocess.check_output(cmd,cwd=folder,env=env,input=canonical(requests),timeout=720)
        return decode(body)


if __name__=='__main__':
    require(sys.argv[1:]==['--private'])
    sys.stdout.buffer.write(canonical(worker(decode(sys.stdin.buffer.read(65537))))+b'\n')
