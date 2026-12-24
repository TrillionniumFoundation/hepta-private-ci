"""In-process public retail simulator. No writes, credential material or external systems."""
from dataclasses import dataclass
from types import SimpleNamespace
from pathlib import Path
import json
import re

from prefix import PINS,read,root,split,task_root
from ..retail import source_tools,pinned,check

READ = 'get_order_details'
CHANGE = frozenset(['cancel_pending_order','modify_pending_order_address',
                    'modify_pending_order_items','modify_pending_order_payment',
                    'return_delivered_order_items','exchange_delivered_order_items'])
LIMITS = CHANGE | {READ,'transfer_to_human_agents'}
SOURCES = ('gpt','claude','o4')
HERE = Path(__file__).parent


def changed(rows):
    return frozenset(e['arguments']['order_id'] for e in rows if e['name'] in CHANGE)


def utterances(messages,initial=False):
    user = []
    for msg in messages:
        if msg['role']=='user' and msg.get('content'):
            user.append(msg['content'])
            if initial:
                break
        if msg['role']=='assistant' and any(c['name'] in LIMITS for c in msg.get('tool_calls') or []):
            break
    else:
        user = user[:1]
    return ' '.join(user)


@dataclass(frozen=True)
class Case:
    owner: str
    target: frozenset


def load(repo):
    tools,db = source_tools(repo)
    archive = repo/'data/tau2/results/final'
    tasks,episodes,lists = [],{},[]
    for key in SOURCES:
        tasks,episodes[key] = read(archive,'retail',key)
        [file] = [n for n in PINS if n.startswith(key+'-') and '_retail_' in n]
        lists.append(json.loads(pinned(archive/file,PINS[file]))['tasks'])
    check(lists[0]==lists[1]==lists[2],"task disagreement")
    groups = {}
    for row in lists[0]:
        check(row['initial_state'] is None,"state")
        calls = row['evaluation_criteria']['actions'] or []
        check(all(r['name'] in LIMITS for r in calls if 'order_id' in r['arguments']),"type")
        target = changed(calls)
        if target:
            owners = {db.orders[k].user_id for k in target}
            check(len(owners)==1,"owner")
            uid = next(iter(owners))
            check(target.issubset(db.users[uid].orders),"roster")
            groups[task_root("retail",row['id'])] = Case(uid,target)
    fit,test = [{k:groups[k] for k in ids if k in groups} for ids in split(tasks)]
    owners = {c.owner for c in test.values()}
    seen = {c.owner for c in fit.values()}
    check((len(fit),len(test),len(owners),len(seen&owners))==(69,33,23,13),"split")
    fit = {k:c.owner for k,c in fit.items() if c.owner not in owners}
    return tools,db,episodes,fit,test


def words(s):
    return set(re.findall('[a-z0-9]+',s.lower()))


def mentioned(s,handle):
    return bool(re.search(r'(?<![a-z0-9])'+re.escape(handle.lstrip('#').lower())+r'(?![a-z0-9])',s.lower()))


@dataclass(frozen=True)
class Visible:
    mentioned: bool
    pending: bool
    delivered: bool
    title: int
    full: int
    options: int


def project(order,text):
    tokens = words(text)
    def matches(item):
        names = words(item.name)
        options = words(' '.join(item.options.values()))
        return len(names&tokens),int(bool(names) and names<=tokens),len(options&tokens)
    a,b,c = map(max,zip(*(matches(x) for x in order.items)))
    return Visible(mentioned(text,order.order_id),order.status=='pending',order.status=='delivered',a,b,c)


class Session:
    """Authorize a whole roster once. Hand the student only scores and opaque indexes."""
    def __init__(self,tools,db,owner,text,salt):
        self._owner,self._text = owner,text
        orders = db.users[owner].orders
        check(orders and len(orders)==len(set(orders)) and all(db.orders[k].user_id==owner for k in orders),
              'roster scope')
        self._handles = sorted(orders,key=lambda k:(not mentioned(text,k),root([salt,k])))
        self.mentions = tuple(mentioned(text,k) for k in self._handles)
        self._tools = tools()
        self._tools.db = SimpleNamespace(orders={k:db.orders[k] for k in orders})
        self._done = set()
        self._closed = False

    def take(self,index):
        check(type(index) is int and 0<=index<len(self.mentions) and index not in self._done
              and not self._closed,"scope")
        data = self._tools.get_order_details(order_id=self._handles[index])
        check(data.user_id==self._owner and data.order_id==self._handles[index],"binding")
        self._done.add(index)
        return project(data,self._text)

    def finish(self,selected):
        check(not self._closed and set(selected)<=self._done and
              all(type(i) is int for i in selected),"unread")
        self._closed = True
        return frozenset(self._handles[i] for i in selected),frozenset(self._handles[i] for i in self._done)

    def training_labels(self,labels):
        check(self._closed and len(self._done)==len(self.mentions) and
              labels<=set(self._handles),"training labels")
        return [k in labels for k in self._handles]
