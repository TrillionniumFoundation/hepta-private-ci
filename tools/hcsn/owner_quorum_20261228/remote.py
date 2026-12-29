"""No listener. Each call is a distinct Python process receiving one preselected research message."""
import sys


def path_of(session):
    need(code(session),'session label')
    return Path('/tmp')/('hcsn-owner-proof-'+session)


def run_remote(p,ask):
    os.umask(0o077)
    need(ask['scope']==tag(p) and code(ask['challenge']),'client scope')
    if ask['step']==1:
        session=os.urandom(32).hex()
        folder=path_of(session)
        enroll(folder,p,session)
        req=request(p,session,ask['ticket'],ask['challenge'])
        answer=compare(folder,p,session,req)
        need(answer['status']=='stored','first admission')
        result=dict(step=1,scope=tag(p),query=tag(ask),answer=answer,
                    bytes=sum((folder/k).stat().st_size for k in ('8.json','9.json')))
    else:
        need(ask['step']==2 and ask['other']!=ask['ticket'],'second step')
        session=ask['session']
        folder=path_of(session)
        with exclusive(folder) as fd:
            readback=latest(folder,p,session,fd)
            need(readback['seq']==9 and tag(readback)==ask['tip'],'missing witness')
        q=request(p,session,ask['ticket'],ask['challenge'])
        seen=compare(folder,p,session,q)
        other=compare(folder,p,session,request(p,session,ask['other'],ask['challenge']))
        need(seen['status']=='already' and other['status']=='conflict' and
             seen['tip']==other['tip']==ask['tip'],'no second write')
        erase_private(folder,p,session,ask['tip'])
        result=dict(step=2,scope=tag(p),query=tag(ask),answer=seen,alternate=other,
                    initial_tip=tag(readback),temporary_directory_removed=True)
    print('RESULT',raw(result).decode(),flush=True)
