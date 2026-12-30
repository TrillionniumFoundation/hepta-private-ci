"""A handwritten set of independent field updates; no sample text or gradients."""
from pathlib import Path
from hashlib import sha256
import sys,json,copy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.lex import compile_field,load,encode,ROLES,LABELS,tokens
from bilingual.cell import choose,ExactStream,transformer,static_scores,without_theta

# Script equivalences are spelling knowledge, held separate from semantic edits.
VARIANTS='闹鬧 钟鐘 铃鈴 设設 时時 间間 帮幫 订訂 个個 发發 议議 会會 办辦 记記 约約 预預 计計 备備 删刪 节節 关關 闭閉 为為 响響 话話 开開 么麼 后後 里裡 这這 现現 吗嗎 还還 过過 对對 读讀 让讓 实實 写寫 车車 听聽 动動 几幾 说說 应應 觉覺 变變 历曆 历歷 认認 决決 进進 从從 拨撥 复複 问問 给給 产產 显顯 态態 运運 条條 经經 内內 见見 强強 头頭 云雲 湿濕 润潤 风風 阳陽 阴陰 气氣 温溫 热熱 伞傘 带帶 转轉 雾霧 烟煙 华華 台颱 区區 阵陣 电電 结結 飓颶 龙龍 凉涼 体體 盖蓋 叶葉 号號 净淨 么麽 难難 边邊 门門 万萬 灯燈 机機 视視 飞飛 轨軌 邮郵 乐樂 饭飯 谢謝 处處 医醫 际際 汇匯 语語 别別 厨廚 当當 启啟 续續 旧舊'.split()
# Map traditional forms to their directly chosen simplified address.
CONVERT={b:a for a,b in VARIANTS if a!=b}
CHANGES={
 'alarm_words':{'alarm':{16:'叫起床|喊醒|闹铃声|把我叫起来|叫我起来|闹表|警铃|唤我|叫起我|响闹|叫我一下|叫床|定时叫醒|闹锺',12:'闹|闹醒我|叫起|叫一下|响了|起床|早起|叫早|叫醒服务|警报'}},
 'calendar_words':{'calendar':{16:'日历表|行事历|日历上|日程安排|工作日程|重要日期|事情要做|待办事项|约诊|约了|下次开会|下一场会|会谈|行程表|会晤|日常安排|约好|会务|行事曆|日程簿|记事',
                                   12:'我有|活动|行事|安排|有什么事|行事录|有事吗|有事么|我明天|我今天|啥事|什么事|我的计划|下一次会|要做什么|有什么要做|还有事|排程|计划|约个时间|我下一个|我下次|啥安排|有约|我得去|晚餐会|会在|重要的事'}},
 'calendar_create':{'calendar':{16:'记得提醒|让我记得|别让我忘|提醒一下|到时候提醒|到时提醒|帮我记住|不要让我忘|设个提醒|新增事件|加入日历|帮我安排|给我安排|排一个|加个会议|建立会议|帮我预订|请记下|做个标记|标记在|为我安排|我有一个|我明天要|我要去|记下来|我要在|安排一下|安排在|帮我约|我要和'}},
 'outlook':{'weather':{16:'预报|晴朗|阳光|紫外线|空气质量|风力|结霜|雪吗|雪不雪|雨不雨|风吗|能见度|露点|阴沉|晒|体感温度|雨具|有雪|降温|升温|凉爽|有多热|有多冷|晴雨|霜冻|有多暖|气象|雨季|天气情况',
                        12:'雪|雨|伞|阴|天热|晴|外面|户外|需要穿|要不要穿|应该穿|穿什么|外边|出门穿|需要带|要穿|有太阳|暖吗|多热|多冷|阳伞|潮湿|潮吗|零下|气候|空气|气压|闷热|多高温|风大|会冷|会热|风向|下雹|阴凉|天冷|沙尘|温暖|风暴|日照|冷不'}},
 'query_forms':{'query':{16:'闹钟是|设在几点|定在几点|什么时候|哪一天|查询一下|接下来|有几个|告诉我|我已经|我设了|我定了|下个|有多少|是什么|我还有|检查一下|有哪些|还有什么|几时|是否|时间是|设了没|查看一下|已经设|几点钟|还有多少|我今天|我明天|我有什么|下一场|我的下次|有没有设置|设置了吗|我安排了|我何时|提醒有哪些|设定了|定了|设置了|我有什么事|看日历'}},
 'set_forms':{'set':{16:'给我定|给我设|添加到|替我|安排|在星期|我明天要|我下周要|明天我要|我有一个|记得|加个|记录下|加一个|创建一个|帮我记|做一个|日历上加|请在|请于|叫一下|叫起|把我叫|叫我|帮忙设置|帮我在|把这个|我需要一个|请给我|我要去|提醒|定在|订在|排个|排一个|排定|到时|写入|加一条|存到|增加|改为|改到|打开闹钟|让我知道|订一个|订个|替我定|上闹钟|开闹钟|上个闹钟|弄个|设为|设成|定为|设闹|帮我把|明早'}},
 'remove_forms':{'remove':{16:'删|取消|不需要|不用了|关闭|清理|消掉|别再|拿掉|删掉|别叫|移除|清空|关掉|抹去|停用|终止|作废|撤消|去掉|全部删|帮我关|移出|划掉|消去|忘掉|别提醒|停止|消除|不要提醒|清掉|推掉|算了|关一下|关上|关了|移走|撤掉|不要了|关闹钟|关一下闹钟|停下'}},
 'outside':{'other':{16:'倒计时|新闻|机票|电视|汽车|公交|地铁|菜单|股价|铁路|动车|航班|推荐|红绿灯|歌曲|问候|交易|烘焙|煮|娱乐活动|附近活动|有哪些活动|哪里有活动|交通状况|热门活动|房间|家里|家里的|音量|室内温度|打开空调|预热|时区|日期是|是什么日子|几号|设置时间|手机时间|换算|汇率|节日|圣诞节是|星期几|发送|写邮件|发短信|新闻提醒|当地的活动|周边的活动|灯光|吸尘|扫地|找餐厅|咖啡机'}},
}

def expand(block):
    return compile_field(tuple(block.get(k,{}) for k in ROLES))

def updates():
    p=load()['lex']['zh']
    changes={}
    for name,b in CHANGES.items():
        cols={}
        for key,row in expand(b).items():
            # Edits form a join under coordinate-wise maximum.
            if any(w>v for w,v in zip(row,p.get(key,[0]*7))):
                cols[key]=row
        changes[name]=cols
    return changes

def serialize(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def digest(x):
    return sha256(serialize(x)).hexdigest()

def field(base,patches,which):
    out=copy.deepcopy(base)
    entries=out['lex']['zh']
    if len(set(which))!=len(which):
        raise ValueError('repeated generation')
    for key in which:
        for address,row in patches[key].items():
            old=entries.get(address,[0]*7)
            entries[address]=[max(a,b) for a,b in zip(row,old,strict=True)]
    return out

def fold(text):
    return text.translate(str.maketrans(CONVERT))

def predict(x,p,arm='hia48'):
    if arm=='hia48':
        y=ExactStream().feed_scores(x).scores()
    elif arm=='no_theta':
        y=without_theta(x)[0]
    elif arm=='flat':
        y=static_scores(x)
    elif arm=='transformer':
        y=transformer(x)
    else:
        raise ValueError('unsupported model')
    return choose(x,y,p)

if __name__=='__main__':
    print(serialize(dict(convert=CONVERT,patches=updates())).decode())
