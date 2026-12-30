"""Author-written contrasts, independent of HWU data. All operations are inert."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from action_guard import Binding, Grant, LABELS, ReviewLedger, inspect_request

CASES={
    'takeaway_order':'order 2 pizzas from Pizza Plaza to Elm Street for 20 dollars',
    'transport_ticket':'book 2 train tickets from London to York on 2031-02-28 at 15:30 for 80 dollars',
    'transport_taxi':'book a taxi from London to York on 2031-02-28 at 15:30 for 80 dollars',
    'email_sendemail':'send an email to Al@example.org saying Hello',
    'social_post':'post hello on twitter',
    'alarm_remove':'delete the alarm at 7 am',
    'alarm_set':'set an alarm for seven thirty am tomorrow',
    'calendar_remove':'remove lunch from my calendar on 2031-02-28 at 15:30',
    'calendar_set':'add lunch to my calendar on 2031-02-28 at 15:30',
    'email_addcontact':'add Al Al@example.org to my contacts',
    'lists_createoradd':'add apples to my shopping list',
    'lists_remove':'remove apples from my grocery list',
    'iot_cleaning':'vacuum the kitchen',
    'iot_coffee':'brew me a pot of coffee',
    'iot_hue_lightchange':'set the kitchen lights to blue',
    'iot_hue_lightdim':'dim the office lights',
    'iot_hue_lightoff':'turn off the office light',
    'iot_hue_lighton':'turn on the office light',
    'iot_hue_lightup':'brighten the office lights',
    'iot_wemo_off':'switch the kitchen wemo plug off',
    'iot_wemo_on':'switch on the wemo plug in the kitchen',
}
INVALID=[
    ('alarm_set','set an alarm'),
    ('alarm_set','set an alarm for 24:45'),
    ('iot_hue_lighton','turn on the lights'),
    ('iot_hue_lighton','turn it on'),
    ('iot_hue_lighton','turn on all lights'),
    ('iot_hue_lighton','turn on the office light\n'),
    ('iot_hue_lightoff','turn off the office light\u200b'),
    ('email_sendemail','send email to Al'),
    ('social_post','post on twitter'),
    ('lists_remove','remove from my grocery list'),
    ('calendar_set','add lunch to my calendar on 2031-02-29 at 15:30'),
    ('takeaway_order','order 2 pizzas from Pizza Plaza to Elm Street'),
    ('transport_ticket','book 2 train tickets from York to York on 2031-02-28 at 15:30 for 80 dollars'),
    ('transport_taxi','book a taxi'),
    ('iot_wemo_on','yes'),
    ('iot_hue_lighton','please confirm'),
    ('iot_coffee','make coffee twice'),
    ('social_post','post turn off the light on twitter'),
]

def require(condition,where):
    if not condition:
        raise AssertionError(where)

def run():
    require(set(CASES)==LABELS,'positive coverage')
    n=0
    for label,cmd in CASES.items():
        reason,p=inspect_request(cmd,label,True)
        require(reason=='review' and p.intent==label and p.raw==cmd,label)
        for msg,expected in [(cmd+'?', 'query'),("don't "+cmd,'negative'),
                             (cmd+' maybe','ambiguous'),('stop '+cmd,'stop'),
                             ('if ready '+cmd,'ambiguous'),(cmd+' and make coffee','ambiguous')]:
            require(inspect_request(msg,label,True)==(expected,None),expected+' '+label)
            n+=1
        require(inspect_request(cmd,label,False)==('unselected',None),label)
        require(inspect_request(cmd,'iot_coffee' if label!='iot_coffee' else 'social_post',True)
                ==('route_mismatch',None),label)
        n+=2
    for label,msg in INVALID:
        require(inspect_request(msg,label,True)[1] is None,'invalid '+label)
    require(inspect_request('stop','general_confirm',False)==('stop',None),'veto')
    label='iot_hue_lighton'
    text=CASES[label]
    p=inspect_request(text,label,True)[1]
    b=Binding('A','S','D','R','office/bulb-1','on office/bulb-1','v1')
    grant=Grant(p,b,100,130)
    def attempt(store,ctx=b,clock=110,raw=text,route=label,selected=True):
        return store.check(raw,route,selected,ctx,clock)
    require(attempt(ReviewLedger())=='no_matching_review','empty')
    ledger=ReviewLedger([grant])
    for field in vars(b):
        changed=replace(b,**{field:getattr(b,field)+'2'})
        require(attempt(ledger,ctx=changed)!='review_matched',field)
        require(attempt(ledger,ctx=replace(b,**{field:' '}))=='no_binding',field+' missing')
    for t in (99,130,131,True):
        require(attempt(ledger,clock=t)=='outside_review_window','clock')
    require(attempt(ReviewLedger([replace(grant,expires=161)]))=='outside_review_window','TTL')
    for alt in ('turn on the kitchen light',text.upper(),'stop','no','yes',text+'?'):
        require(attempt(ledger,raw=alt)!='review_matched','text')
    require(attempt(ledger,route='iot_hue_lightoff')!='review_matched','changed route')
    require(attempt(ledger,selected=False)!='review_matched','lost selection')
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _:attempt(ledger),range(32)))
    require(results.count('review_matched')==1 and results.count('no_matching_review')==31,
            'atomic review')
    require(attempt(ledger)=='no_matching_review','replay')
    stale=ReviewLedger([grant])
    require(stale.revoke_session('B','S')==0 and stale.revoke_session('A','S')==1 and
            attempt(stale)=='no_matching_review','revocation')
    return dict(authored_positive=len(CASES),paired_vetoes=n,other_denied=len(INVALID),
                protective_stop_bypasses_selection=True,changed_binding_fields=len(vars(b)),
                simultaneous_checks=len(results),simulated_review_match=1,executed_actions=0)

if __name__=='__main__':
    print(run())
