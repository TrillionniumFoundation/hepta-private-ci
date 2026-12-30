"""Compile spelling addresses and context-dependent alias weights without language data."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
import json,sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from pair_edit.edits import CONVERT as PAIR
from action_field.parameters import load as parent_load

VERSION="hepta.intent.script.field.v1"
INPUTS={
    "action_field/field.py":"9a5cb00699a04b0e60088ed62870aeaeb0214f4be787f3804ac8fc9a75dbc8aa",
    "action_field/WEIGHTS.json":"201cb698152ddf2dac230cb9e20d44cd02d177f20c9cf095a77ae69dca971989",
    "pair_edit/edits.py":"34a4c64f8fc80f6f96e58b9d31cc4a8a643400cbbcf270b2f949639c166ee64d",
}
# Only common script differences, no corpus frequencies. Ambiguous glyphs are handled below.
EXTRA="""
義义 創创 舉举 閒闲 閑闲 飯饭 準准 製制 務务 箋笺 簽签 購购 願愿 參参 兒儿
國国 館馆 譜谱 飲饮 係系 長长 總总 捲卷 測测 煩烦 沒没 紀纪 禮礼 畢毕 業业
診诊 話话 覺觉 廣广 臨临 戶户 圍围 薦荐 價价 鏡镜 曬晒 勢势 聲声 積积 適适
樣样 詢询 遲迟 標标 輸输 於于 銷销 閉闭 廢废 許许 釋释 優优 薩萨 聞闻 賽赛
盜盗 謝谢 傾倾 錶表 經经 遞递 東东 綠绿 藍蓝 黃黄 紅红 遠远 稱称 維维 進进
復复 數数 門门 幣币 觀观 燈灯 燒烧 遊游 軟软 腦脑 營营 裝装 鍵键 訪访 邊边
廚厨 腳脚 躍跃 襯衬 閱阅 騎骑 徵征 編编 課课 處处 繳缴 銀银 細细 結结 僅仅
懶懒 闔阖 龍龙 鳴鸣 繼继 級级 暫暂 啓启 撥拨 靜静 塵尘 颶飓 濃浓 驟骤 險险
較较 團团 現现 罷罢 頻频 燦灿 衛卫 繪绘 圖图 漢汉 藝艺 遺遗 離离 講讲 滿满
夢梦 臥卧 爾尔 斷断 謠谣 臟脏 餘余 誕诞 華华 緩缓 鄰邻 鬱郁 際际 驗验 庫库
褲裤 帳帐 鬆松 挾挟 蕩荡 頁页 奪夺 靈灵 損损 擊击 舊旧 區区 聰聪 灣湾 習习 覽览 筆笔 愛爱 書书 櫃柜 鄉乡 階阶 雙双 碼码 產产
"""
# A short equal-width context always addresses positions in the input, never inserted text.
# Keys are spellings after ordinary per-character folding.
CONTEXT="""
计画 计划
闹鍾 闹钟
时鍾 时钟
分鍾 分钟
鍾点 钟点
鍾声 钟声
鍾表 钟表
乾燥 干燥
乾冷 干冷
乾热 干热
乾旱 干旱
乾爽 干爽
乾季 干季
乾衣 干衣
晒乾 晒干
幹嘛 干嘛
幹什么 干什么
幹活 干活
幹事 干事
回覆 回复
答覆 答复
覆信 复信
臺北 台北
臺湾 台湾
臺中 台中
臺东 台东
臺南 台南
臺灯 台灯
臺历 台历
电臺 电台
气象臺 气象台
电视臺 电视台
资讯臺 资讯台
"""
# Directional aliases preserve the number of Han characters and point at numeric role cues.
# "open" is unguarded, "object" also requires a compatible object within the local clause.
OPEN="""
查阅 查看
检视 查看
检索 查询
点阅 查看
报给我 告诉我
念给我 告诉我
明日 明天
翌日 明天
今日 今天
礼拜 星期
下礼拜 下星期
讯息 消息
简讯 短信
收件匣 收件箱
电邮 邮件
冷气 空调
雨具 雨伞
天候 天气
骤雨 阵雨
打风 刮风
气象预报 天气预报
叫早 叫醒
提示我 提醒我
会谈 会议
约诊 预约
会务 会议
响闹 闹铃
排程 日程
"""
OBJECT="""
更动 更改
变更 更改
开个 设个
增设 新增
打开闹 开启闹
开闹 设闹
订闹 定闹
订立 设定
排定 安排
登记 记录
记载 记录
写进 记入
排入 加入
建档 新建
存入 记入
存进 记入
建置 建立
重设 设置
加设 新增
挪到 改到
调至 改到
调到 改到
拨到 改到
修订 修改
设为 设定
设成 设定
砍掉 删掉
撤除 删除
移去 移除
终止 停止
删减 删除
停掉 停止
关上 关闭
几时 何时
有无 是否
"""
# Isolated script variants in mixed text are insufficient without a domain cue.
ANCHORS="時點間鬧鐘鈴響錶鍾設啟啓開關閉調訂刪曆議約預計畫劃會週氣風雲陰陽溫濕颱颶陣驟傘霧閃檢閱訊變終乾幹臺覆"
SCOPES="闹钟 闹铃 响铃 闹表 叫醒 唤醒 提醒 日历 行事历 日程 行程 会议 预约 约会 排程 事件 计划 活动 备忘"
GUARDS="冷气团 冷气流 冷气候 倒计时 计时器 定时器 计画局 叫早班 叫早车"


def table(block):
    out={}
    for row in block.strip().splitlines():
        a,b=row.split()
        if len(a)!=len(b) or not 1<=len(a)<=4 or a==b or a in out:
            raise ValueError((a,b))
        out[a]=b
    return out


def parameters():
    for path,h in INPUTS.items():
        if sha256((ROOT/path).read_bytes()).hexdigest()!=h:
            raise ValueError(path)
    maps={}
    for source in (parent_load()["convert"],PAIR,dict(tuple(x) for x in EXTRA.split())):
        for a,b in source.items():
            if a==b or a in "著鍾臺乾幹覆":
                continue
            if len(a)!=1 or len(b)!=1 or maps.setdefault(a,b)!=b:
                raise ValueError(a)
    if set(maps)&set(maps.values()):
        raise ValueError("second-order direct spelling")
    rules={"context":table(CONTEXT),"open":table(OPEN),"object":table(OBJECT)}
    for change in (maps,*rules.values()):
        if any(not 0x3400<=ord(c)<=0x9fff for t in change.items() for s in t for c in s):
            raise ValueError("non-Han substitution")
    return dict(version=VERSION,pins=INPUTS,map=maps,rules=rules,scope=SCOPES.split(),
                preserve=GUARDS.split(),anchors=ANCHORS,min_markers=3,radius=12,levels={"fold":1,"context":2,"open":3,"object":4})


def encoded():
    return (json.dumps(parameters(),sort_keys=True,indent=1,ensure_ascii=False)+"\n").encode()


@lru_cache(maxsize=1)
def load():
    value=(HERE/"WEIGHTS.json").read_bytes()
    if encoded()!=value:
        raise ValueError("unrecognized script weights")
    return json.loads(value)


if __name__=="__main__":
    with (HERE/"WEIGHTS.json").open("xb") as stream:
        stream.write(encoded())
