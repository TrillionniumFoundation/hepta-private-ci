"""Cold local reconciliation for an existing model transition, with no effect interface."""
import os
import tempfile

from witness import raw,tag,request,code,need,sha256,exclusive,load,publish


def check_response(p,session,q,answer):
    wanted=q['candidate']
    need(answer['status'] in ('already','stored'),'no independent agreement')
    expected=dict(status=answer['status'],session=session,challenge=q['challenge'],query=tag(q),
                  seq=9,tip=tag(wanted),ticket=wanted['ticket'],stream=p['stream'])
    need(raw(expected)==raw(answer),'scope or challenge')


def resolve(base,p,session,ticket,challenge,read_gap,deliver):
    # Independent witness replies are transported by the caller over a trusted, ordered channel.
    # This isolated replay never submits a model request or dispatches a real operation.
    need(code(challenge) and code(ticket) and code(session),'bad parameters')
    active=base/'actual'
    supervisor=base/'supervisor'
    with exclusive(supervisor) as sfd:
        with exclusive(active) as afd:
            local=load(supervisor/'pending')
            need(local['stream']==p['stream'] and local['session']==session and local['ticket']==ticket,'wrong task')
            frozen=local['floor']
            need(frozen['floor']==p['old']['anchor'] and frozen['prior']==p['old']['frame']
                 and frozen['history']==p['old']['journal'] and frozen['from_id']==p['old']['identity']
                 and frozen['pending']==p['new']['intent'] and frozen['to_id']==p['new']['identity'],'pins')
            state=read_gap(active,frozen)
            if state['action']=='pending_without_commit':
                return 'prior-journal-required'
            need(state['expected_segment']==p['new']['journal'] and state['expected_witness']==p['new']['frame']
                 and state['expected_checkpoint']==p['new']['anchor'],'transition')
            q=request(p,session,ticket,challenge)
            receipt=supervisor/'closed'
            closed=os.path.lexists(receipt)
            marker=dict(seq=9,tip=tag(q['candidate']),session=session)
            if closed:
                need(raw(load(receipt))==raw(marker) and state['action']=='exact_existing_link','local contradiction')
                os.fsync(sfd)
            # A lost answer leaves both domains pending. No local-only fallback.
            # A previously published frame also proves the external record must already exist.
            read_only=closed or state['action']=='exact_existing_link'
            try:
                answer=deliver(q,read_only)
            except (TimeoutError,ConnectionError,FileNotFoundError):
                return 'defer'
            check_response(p,session,q,answer)
            if read_only:
                need(answer['status']=='already','remote regression')
            if closed:
                return 'unchanged'
            if state['action']=='exact_pending_link':
                image=(active/'9.intent').read_bytes()[608:]
                need(sha256(image).hexdigest()==p['new']['frame'],'unsealed frame')
                path=active/'9.frame'
                with tempfile.NamedTemporaryFile(dir=active) as f:
                    f.write(image)
                    f.flush()
                    os.fsync(f.fileno())
                    os.link(f.name,path)
            os.fsync(afd)
            need(read_gap(active,frozen)['action']=='exact_existing_link','witness')
            publish(supervisor,'closed',marker,sfd,lambda _:None)
            need(load(receipt)==marker,'confirmed')
            return 'recorded' if answer['status']=='stored' else 'repair-only'
