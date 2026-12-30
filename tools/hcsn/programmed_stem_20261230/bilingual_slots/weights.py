"""Manually specified bilingual object, action and veto weights. Standard library only."""
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TASKS = ('alarm_query','alarm_set','alarm_remove','calendar_query','calendar_set','calendar_remove')
LEX = {
    'alarm':{
        16:'alarm|alarms|alarm clock|wake me|wake us|wake up call|闹钟|闹铃|叫醒|叫我起床|喊我起床|唤醒',
        12:'get me up|wake-up|响铃',
    },
    'calendar':{
        16:'calendar|calendars|event|events|appointment|appointments|meeting|meetings|日历|日程|行程|会议|例会|讨论会|活动|约会|预约',
        12:'agenda|agenda item|schedule a|schedule an|安排一个|安排一场',
    },
    'query':{
        16:'show|list|check|display|view|find|get|what|when|which|do i have|is there|are there|tell me|查看|查询|查一下|查查|显示|列出|看看|有什么|有没有|哪些|几点|什么时候|告诉我',
        12:'showing|read out|看下|看一下|有无',
    },
    'set':{
        16:'set|create|add|schedule|book|put|make|wake me|wake us|get me up|设置|设定|设个|设一|设为|定个|定一|添加|新增|创建|新建|安排|叫醒|叫我起床|喊我起床|唤醒|订个|预约一个',
        12:'plan|organize|开启|打开|设闹钟|定闹钟|设下|设|定闹铃|定明天|定今天',
    },
    'remove':{
        16:'remove|delete|cancel|clear|turn off|disable|drop|取消|删除|移除|关闭|关掉|撤销|清除|删掉|清空',
    },
    'other':{
        16:'weather|forecast|music|send|email|message|invite|invites|call someone|transfer|pay|purchase|sync|share|upload|download|天气|气温|音乐|发给|发送|邀请|短信|电话|转账|支付|同步|共享|上传|下载',
    },
    'negation':{
        16:"not|don't|don’t|never|do not|cannot|can't|can't you|except|unless|if|provided that|instead of|without|不要|别|不许|禁止|不能|不想|不用|不需要|如果|若是|除了|除外|除非|并非|不设置|不删除",
    },
    'repeat':{
        16:'every|daily|weekly|monthly|weekdays only|yearly|annually|recurring|repeat|weekdays|weekends|each|snooze|每天|天天|每周|每个|每月|每年|每日|每星期|重复|工作日|周末|贪睡',
    },
    'alternative':{
        16:'or|either|或者|还是|或是|抑或|或|任选|二选一',
    },
    'bulk':{
        16:'all|everything|both|entire|every|所有|全部|全都|全删|清空|一切',
    },
    'uncertain':{
        16:'around|about|later|earlier|before|after|roughly|all day|until further notice|maybe|between|move|reschedule|change|postpone|delay|edit|全天|整天|大概|大约|左右|晚一点|稍后|之前|以后|之后|提前|推迟|改到|改为|修改|改期',
    },
}


def compiled():
    labels = list(LEX)
    rows = {}
    for i,(label,levels) in enumerate(LEX.items()):
        for w,group in levels.items():
            for phrase in group.split('|'):
                rows.setdefault(phrase,[0]*len(labels))[i] = w
    return dict(schema='hepta.offline.bilingual.temporal.v1',tasks=TASKS,labels=labels,
                rows=rows,threshold=10,field_weights=dict(iso=16,relative=15,word_date=14,
                clock=15,delay=15,duration=15,quoted=16,framed=12,identifier=16,zone=16))


def canonical():
    return json.dumps(compiled(),sort_keys=True,indent=1,ensure_ascii=False)+'\n'


class Rules:
    def __init__(self,edits=None,field_edits=None):
        raw = (HERE/'WEIGHTS.json').read_text(encoding='utf-8')
        if raw!=canonical():
            raise ValueError('unexpected weights')
        m = json.loads(raw)
        self.threshold = m['threshold']
        self.fields = m['field_weights']
        if field_edits is not None:
            if type(field_edits) is not dict or any(field not in self.fields or type(v) is not int or
                    not 0<=v<=16 for field,v in field_edits.items()):
                raise ValueError('invalid field edit')
            self.fields.update(field_edits)
        changes = {} if edits is None else edits
        if type(changes) is not dict:
            raise ValueError('expected local edit mapping')
        for address,w in changes.items():
            if (type(address) is not tuple or len(address)!=2 or address[0] not in m['rows']
                    or address[1] not in m['labels'] or type(w) is not int or not 0<=w<=16):
                raise ValueError('bad phrase edit')
            m['rows'][address[0]][m['labels'].index(address[1])] = w
        self.labels = tuple(m['labels'])
        self.patterns = []
        for key,row in m['rows'].items():
            item = re.escape(key).replace(r'\ ',r'\s+')
            if key.isascii() or '’' in key:
                item = r"(?<![a-z0-9])"+item+r"(?![a-z0-9])"
            self.patterns.append((re.compile(item,re.I),tuple(row)))

    def read(self,text):
        # Multiword lexical cues share masks with their constituent subphrases.
        scores = [0]*len(self.labels)
        for pattern,row in self.patterns:
            if pattern.search(text):
                scores = [max(a,b) for a,b in zip(scores,row)]
        return dict(zip(self.labels,scores))


if __name__=='__main__':
    print(canonical(),end='')
