"""Invented places and separate literal UTC witnesses. Only local preview is in scope."""
from calendar_core import canonical,check,event


def sample(site,seq,local1,local2,utc1,utc2,duration,off1=None,off2=None,op='preview'):
    uid='preview-%02d'%site
    places={1:('雨杉舟，蓝厅 / Blue, Hall; A\\B','Asia/Shanghai'),
            2:('Orchid Slate Annex','America/New_York'),3:('Brass Nest Early','America/New_York'),
            4:('Brass Nest Late','America/New_York'),5:('Reef Paper','Australia/Lord_Howe'),
            6:('Snow Reel 9','Asia/Kathmandu'),7:('Tide Porcelain','America/New_York'),
            8:('Reef Paper Late','Australia/Lord_Howe')}
    venue,zone=places[site]
    code='LAB-%03d'%site
    row=dict(uid=uid,sequence=seq,op=op,place_id=code,venue=venue,zone=zone,
             local_start=local1,local_end=local2,start_offset=off1,end_offset=off2)
    permit=dict(uid=uid,sequence=seq,op=op,place_id=code,venue=venue,zone=zone,
                utc_start=utc1,utc_end=utc2,scope='private_calendar_preview')
    return row,permit,duration


def samples():
    x=('2028-02-29 23:55','2028-03-01 00:35','20280229T155500Z','20280229T163500Z',40)
    return {
       'leap':sample(1,0,'2028-02-29 23:40','2028-03-01 00:25','20280229T154000Z','20280229T162500Z',45),
       'revision':sample(1,1,*x),
       'withdraw':sample(1,2,*x,op='withdraw'),
       'collision':sample(1,1,'2028-02-29 23:50','2028-03-01 00:45','20280229T155000Z','20280229T164500Z',55),
       'spring_stay':sample(2,0,'2027-03-13 15:00','2027-03-15 11:00','20270313T200000Z','20270315T150000Z',2580),
       'fall_early':sample(3,0,'2027-11-07 01:30','2027-11-07 02:30','20271107T053000Z','20271107T073000Z',120,-240),
       'fall_late':sample(4,0,'2027-11-07 01:30','2027-11-07 02:30','20271107T063000Z','20271107T073000Z',60,-300),
       'half_hour':sample(5,0,'2027-04-04 01:45','2027-04-04 02:15','20270403T144500Z','20270403T154500Z',60,660),
       'new_year':sample(6,0,'2028-01-01 00:20','2028-01-01 01:20','20271231T183500Z','20271231T193500Z',60),
       'fall_stay':sample(7,0,'2027-11-06 15:00','2027-11-07 11:00','20271106T190000Z','20271107T160000Z',1260),
       'half_late':sample(8,0,'2027-04-04 01:45','2027-04-04 02:15','20270403T151500Z','20270403T154500Z',30,630)}


def bad_proposals():
    cases={
      'missing_year':('leap',{'local_start':'02-29 23:40'}),
      'missing_zone':('leap',{'zone':None}),
      'abbreviation':('fall_early',{'zone':'EST'}),
      'unknown_zone':('leap',{'zone':'Asia/NoSuchTown'}),
      'missing_id':('leap',{'place_id':None}),
      'missing_name':('leap',{'venue':''}),
      'missing_end':('leap',{'local_end':None}),
      'before':('leap',{'local_end':'2028-02-29 00:25'}),
      'zero_duration':('leap',{'local_end':'2028-02-29 23:40'}),
      'invalid_leap_day':('leap',{'local_start':'2027-02-29 23:40'}),
      'hour_gap':('spring_stay',{'local_start':'2027-03-14 02:15'}),
      'hour_end_gap':('spring_stay',{'local_end':'2027-03-14 02:15'}),
      'hour_fold':('fall_early',{'start_offset':None}),
      'hour_end_fold':('fall_stay',{'local_end':'2027-11-07 01:30'}),
      'wrong_offset':('fall_early',{'start_offset':-360}),
      'half_hour_gap':('half_hour',{'local_start':'2027-10-03 02:15','start_offset':None}),
      'half_hour_fold':('half_hour',{'start_offset':None}),
      'boolean_offset':('fall_early',{'start_offset':True}),
      'unbound_venue':('leap',{'venue':'Other paper lodge'}),
      'wrong_place':('leap',{'place_id':'LAB-999'}),
      'header_break':('leap',{'venue':'Place\r\nATTENDEE:none'}),
      'extra_control':('leap',{'method':'REQUEST'}),
      'unapproved_revision':('leap',{'sequence':1}),
      'implicit_withdrawal':('leap',{'op':'withdraw'}),
      'missing_approval':('leap',{}),
      'wrong_scope':('leap',{})}
    results={}
    for name,(source,updates) in cases.items():
        row,ticket,_=samples()[source]
        row.update(updates)
        if name=='missing_approval':
            ticket=None
        if name=='wrong_scope':
            ticket['scope']='draft_only'
        try:
            event(row,ticket)
        except ValueError as e:
            results[name]='invalid calendar date' if name=='invalid_leap_day' else str(e)
        else:
            raise ValueError('unexpectedly admitted '+name)
    for k in ('hour_gap','hour_end_gap','half_hour_gap'):
        check(results[k]=='nonexistent local time','gap misclassified')
    for k in ('hour_fold','hour_end_fold','half_hour_fold'):
        check(results[k]=='ambiguous local time','fold misclassified')
    return results


class LocalHistory:
    """Single event revision chain. No calendar store, subscriptions, or OS service calls."""
    def __init__(self):
        self.state={}

    def apply(self,item):
        uid=item['uid']
        old=self.state.get(uid)
        if old is None:
            if item['sequence']!=0 or item['status']=='CANCELLED':
                return 'missing_original'
            status='new'
        elif item['sequence']<old['sequence']:
            return 'stale'
        elif item['sequence']==old['sequence']:
            return 'duplicate' if canonical(item)==canonical(old) else 'conflict'
        elif old['status']=='CANCELLED':
            return 'tombstone'
        elif item['sequence']!=old['sequence']+1:
            return 'sequence_gap'
        elif item['place_id']!=old['place_id'] or item['zone']!=old['zone']:
            return 'unbound_change'
        elif item['status']=='CANCELLED':
            if any(item[k]!=old[k] for k in ('start','end','venue')):
                return 'wrong_withdrawal'
            status='withdrawn'
        else:
            status='revised'
        self.state[uid]=item
        return status


def lifecycle(records):
    h=LocalHistory()
    ordered=[('withdraw','missing_original'),('leap','new'),('leap','duplicate'),('withdraw','sequence_gap'),
             ('revision','revised'),('collision','conflict'),('leap','stale'),
             ('revision','duplicate'),('withdraw','withdrawn'),('withdraw','duplicate'),('revision','stale')]
    out=[]
    for key,want in ordered:
        value=h.apply(records[key])
        check(value==want,'lifecycle '+key)
        out.append(value)
    check(h.apply(dict(records['revision'],sequence=3))=='tombstone','resurrection')
    check(len(h.state)==1 and h.state['preview-01']['status']=='CANCELLED','tombstone')
    return out+['tombstone']
