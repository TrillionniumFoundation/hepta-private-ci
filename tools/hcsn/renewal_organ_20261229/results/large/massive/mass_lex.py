"""Hand-assigned bilingual word and conjunction weights. No corpus-derived key or gradient."""
import numpy as np, re, unicodedata, json,hashlib
from pathlib import Path
from mass_fetch import need,sha
from mass_partition import LABELS
ATOMS="""prior 45=5 20=3 7=1 40=2
alarm 2=16 0=12 1=11|alarm,alarms,wake me,wakeup,wake up,snooze|闹钟,闹铃,闹表,叫醒,唤醒,起床铃,定时器,闹声
alarmq 0=18|any alarms,what alarms,when is my alarm,when is the alarm,check my alarms|哪些闹,有闹,几个闹,闹钟吗,闹钟是几点,查闹,闹钟几点
stop|cancel,cancelling,delete,erase,remove,clear,turn off,shut off,get rid of,drop,discard,undo,cancelled,disable,stop,take off,take out,no longer|取消,删除,删掉,清除,清空,去掉,移除,移出,擦掉,消除,关掉,关闭,终止,不需要,不用,撤销,除去,停掉,不要,划掉,拿掉
query|which,any,when,what,check,is there,are there,do i have,how many,show me,whats,whats on,what s,do we have,list my,tell me,find out,read,look up|什么,哪,是否,有无,有没,查询,查一下,看看,查看,检查,显示,读给,告诉我,还有,几点,多少,几个,了吗,列出
new|add,create,make,set,schedule,put,insert,book,remind,include,mark,move,change,reschedule,enter,save,append,register|添加,加入,加上,加到,加进,增加,放到,设定,设个,定个,设置,安排,创建,建立,新建,建一个,提醒,预约,预定,预订,记下,记录,改成,更改,推迟,保存,存到
volume 5=13 6=8 3=7 4=6|volume,sound level,volume level,speaker,speakers,decibels,noise level|音量,音响,声音,音箱,声量,响度,分贝,扬声器,喇叭
louder 6=15|louder,speak up,turn it up,too quiet,crank it up,can t hear,cannot hear,loudest|大声点,大点声,听不清,听不见,声音太小,响一点,响点,大声一,再大点,说大声
lower 3=15|softer,quieter,less loud,too loud,turn it down,speak softly,lower your voice|小声点,小点声,太大声,小声一,声音太大,轻声,太响,太吵
mute 4=25|mute,silence,shut up,be quiet,quiet please,stop talking|静音,闭嘴,安静,别说话,不要说话,别出声,不要出声,无声
unmute 5=29|unmute,sound back,volume back|解除静音,取消静音,恢复声音,打开声音,恢复音量
up|increase,raise,higher,more,maximum,max,up,full,high,boost,turn up|调高,提高,增大,调大,高点,大点,高一,大一,最大,最高,上调,放大,加大,调到大,升高
down|reduce,decrease,lower,less,minimum,min,down,low,turn down|调低,降低,减小,调小,小点,低点,低一,小一,最小,最低,下调,减低,放低,小些
calendar 7=16 9=11 8=9|calendar,calender,calendars,agenda,appointment,appointments,meeting,meetings,planner,reminder,reminders,schedules,schedule,diary,scheduled,plans,planning,events on my,for today,coming up,on my plate|日历,日程,行程,日程表,议程,安排,会面,约会,会议,开会,会见,待办,提醒,计划,备忘录,事项
reminder 9=20|remind me,reminder for,set a reminder,mark my,add an event,add a reminder,put in my|提醒我,提醒一下,提醒下,给我提醒,记得叫我,帮我记,记在,添加事件,设个提醒
myday 7=10|am i free,do i have anything,what am i doing,what s on my,when is my,where is my,when do i,what have i got,when am i,who am i meeting,anything on|有空,什么安排,我有什么,我的下一,有事吗,我的日,接下来,我的下个,我什么时候
event 48=9 7=5|event,events,concert,concerts,happening,going on,festival,festivals,activities,local shows,fun to do|活动,演唱会,音乐会,有什么好玩,展览,盛事,节日庆典
busy 7=4 9=2|dentist,lunch,dinner,birthday,workout,gym,anniversary,doctor,interview,pick up the,conference,party|牙医,生日,纪念日,健身,医生,面试,聚会,派对,看病,晚宴
personal|my,mine,our,i have,i got,me a,me an|我的,我的下,我们,我有,我明,给我,我今天
recipe 11=22|recipe,recipes,ingredients,how do i make,how to make,how can i make|食谱,菜谱,配方,原料,材料,食材,做法,怎么做,如何做,怎么制作,如何制作
cook 10=16 11=6|cook,cooking,boil,boiling,bake,baking,oven,fry,frying,roast,grill,grilling,preheat,microwave,stove,steam,defrost,prepare,teaspoon,tablespoon|烹饪,烹调,烧菜,煮,烤,炒,炸,油煎,蒸,烘焙,烤箱,做菜,做饭,微波炉,解冻,汤匙,勺子
convert 12=22|time zone,time zones,timezone,time difference,hours ahead,hours behind,local time in,convert time|时区,时差,相差几个小时,时间差,快几个小时,慢几个小时,转换时间
time 13=15|time,date,day of the week,day of week,which day,what day,what year,what month,day is it,today s date,how many days,days until,days till,days left,weeks until,leap year,what week|时间,日期,星期几,礼拜几,几号,几月,几点,哪天,哪一天,多少天,几天,周几,今年是,哪年,多少号,今天是,现在是
foreign|in london,in new york,in tokyo,in japan,in australia,in india,over there,over here,if it is,if it s,right now in|伦敦,纽约,东京,日本,澳大利亚,印度,当地,如果,现在那里
contact 16=19 14=10|contact,contacts,address book,phone book,phonebook,email address,e mail address,phone number,number for,cell number,mailing address|联系人,联络人,通讯录,地址簿,电话簿,联系簿,邮箱地址,邮件地址,电子邮箱,电话号码,手机号码,联系方式,电话号
mail 15=18 17=12|email,emails,e mail,e mails,mail,mails,inbox,emailed,mailed,mailbox,gmail,unread,received,messages,message|邮件,邮箱,来信,收件箱,电邮,电邮地址,信箱,未读,电子信,回信,电子函件,发信,写信,发个信,信息,消息
compose 17=9|send,write,reply,respond,draft,forward,compose,text,mail to,let him know,let her know,message to|发送,发给,发个,发一,发封,给他发,给她发,回复,答复,回一,转发,写一,撰写,写封,起草
hi 18=11|hi,hello,hey there,good morning,good evening,good afternoon,good night,howdy,how are you,what s up,how is it going,greetings|你好,您好,早上好,早安,晚上好,晚安,下午好,过得怎么样,你好吗,嗨,哈喽,近来如何
joke 19=30|joke,jokes,funny,laugh,laughing,riddle,pun,knock knock,comedy story|笑话,笑一个,好笑,搞笑,幽默,逗我,笑一笑,有趣的,段子,脑筋急转弯
bot 20=8|you are,are you,who are you,do you like,your favorite,your favourite,i love you,can you sing,do you know me,what do you think,tell me a story,sing me,thank you,thanks|你是,你会,你有,你喜欢,你的,你觉得,我爱你,你能唱,谢谢,你知道我,讲个故事,说个故事,唱首歌,你叫什么
clean 21=26|clean,cleaning,vacuum,vacuuming,roomba,hoover,sweep,mop,robot cleaner|清扫,扫地,清洁,打扫,吸尘,拖地,扫一下,扫房间
coffee 22=25|coffee,coffeemaker,espresso,cappuccino,latte,brew,keurig,coffee maker|咖啡,卡布奇诺,拿铁,冲杯,煮杯
light 26=16 25=10 24=9 27=8 23=7|light,lights,lighting,lamp,lamps,bulbs,bulb,hue,phillips,philips|灯,照明,光线,光照,亮度,飞利浦,色调
off 28=6|off,turn out,shut down,unplug,power down,kill,switch off,deactivate|关闭,关掉,关上,关了,关机,关一下,关灯,关电,熄灭,熄灯,切断,断电,关掉,关掉它
on 29=3|switch on,turn on,power on,turn it on,activate,enable,plug in|打开,开启,开灯,开机,开一下,开电,启动,通电,开起来
color 23=8|colour,color,colours,colors,red,blue,green,yellow,orange,purple,pink,warm white,cyan,white,violet,magenta|颜色,变色,红色,蓝色,绿色,黄色,橙色,白色,紫色,粉色,暖色,变红,变蓝,变绿,调成红,调成蓝,调成绿,彩色
dim 24=18|dim,dimmer,dimming,dark,darker,darken,dull,less bright|调暗,暗一点,暗点,变暗,暗一些,暗些,暗一,暗点儿,暗下来,弱一点,柔和
bright 27=18|brighten,brighter,brightest,bright,brighten up|调亮,亮一点,亮点,变亮,亮一些,亮些,亮一,更亮,亮起来,亮度增加
plug 29=15 28=13|wemo,we mo,socket,sockets,plug,plugs,outlet,outlets,switch,switches,smart plug,power strip|插座,插头,开关,电源,插排,电器,插板,智能插,电扇,风扇
list 31=16 30=11 32=9|list,lists,checklist,to do,todo,to dos,groceries,grocery,shopping,shopping cart|清单,列表,单子,购物单,待办事项,购物,备忘单,名单,清单里,任务单
scratch 32=16|cross off,cross out,take it off,strike off|划去,划掉,勾掉,剔除
like 34=10|i like,i love,i enjoy,my favorite,my favourite,thumbs up,love this,like this,add to favorites,like that|我喜欢,我很喜欢,我爱这,好听,最喜欢,我爱听,很棒,不错,点赞,收藏,我的最爱
dislike 33=16|don t like,do not like,hate,dislike,don t love,do not love,thumbs down,never play,stop playing,can t stand,i m tired of,terrible,this sucks,boring|不喜欢,讨厌,不爱听,不想听,别再放,不要再放,难听,太差,糟糕,再也不要,别放,不爱这,不想再听
music 40=15 35=11 34=5 33=4|music,songs,song,track,tracks,album,albums,singer,artist,artists,rock,rap,jazz,hip hop,pop,classical,band,playlist,playlists,tune,tunes,piano,blues,guitar,country music|音乐,歌曲,歌手,歌,曲子,曲目,唱片,专辑,乐队,摇滚,爵士,流行乐,播放列表,古典乐,嘻哈,钢琴,吉他,乐曲,舞曲
nowmusic 35=19|who sings,who is singing,what song,what is playing,who sang,who plays,what s playing,who wrote this,playing now,what artist,name of this song,who s singing|谁唱,正在播放,这首歌叫,在播放什么,播放的是什么,唱的,哪首歌,什么歌,歌名,现在放的,谁演唱,什么曲子
settings 36=25|shuffle,repeat,loop,bass,treble,equalizer,playback,repeat mode,stereo,sound mode|随机播放,单曲循环,循环,重复播放,低音,高音,均衡器,播放模式,音效,立体声,顺序播放
play 40=10|play,listen to,listen,put on,start playing,i want to hear,let s hear,resume,continue playing,stream|播放,放一,放首,放个,想听,听一,听首,给我放,来首,来点,播一,继续放,收听,放点,听点
news 37=27|news,headline,headlines,latest on,current affairs,breaking,update on,newspaper,cnn,politics,sports news,report on,top stories,latest about|新闻,头条,报道,时事,最新消息,报纸,资讯,新消息,有什么新,最新动态,最新进展,热点,快讯
audiobook 38=30|audiobook,audiobooks,audio book,audio books,audible,book,books,chapter,novel,read me a book|有声书,有声读物,有声小说,电子书,读书,听书,本书,这本,小说,上一章,下一章,章节,朗读
game 39=30|game,games,gaming,quiz,chess,checkers,trivia,tic tac toe,solitaire,poker,hangman,play with me|游戏,下棋,象棋,纸牌,扑克,猜谜,问答游戏,玩一,玩个,玩吧,陪我玩
podcast 41=32|podcast,podcasts,pod cast,episode,episodes|播客,博客,上一集,下一集,这集,最新一集,音频节目
radio 42=30|radio,station,stations,fm,am radio,npr,bbc radio,tune in,tune into|电台,广播,收音机,调频,频道,之声,调到,广播电台
currency 43=23|currency,currencies,exchange rate,conversion rate,dollars,dollar,euros,euro,yen,rupee,rupees,yuan,pounds,pound,usd,gbp,eur,pesos,sterling,canadian dollars|货币,汇率,兑换,美金,美元,欧元,欧币,英镑,日元,卢比,人民币,日币,港币,澳元,加元,法郎,比索,韩元,加币
define 44=21|define,definition,meaning,mean,means,dictionary,synonym,antonym,spell,spelling,stand for,translate,translation,pronounce|定义,意思,意味着,什么叫,含义,释义,解释,近义词,同义词,反义词,拼写,拼读,词典,字典,怎么拼,怎么读,怎么说,如何拼,翻译,这个词
fact 45=4|who,where,how far,what is a,what is the,how big,how high,how old,tell me about,why,history of,what s the,what are,how long is,how tall|谁,哪里,多远,哪儿,多大,多长,多高,几岁,为什么,什么是,是什么,介绍,关于
maths 46=25|plus,minus,multiplied,multiply,times,divided by,divide,subtract,square root,cube root,to the power,percent,per cent,calculate,math,sum of,equals,added to,cosine,factorial|加上,减去,乘以,除以,平方,开方,立方,计算,百分之,等于,几次方,加几,乘法,数学,求和,阶乘
stock 47=32|stock,stocks,shares,share price,nasdaq,dow jones,stockmarket,trading at,market price|股票,股市,股价,股份,大盘,纳斯达克,道琼斯,开盘,收盘,指数,市值
near 49=10 48=2|near me,nearby,near here,around here,closest,nearest,in the area,in my area,around me,places to,good places,place to,where can i go|附近,周围,最近的,周边,当地,本地,这边,这儿,哪里有,去哪,有什么地方
location 49=15|restaurant,restaurants,bar,bars,place,places,shop,shops,park,museum,cafe,cafes,pub,pubs,club,clubs,coffee shop,place for,where to eat,where can i eat,go out,hotel,hotels,attractions,sightseeing,attraction,nightlife|餐厅,餐馆,饭馆,饭店,酒吧,公园,景点,博物馆,咖啡馆,酒馆,夜店,购物中心,好去处,地方,去哪儿,宾馆,酒店,哪里吃,去哪吃,夜生活,商场
movie 50=26|movie,movies,theatre,theater,cinema,cinemas,film,films,showtimes,movie times,box office|电影,影院,影城,影片,大片,上映,片子,电影院,观影,剧场
social 52=18 51=12|facebook,twitter,tweet,tweets,instagram,social media,social network,timeline,hashtag,notifications,posts,snapchat,linkedin,whatsapp,weibo,wechat,wall,feed|脸书,推特,推文,微博,微信,社交,朋友圈,动态,空间,帖子,状态更新,通知,脸谱,朋友圈,好友,热搜
post 51=18|post,tweet,retweet,share this,share on,publish,update my status,put up a,update status,send a tweet|发表,发布,发条,发一条,更新状态,分享,转推,转发,发到,发个帖子,发帖,发微博,发推
takeout 54=20 53=11|takeaway,take away,take out,takeout,delivery,deliver,delivers,delivered,deliveries,food delivery,delivery time|外卖,送餐,送货,送到,打包,外送,送上门,配送,送餐服务,送来,送饭
order 53=15|order,ordering,place an order,get me,bring me|点餐,订餐,点个,点份,点一,订一,订个,叫一,叫个,订购,给我订,帮我订,下单,给我叫,买一,要一份
food 54=6 53=4|pizza,pizzas,chinese food,indian food,sushi,burger,burgers,sandwich,fries,mcdonald s,mcdonalds,domino s,dominos,pizza hut,food,noodles,chicken,tacos,thai food,italian food|披萨,比萨,寿司,汉堡,快餐,食物,饭菜,鸡肉,薯条,麦当劳,肯德基,必胜客,中餐,外卖店,面条,三明治,西餐,意大利菜,日本料理
status 54=10|my order,where is my food,order status,status of,how long does,how long will,how much longer,how soon,do they,can i get,estimated time|我的订单,我的外卖,订单状态,外卖到,外卖什么,还要多久,多长时间,什么时候到,送到吗,能送,可以送,要多久
transit 55=19 57=10|bus,buses,subway,metro,train,trains,station,rail,railway,railroad,route,routes,timetable,trip,transport,transportation,underground,airport,flight,flights,get to,directions,how do i get,how can i get,arrive,departure,arrivals,drive to|公交,巴士,公车,汽车站,地铁,火车,高铁,列车,动车,车站,铁路,车次,路线,线路,时刻表,交通工具,怎么去,如何去,怎么走,机场,航班,飞机,到达,开往,开车到,导航
taxi 56=38|cab,cabs,taxi,taxis,uber,lyft,taxicab,ride,car service|出租车,计程车,打车,叫车,专车,滴滴,打的,的士,快车,优步,辆车,网约车,叫辆,搭车
ticket 57=19|ticket,tickets,reservation,reserve,seat,seats,fare,fares,round trip,one way|车票,机票,订票,买票,购票,票价,往返,座位,订座,单程,预订一张,买一张
traffic 58=32|traffic,congestion,road conditions,roads,accident,accidents,commute,jam,delays,road closures,highway,freeway|路况,交通,堵车,拥堵,堵不堵,路上,塞车,交通事故,车祸,高速公路,堵吗,车多
weather 59=35|weather,temperature,temperatures,forecast,rain,raining,rains,rainy,umbrella,snow,snowing,snowy,storm,storms,sunny,sunshine,sun,cloudy,clouds,humidity,humid,wind,windy,hot,cold,warm,cool,chilly,freezing,fog,foggy,degrees,jacket,coat,sweater,shorts,sunset,sunrise,climate,thunder,lightning,hail,precipitation,what should i wear|天气,气温,温度,天气预报,下雨,有雨,雨伞,带伞,降雨,雨天,下雪,有雪,雪天,暴风,暴雨,晴天,阳光,太阳,多云,阴天,湿度,潮湿,风速,刮风,冷吗,热吗,多热,多冷,几度,暖和,寒冷,外套,夹克,毛衣,短裤,日落,日出,气候,打雷,闪电,雾霾,空气质量,穿什么,紫外线,降温
seton|set,make,turn,change,adjust,switch|打开,设置,设为,调成,换成,变成,改成,开,换,调,变
makebook|book,reserve,buy,purchase,get me,order,schedule,book me,booking|预订,预定,买,订,购买,定一,购,帮我订
sumexp 46=29
shortvol 3=11|turn down,turn the sound down,lower it,quiet down|调小点,小点儿声,低一点
longvol 6=11|turn up,turn the sound up,make it loud|调大点,大点儿声,高一点
timeask|what time,when is,when s,what day,what date,which day|几点,什么时间,什么时候,哪天,哪一天,什么日期
whenmy|today,tomorrow,next week,this week,tonight,next month,monday,tuesday,wednesday,thursday,friday,saturday,sunday,this weekend|今天,明天,后天,下周,下个星期,本周,这周,下个月,今晚,周末,星期,周一,周二,周三,周四,周五,周六,周日
radiofm 42=27|am fm,radio station,talk radio|调频广播,电台节目
humble 20=9|tell me something,how do you,can you dance,i m bored,how s your,goodbye,no thanks,bye,hi there,how old are you,what can you do|你怎么,你能做什么,我很无聊,再见,拜拜,你多大,想和你,有意思的,给我讲个,你在干什么,你怎么样
next|next,upcoming,later,following,coming|下个,下一个,接下来,稍后,即将,之后,下次
"""
AND="""alarm+stop 1=31
alarm+query 0=13
alarm+new 2=10
alarm+off 1=18
alarm+timeask 0=14
alarm+on 2=9
volume+up 6=17
volume+down 3=17
volume+off 4=16
volume+on 5=10
calendar+stop 8=27
calendar+new 9=19
calendar+query 7=9
calendar+timeask 7=15
event+stop 8=23
event+new 9=15
event+personal 7=12
busy+new 9=17
busy+stop 8=19
busy+timeask 7=16
busy+personal 7=5
myday+new 9=10
personal+whenmy 7=4
time+foreign 12=6
contact+new 14=28
contact+mail 16=3
mail+compose 17=24
mail+query 15=6
light+off 25=31
light+on 26=12
light+color 23=29
light+up 27=23
light+down 24=23
light+bright 27=12
light+dim 24=12
plug+off 28=27
plug+on 29=16
list+stop 32=28
list+new 30=24
list+query 31=8
list+music 40=15
list+scratch 32=22
music+like 34=21
music+dislike 33=28
music+settings 36=19
music+query 35=10
music+play 40=14
music+nowmusic 35=14
music+stop 33=13
music+list+new 34=16
play+like 40=8
play+dislike 33=20
play+radio 42=18
play+game 39=18
play+podcast 41=17
play+audiobook 38=19
play+news 37=10
play+volume 5=2
like+dislike 33=12
compose+social 51=19
social+post 51=20
social+query 52=6
social+news 52=9
post+query 52=9
takeout+order 53=22
takeout+status 54=21
takeout+query 54=10
food+order 53=18
food+status 54=18
food+query 54=6
food+recipe 11=14
food+cook 10=9
location+near 49=10
location+takeout 54=10
order+status 54=19
order+query 54=10
transit+timeask 55=21
transit+ticket 57=21
transit+makebook 57=22
transit+next 55=10
transit+traffic 55=6
ticket+makebook 57=21
taxi+makebook 56=13
ticket+movie 50=12
mail+post 17=6
time+calendar 7=4
time+alarm 0=3
time+takeout 54=10
order+taxi 56=10
order+coffee 22=7
coffee+on 22=10
query+whenmy 7=2
like+nowmusic 35=7
fact+movie 45=6
"""
PINS='5dee3f85c74cad759348fc248bd694ab1ca393f3bde5352597cf190522ff29dd'
def read(d,part,kind):
    rec=(d/'mass_partition.json').read_bytes()
    need(sha(rec)==PINS and json.loads(rec)['labels']==LABELS,'split identity')
    meta=json.loads(rec)['seals'][part]
    b=(d/(part+'_'+kind+'.json')).read_bytes()
    need(sha(b)==meta[kind],'data identity')
    q=json.loads(b)
    need(len(q)==meta['n'],'length')
    return q
def normal(s):
    text=unicodedata.normalize('NFKC',s).casefold()
    return (' '+' '.join(re.findall('[a-z0-9]+',text))+' ',''.join(text.split()))
class Program:
    def __init__(self,extra='',inter=''):
        self.fields=[];self.lookup={};self.words=[];self.cross=[]
        self.M=np.zeros((512,len(LABELS)))
        def register(row):
            name,*votes=row.split()
            i=len(self.fields)
            need(name not in self.lookup and i<512,'address')
            self.lookup[name]=i;self.fields.append(name)
            for token in votes:
                j,w=map(int,token.split('='))
                need(0<=j<len(LABELS)and self.M[i,j]==0 and 0<abs(w)<128,'weight')
                self.M[i,j]=w
            return i
        for line in (ATOMS+extra).strip().splitlines():
            vals=line.split('|')
            i=register(vals[0])
            if len(vals)==1:
                need(vals[0].split()[0]in ('prior','sumexp'),'predicate')
                continue
            need(len(vals)==3,'words')
            en=[' '+s.strip()+' 'for s in vals[1].split(',')if s.strip()]
            zh=[s.strip()for s in vals[2].split(',')if s.strip()]
            self.words.append((i,en,zh))
        self.n=len(self.fields)
        for line in (AND+inter).strip().splitlines():
            ids=tuple(self.lookup[k]for k in line.split()[0].split('+'))
            need(min(ids)>0 and max(ids)<self.n and len(set(ids))>1,'conjunction')
            self.cross.append((register(line),ids))
    def active(self,text):
        en,zh=normal(text)
        z={0}
        for i,a,b in self.words:
            if any(s in en for s in a)or any(s in zh for s in b):z.add(i)
        if re.search(r'[0-9一二三四五六七八九十百千万零]\s*[+\-*/×÷加减乘除]\s*[0-9一二三四五六七八九十百千万零]',zh):z.add(self.lookup['sumexp'])
        for i,ids in self.cross:
            if z.issuperset(ids):z.add(i)
        return sorted(z)
    def batch(self,texts):
        X=np.zeros((len(texts),512))
        for r,s in enumerate(texts):X[r,self.active(s)]=1
        return X
def top(L):return np.argmax(L,axis=-1)
def select(labels):
    dom=[s.split('_')[0]for s in LABELS]
    return np.asarray(dom)[labels]
def report(pred,y,old=None):
    both=lambda ok:[int(ok[:,0].sum()),int(ok[:,1].sum()),int(ok.all(1).sum())]
    same=pred==y
    rec={'n':len(y),'hits':both(same),'domains':both(select(pred)==select(y)),'agree':int((pred[:,0]==pred[:,1]).sum())}
    if old is not None:
        was=old==y
        rec.update(gain=both(same&~was)[:2]+[int((same.all(1)&~was.all(1)).sum())],
            loss=both(was&~same)[:2]+[int((was.all(1)&~same.all(1)).sum())],changed=both(pred!=old))
    return rec
def dev(d,data,lex):
    from clock_draw import save
    x=read(data,'dev','x')
    X=lex.batch([s for pair in x for s in pair])
    Y=np.array(read(data,'dev','y'))
    k=read(data,'dev','keep')
    p=top(X@lex.M).reshape(-1,2)
    simple=top(X[:,:lex.n]@lex.M[:lex.n]).reshape(-1,2)
    print(len(lex.fields),X.sum(1).max(),report(p,Y,simple),flush=True)
    tables=[]
    for j in range(2):
        tab=np.zeros((60,60),int)
        np.add.at(tab,(Y[:,j],p[:,j]),1)
        tables.append(tab.tolist())
    stats=dict(atoms=lex.n,fields=len(lex.fields),assigned=int(np.count_nonzero(lex.M)),no_atoms=int((X.sum(1)==1).sum()),
            confusion=tables,full=report(p,Y,simple),strict=report(p[k],Y[k],simple[k]),simple=report(simple,Y))
    save(d,'mass_dev.json',stats)
