"""Two explicitly assigned lexical fields sharing a seven-channel clock."""
from pathlib import Path
import unicodedata,json,re
import numpy as np
HERE=Path(__file__).resolve().parent
ROLES=('alarm','calendar','weather','query','set','remove','other')
OBJECTS=('alarm','calendar','weather')
LABELS=tuple(a+'_'+b for a in OBJECTS[:2] for b in ROLES[3:6])+('weather_query',)
# Score 16 is direct evidence, 12 a cue with more than one usual sense.
# 7 requires a second constraint or can only influence an already supported decision.
EN=(
 {16:'alarm|alarms|wake me|wake us|wake up call|wakeup|alarm clock',12:'get me up|wake up|snooze|ring at'},
 {16:'calendar|calendars|appointment|appointments|meeting|meetings|agenda|remind|reminder|reminders|event on|my schedule|my plans|my events|my diary|conference call',
  12:'scheduled|itinerary|i have planned|am i free|am i busy|plans for|do i have anything|meet with|schedule a|schedule an|busy today|busy tomorrow|reschedule|pencil in',
  7:'event|events|date|diary|schedule|arrange|birthday|busy|planned|plans|dentist|free on'},
 {16:'weather|forecast|climate|temperature|temperatures|rain|rainy|raining|rainfall|snow|snowing|snows|snowy|windy|thunderstorm|thunderstorms|sunny|storm|storms|humidity|humid|umbrella|precipitation|overcast|cloudy|foggy|sleet|stormy|tornado|hurricane|blizzard|rains|hail|sunshine|sunrise|sunset',
  12:'cold|hot|warm|freezing|wind|cool|sun out|colder|warmer|chilly|lightning|coat|jacket|sweater|frost|showers|clouds|outdoors|how is it outside|degrees outside|nice out|sun out|raining outside|wind speed'},
 {16:'when|what|which|what time|do i have|am i|have i|is there|are there|tell me|show me|what s|how many|next appointment|next meeting|is my|check|look up|read me|list my|do we have|will my|do i|is an|are my',
  12:'show|display|read|any|upcoming|find|see|give me|confirm|how|anything|is it|list|will i|is the|whether'},
 {16:'set|add|create|remind me|schedule a|schedule an|schedule my|make an appointment|book|put on|put it|make a|make me|arrange|wake me|wake us|wake up|wakeup|change|move|reschedule|pencil in|note that|remember to|set up|turn on|mark|enter',
  12:'plan|schedule|new|i have a|i have an|i need to|i want to|can you put|alert me|enable|tomorrow at|today at|call me at|ring at|tell me to|start|update|repeat|notify me|put|i need an'},
 {16:'cancel|remove|delete|clear|turn off|shut off|switch off|disable|erase|stop|deactivate|drop|forget|take off|take out|dismiss|unschedule|do not need|don t need|get rid of|scratch|cancelled|canceling|cancelling',
  12:'silent|silence|off|mute|unset|skip|no longer'},
 {16:'thermostat|lights|light|bulb|heater|ac|air conditioning|indoor|inside|oven|fridge|email|emails|e mail|inbox|flight|flights|train|taxi|bus|traffic|restaurant|movie|movies|news|concert|concerts|song|songs|radio|playlist|grocery|shopping list|to do list|twitter|joke|recipe|alarm system|police|fire alarm|smoke alarm|timer|siren|burglar|security alarm|boil|cook|recommended|nearby events|events near|events in|events happening',
  12:'music|buy|message|send|post|stock|tv|ticket|tickets|local events|what events|sports|how to|meaning|define|what is a|what is an|clock in|exchange|train station|home temperature'})
ZH=(
 {16:'闹钟|鬧鐘|闹铃|叫醒|叫我起床|叫我起来|喊我起床|唤醒我|起床铃|闹表|闹醒|闹时钟',12:'响铃|叫我|警报器|闹响|闹铃声|起床时间|铃响'},
 {16:'日历|日曆|日程|行事历|行程|约会|预约|会议|开会|提醒|备忘|议程|安排表|计划表|日记本|日程表|见面会|会面|见客户|我的活动|我的安排|我的计划|记事本|记事簿',
  12:'有什么安排|有安排|有啥安排|什么安排|有空吗|我有空|我忙吗|约见|聚会|安排一个|安排一次|我有事|接下来的活动|我有什么事|我有哪|安排在|添加活动|取消活动|删除活动',
  7:'安排|活动|计划|有空|牙医|生日|讲座|排期|见面|有事|行事'},
 {16:'天气|天氣|气温|天气预报|温度|下雨|降雨|雨天|有雨|会雨|下雪|降雪|雪天|大雪|小雪|暴雨|小雨|阵雨|打雷|雷雨|晴天|阴天|多云|阳光|风速|刮风|湿度|带伞|雨伞|雨衣|冰雹|下冰雹|飓风|台风|暴风|龙卷风|雾霾|日出|日落|降水|气候|晴朗|刮大风|雾天|下不下雨',
  12:'冷吗|热吗|冷不冷|热不热|多少度|外套|带把伞|大衣|凉快|结冰|起雾|风大|有风|大风|闪电|变冷|暖和|寒冷|冷天|晴|潮湿|雨量|下不下雪|雨吗'},
 {16:'什么|哪天|几点|何时|哪些|多少|我有|是不是|有没有|有吗|告诉我|显示|查看|查查|查询|下一个|下一次|哪一个|看一下|看下|列出|列举|给我看|检查|读一下|念一下|有啥|是否|我今天有|我明天有|我什么时候',
  12:'吗|呢|有几个|看看|查一下|找|给我读|怎么样|怎么|会不会|有没|确认|说说|读出|我想知道|报告|打开'},
 {16:'设置|设定|添加|新增|加入|新建|创建|安排一个|安排一次|建个|设个|设一个|提醒我|叫醒|唤醒我|叫我|订个|定个|定一个|定闹|设闹|设下|做个|记住|记下|记录|记在|加到|放在|加进|加入|加上|放入|安排在|改成|改到|更改|修改|调整|开启|启动|安排会议|安排约会|帮我约',
  12:'设|定|安排|新的|我有一个|我有个|明天早上|通知我|预订|预约一个|记得|我想要|我要|帮我记|更新|推迟|建一个|新增加'},
 {16:'取消|删除|清空|清除|清理|关闭|关掉|关上|去掉|删掉|移除|撤销|解除|停掉|停止|作废|删去|禁用|停用|不用叫|不需要|不要叫|抹掉|拿掉|消除|去除|撤掉|删了|关了|别叫我|删|移走|不再提醒',
  12:'关|静音|停|去掉|不想要|不要|取消掉|跳过'},
 {16:'空调|温控|恒温器|暖气|加热|室温|室内|屋里|冰箱|烤箱|煮|做饭|烹饪|灯|邮件|邮箱|收件箱|航班|火车|列车|出租车|打车|公交|交通|路况|餐厅|电影|新闻|演唱会|音乐|歌曲|电台|歌单|播放|购物|清单|推特|笑话|菜谱|报警器|火警|烟雾|计时器|定时器|安全警报|防盗|附近的活动|当地活动|附近有什么|煮沸|门票',
  12:'消息|发送|发给|股票|电视|车票|体育|如何|解释|定义|什么意思|汇率|推荐|发帖|广播|什么是|买|比赛|美食|附近有活动'})
TOKEN=re.compile(r'[a-z]+|[0-9]+|[\u3400-\u9fff]')

def tokens(text):
    if type(text) is not str or len(text)>16384:
        raise ValueError('unsupported text')
    return TOKEN.findall(unicodedata.normalize('NFKC',text).casefold())

def compile_field(table):
    out={}
    for i,channel in enumerate(table):
        for rank,items in channel.items():
            for item in items.split('|'):
                key=' '.join(tokens(item))
                if not 1<=len(key.split())<=10 or not 0<rank<=16:
                    raise ValueError('invalid key')
                row=out.setdefault(key,[0]*7)
                row[i]=max(row[i],rank)
    return out

def program():
    return {'roles':list(ROLES),'tasks':list(LABELS),'lex':{'en':compile_field(EN),'zh':compile_field(ZH)},
            'minimum_object':12,'outside':16,'veto':12,'action_gain':[1,1,1.15],
            'implicit':[1,0,0],'minimum_action':7}

def load():
    p=json.loads((HERE/'WEIGHTS.json').read_bytes())
    if p!=program():
        raise ValueError('unexpected editable cells')
    return p

def encode(text,p,scope='joint'):
    w=tokens(text)
    if len(w)>512 or scope not in ('joint','en','zh'):
        raise ValueError('unsupported request')
    x=np.zeros((max(len(w),1),7))
    for i in range(len(w)):
        for j in range(max(0,i-9),i+1):
            key=' '.join(w[j:i+1])
            for name,field in p['lex'].items():
                if scope in ('joint',name) and key in field:
                    x[i]=np.maximum(x[i],field[key])
    return x

if __name__=='__main__':
    print(json.dumps(program(),separators=(',',':'),sort_keys=True,ensure_ascii=False))
