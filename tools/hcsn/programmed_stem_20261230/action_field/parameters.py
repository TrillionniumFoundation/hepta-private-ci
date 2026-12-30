"""Direct linguistic assignments. No examples, observations or per-locale branches."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import json

HERE=Path(__file__).resolve().parent
VERSION="hepta.intent.action.field.v1"
ARMS=("clock","static","transformer","no_theta")
# Common script conversions only. Unlisted characters remain distinct.
TRADITIONAL="""
鬧闹 鐘钟 鈴铃 響响 間间 時时 點点 後后 啟启 動动 關关 開开 設设 調调 個个
喚唤 過过 記记 儲储 寫写 曆历 歷历 會会 議议 約约 預预 劃划 計计 畫画 見见 備备
學学 號号 週周 與与 線线 組组 終终 辦办 趕赶 們们 將将 當当 這这 還还 來来 兩两
隻只 著着 聽听 問问 說说 嗎吗 麼么 誰谁 幾几 無无 項项 應应 該该 資资 裡里 裏里 實实
訂订 單单 刪删 檢检 證证 確确 認认 讀读 報报 顯显 請请 幫帮 別别 換换 給给 為为 選选
讓让 變变 順顺 簡简 發发 傳传 費费 買买 賣卖 電电 郵邮 訊讯 網网 樂乐 運运 鐵铁 車车
機机 飛飞 導导 廳厅 場场 氣气 風风 雲云 陰阴 陽阳 颱台 溫温 濕湿 熱热 涼凉 嚴严 陣阵 傘伞
霧雾 閃闪 颳刮 凍冻 帶带 環环 堅坚 緊紧 張张 連连 續续 聖圣 慶庆 節节 體体 轉转 達达
談谈 職职 聯联 繫系 視视 錄录 歡欢 訴诉 種种 夠够 寧宁 內内 語语 雜杂
"""

# Feature groups describe typed relations. Each term is a short morphological or lexical unit.
GROUPS={
 "definition":"invent|invented|inventor|founded|founder|discovered|history|historical|etymology|origin|dictionary|meaning|definition|how many times|total number|发明|起源|含义|字典|百科|由来|创始|成立|创建者|是谁|叫什么|几种|一共",
 "public_site":"in town|city|area|near me|nearby|recommended|free events|festival|exhibition|happening|in the region|around here|town|附近|本地|当地|周边|地区|城里|举办|举行|哪个区",
 "commitment_query":"what am i|what are we|what have i|what have we|when am i|when are we|anything scheduled|anything planned|what s next|what comes next|doing today|doing tomorrow|am i doing|my day|my week|coming up|我有什么|我还有|我要做|我要干|我该做|我要忙|我有事|我要去|要做什么|有什么事|有哪些事|有何安排|要干什么|有什么要|有啥事|我有啥|我忙|我空闲|我空吗",
 "meal_activity":"meal|meals|lunch|dinner|supper|brunch|breakfast|午餐|午饭|晚餐|晚饭|早餐|早饭",
 "cook_task":"make|making|cook|cooking|prepare|order|serve|take out|做|煮|点餐|外卖|准备|制作",
 "planner":"calendar|agenda|meeting|appointment|reminder|diary|itinerary|schedule|planner|日历|行事历|日程|日程表|行程|预约|约会|会议|行程表",
 "list_object":"to do|todo|checklist|shopping|groceries|list of|my list|list item|on the list|from the list|notebook|notepad|memorandum|task list|待办|代办|待做|要办|事项列表|任务|备忘录|记事本|记事簿|便笺|便签|项目|购物|愿望单|清单|列表",
 "list_word":"list|lists|checklist|listings|条目|事项清单|备忘录",
 "owned":"my|our|i have|we have|i had|ours|mine|我的|我有|我今天有|明天我有|我这周有|我安排|我们的|安排的|计划的|定好的|我自己|我要参加|已安排",
 "commitment":"attend|participate|join|meeting|scheduled|invite|invited|calendar|remind|add|book|set|cancel|参加|要去|加入|通知|记录|提醒|设置|设定|新建|创建|改到|添加|记下|记住|安排在|参加的|见面|约好|约了|预定|约会",
 "public_context":"free events|city|this area|area|going on|happening|around|recommend|entertainment|festival|near|happenings|exhibition|showtimes|有哪些|有啥|举行|哪里有|哪儿有|本市|地区|城市|城里|本地|周边|各地|全国|世界|节日|发生",
 "companion":"with|our|family|friends|together|一起|和我|和他|和她|跟我|共进|约|聚会|家人|朋友",
 "commerce":"takeaway|takeout|order|deliver|delivery|restaurant|restaurant s|make dinner|make lunch|bake|recipe|recipes|purchase|shopping|menu|food|catering|recipes|外卖|点菜|点餐|订餐|餐馆|餐厅|饭店|送餐|送达|送到|订单|食谱|做饭|怎么做|怎么煮|套餐|菜单|饮料|联系人|电子邮件",
 "fact_scope":"who is|what is a|what is an|difference|what does|how many times|how old|which country|world record|last year|ever recorded|怎么回事|有多少次|是多少次|去年|曾经|世界上|国际|哪一年|多大了|由谁|有多高|有多长|哪个国家|历史上|定义|有关|最新|总共|几次",
 "hazard":"hurricane|tornado|hurricanes|tornados|sunrise|sunset|climate|storm surge|台风|飓风|龙卷风|日出|日落|气候|风暴潮",
 "forecast_context":"will it|will there|going to|tomorrow|forecast|expected|likely|chances|会不会|可能|明天|后天|预计|会有|会来|几率|概率|预警|预测|预报",
 "duration":"hours|minutes|seconds|second|minute|hour|秒钟|分钟|小时|多长时间|多久",
 "first_person_request":"help me|can you|please|will you|please set|帮我|给我|替我|请为我|麻烦|可以帮",
 "status_done":"have i|is set|did i|am i|what time|already|几点|什么时候|有没有|了吗|是否|置的|设定的|已经|定了|设了",
 "alarm":"alarm|alarms|wakeup|wake up|wake me|wake us|snooze|闹钟|闹铃|叫醒|唤醒|响铃|闹表|起床铃",
 "wake":"wake me|wake us|get me up|get us up|get up|wake up|awaken|wakeup|叫醒|唤醒|喊醒|起床|闹醒",
 "alarm_set":"wake me|wake us|get me up|get us up|call me at|叫醒|喊醒|唤醒|叫我|喊我|设闹|调闹",
 "appointment":"calendar|appointment|appointments|meeting|meetings|agenda|meetup|reminders|reminder|remind|schedule|schedules|conference|diary|planner|日历|行事历|日程|行程|预约|约会|会议|开会|会面|议程|安排表|提醒|备忘|计划表|日记本|记事本",
 "remind":"remind|reminder|reminders|notification|notifications|notify|alert me|alert us|提醒|通知|提示|备忘",
 "entry":"event|appointment|事项|事件|行事|日程|行程|约见|会晤|见面会|日历|行事历|邀约",
 "plans":"plans|scheduled|planned|arrangements|arranged|commitments|itinerary|计划|安排|排程|排期|有事|有约|有空|有时间",
 "activity":"events|activities|activity|occasions|活动|聚会|聚餐|事宜|事项|派对",
 "personal":"my|me|mine|our|ours|i|we|have|myself|ourselves|自己的|我的|我有|我今天|我明天|我下|我这|我周|我星期|我要|我有空|我需要|我得|我能|我们",
 "occasion":"birthday|birthdays|anniversary|anniversaries|wedding|graduation|lunch|dinner|brunch|dentist|doctor s|doctors|生日|纪念日|婚礼|毕业典礼|午餐|午饭|晚餐|晚饭|牙医|复诊|体检|婚宴",
 "invite":"invite|invites|invitees|inviting|rsvp|邀请|请柬|请帖|邀约|邀人",
 "first_person_event":"i have|we have|i need|we need|meet with|i must|i plan|i am going|i m going|my next|my last|my upcoming|我有个|我有一个|我要去|我将|我需要|我得|我打算|跟我|和我|见面|面谈|有个会|见客户|约了",
 "when":"today|tonight|tomorrow|morning|afternoon|evening|noon|midnight|yesterday|sunday|monday|tuesday|wednesday|thursday|friday|saturday|january|february|march|april|june|july|august|september|october|november|december|pm|p m|a m|o clock|week|month|weekend|before|after|hour|minutes|next day|next week|今早|今天|明早|明天|明晚|今晚|后天|昨天|这周|本周|下周|周一|周二|周三|周四|周五|周六|周日|周末|星期|礼拜|这个月|下个月|上午|早上|清晨|下午|傍晚|晚上|中午|半夜|凌晨|点钟|小时|分钟|之前|之后|提前",
 "specific_time":"at noon|at midnight|p m|a m|o clock|pm|early morning|before|in advance|minutes|hour|hours|点半|分钟|提前|之前|之后|小时|点钟",
 "reference":"this event|that event|the event|the events|next event|next events|upcoming events|scheduled events|first event|last event|all events|my events|my activity|my activities|the meeting|the appointment|这个|这件|该项|那个|下个|下一次|接下来|全天|所有|已有|全部|既定|安排的",
 "outings":"nearby|around here|near me|near us|events around|happening|going on|popular|local|recommend|weekend events|in town|tickets|showtimes|theater|festival|附近|当地|周围|身边|推荐|有什么好|举行|周边|一带|正在发生|好玩|热门|票价|地方活动|本地",
 "where":"outside|outdoors|outdoor|indoors|there today|外面|外头|室外|户外",
 "wear":"wear|wearing|dress for|sunglasses|raincoat|jacket|scarf|sweater|coat|shorts|boots|穿|衣服|大衣|外套|短袖|长袖|毛衣|围巾|太阳镜|墨镜|雨鞋|雨靴|防晒霜|雨衣",
 "weather":"forecast|forecasts|forecasted|weather|downpour|showers|drizzle|drizzling|snowfall|heatwave|thunder|sunny|sunlight|sunshine|daylight|windchill|icy|fog|foggy|mist|windy|gusts|umbrella|umbrellas|freezing|预报|气象|天气|晴朗|晴天|下雨|雨势|雨量|雨雪|降雨|降温|雨吗|大雨|会下|雪吗|雷声|打雷|雷电|下雪|降雪|伞|多云|有雾|下雾|刮风|风力|风向|零下|积雪|严寒|酷热|高温|低温|云量",
 "mild":"hot|cold|warm|cool|warmer|colder|cooler|snow|sun|storm|storms|tornado|hurricane|heat|lightning|shade|ice|frost|climate|temperature|sunrise|sunset|冷热|多冷|多热|冷啊|热啊|多暖|会冷|会热|转凉|凉不凉|冷不冷|热不热|凉快|热吗|冷吗|热不|冷不|温度|日出|日落|台风|飓风|龙卷风|气候|太阳|下雪",
 "weather_query":"how cold|how hot|how warm|how cool|how windy|will it|will there|is it|is there|do i need|should i|will i|going to|degrees|tomorrow|feels like|expected|有多|几度|多少度|需要|要不要|带上|适合|会不会|气温|外面|外头|会下|会有|怎么样|如何|冷吗|热吗|天气|穿什么",
 "strong_query":"when|what|which|where|who|whose|how many|show|display|list my|tell me|check|confirm|find out|read my|read me|look up|do i|do we|is there|are there|did i|did you|have i|have you|have we|am i|is my|are my|will my|is an|什么|哪|几时|几点|多少|何时|是否|有没有|那些|显示|查看|查询|查查|看看|给我看|检查|列出|报一下|读出|念出|念一下|我想知道|确定一下|告诉我|有啥|有没|都有|是不是|过吗|了吗|了没|好没|置了|定了|设置的|设定的|已设置|现有",
 "status":"did i|did we|did you|already|was it|have i|have you|have we|has been|what time|when is|when did|is my|are my|for when|is set|are set|set already|currently|current|已经|我设|我定|设置的|设定的|设了|定了|置了|好了没|了吗|了没|几点|何时|当前|有没有|是否|没设|几点响",
 "soft_query":"any|upcoming|next|soon|what s|coming up|anything|how|is the|什么时候|最近|吗|呢|有什么|有几个|怎么|啥|有事|我有|有时间|有空",
 "strong_set":"schedule a|schedule an|schedule my|set|add|create|make|book|record|register|remind|notify|alert|invite|save|put|reschedule|arrange|change|move|switch on|turn on|enable|insert|start|repeat|mark|block out|reserve|note down|write down|keep track|remember|设置|设定|设个|设一|设下|预设|定个|定一|定下|订个|订一|调个|定闹|建个|建立|新建|创建|新增|添加|增加|加入|加个|加一|加进|加到|加上|安排|排到|排进|排在|安排在|记录|记下|记住|记到|记入|记在|提醒我|通知我|通知一下|发个提醒|加入|邀请|延迟|推迟|提前到|调整|开启|改成|更改|启动|标记|预订|预约个|预定|预约一|帮我约|放进|放到|输入",
 "future_request":"i need|i want|we need|i must|please put|new|wake|wakeup|i have a|i have an|a reminder|a notification|let me know|alert me|notify me|give me a|before|set up|repeat|send a|请在|请于|帮我|帮忙|请把|我想要|我要|我有一个|有一个|我需要|我将|新的|一个提醒|个通知|提前|之前|给我一个|发给我|记得|叫我|打开",
 "request_remove":"cancel|remove|delete|clear|erase|turn off|switch off|shut off|stop|disable|unset|dismiss|discard|forget|skip|silence|deactivate|take off|do not need|don t need|no longer|don t wake|注销|删除|撤除|清除|清掉|消掉|移除|取消|清空|关掉|关闭|关了|关上|关闹|关一下|删|停用|停止|去掉|抹去|解除|撤销|删去|作废|撤掉|移走|不需要|不要叫|不用叫|别叫|不用提醒|不要提醒|别提醒",
 "negate":"do not|don t|never|no longer|not to|不要|请勿|别|不用|不能|不许|禁止|无需",
 "veto":"how to|what does|what is a|what is an|define|definition|meaning|trivia|difference|history|historical|how often|tell me more|more about|happened|hear about|yesterday s news|social|media|tweet|tweeted|twitter|facebook|message|post|mail|inbox|lists|shopping|groceries|coffee|pizza|cook|sports|music|volume|sound|noise|song|taxi|uber|train|restaurant|stock|什么叫|意思|解释|区别|历史|告诉我更|更多|消息|社交|信息|媒体|发布|微博|短信|邮箱|列表|清单|购物|播放|声音|音量|优步|打车|的士|咖啡|煮|披萨|比萨|新闻|比赛|球赛|票价|票务|烟雾|防盗",
 "past":"had|happened|was held|were held|attended|was at|went to|finished|yesterday|开过|参加了|开了会|过得|发生了|昨天|结束了|开完|举行过|曾经",
 "external_alarm":"security|burglar|fire alarm|smoke|siren|timer|alarm system|警报|安防|防盗|烟雾|计时器|定时器|火警",
}

def parameters():
    convert=dict(tuple(pair) for pair in TRADITIONAL.split())
    return dict(version=VERSION,convert={k:v for k,v in convert.items() if k!=v},groups=GROUPS,
           weights=dict(direct=16,ordinary=12,weak=7,background=4,query=16,
               update=16,inferred=12,remove=16,conflict=8,minimum_object=12,
               minimum_action=7,outside=16,veto=12,implicit=[1,0,0],action_gain=[1,1,1.15]),
           pins={p:sha256((HERE.parent/p).read_bytes()).hexdigest() for p in (
               "bilingual/WEIGHTS.json","bilingual/lex.py","bilingual/cell.py",
               "intent_control/transformer.py","intent_fast/fast.py","intent_fast/stream.c",
               "intent/route.py","hia_theta.py")})

def encoded():
    return (json.dumps(parameters(),ensure_ascii=False,sort_keys=True,indent=1)+"\n").encode()


@lru_cache(maxsize=1)
def load():
    raw=(HERE/"WEIGHTS.json").read_bytes()
    if raw!=encoded():
        raise ValueError("unexpected action weights or dependencies")
    return json.loads(raw)

if __name__=="__main__":
    with (HERE/"WEIGHTS.json").open("xb") as f:
        f.write(encoded())
