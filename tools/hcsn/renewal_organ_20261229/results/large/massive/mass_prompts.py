"""Hand-authored English requests and bilingual aliases. Alias coordinates initially have zero votes."""
from mass_lex import Program,normal,need,np
ROWS="""11|how can i cook fresh soup|how can i cook,how to cook,how do i cook,how do you cook,how can i prepare,how do i prepare,how to prepare,how to bake,how do i bake,how to fry,how do you make,how can i bake,how to boil,way to make,instructions for making|怎么煮,如何煮,怎么烤,怎么炒,怎么蒸,怎么烧,怎么烹,如何烹,如何烤,如何炒,怎么弄,如何烧,制作方法,烹饪方法,怎么烹制
12|what time is it in lisbon|what time is it in,what is the time in,what time in,time is it over,time is it now in,time would it be,time will it be in,what time is it there,what time is in,what s the time in,what is the current time in,time right now in|那边几点,那边现在,那里现在,当地时间,对应的时间,的时候那里,换算成,北京时间,美国现在,英国现在,纽约现在,伦敦现在,东京现在
9|arrange a calendar entry for friday|arrange,create an appointment,plan a meeting,schedule a,schedule an,schedule my,schedule for,schedule me,book an appointment,add to calendar,add to my schedule,set up a,block out,save the date,log an,make an appointment,put down,pencil in|帮我安排,给我安排,安排一,安排个,安排在,安排行程,帮我约,定在,定于,记到,写进,加进日历,把明天,录入,定一个会,开个会,约在
7|do i have anything planned for tomorrow|what s planned,what is planned,plans do i have,what am i supposed,am i doing anything,do i have to,what s happening tomorrow,what s happening today,anything planned,anything scheduled,am i busy,am i supposed,is there anything,what s on today,what s on tomorrow,for me today,do i have any events,what time is my,when s my,events do i have,are there any meetings,my plans,available today,what is on my|有什么安排,有什么事,有什么要,有什么日程,安排了什么,安排是什么,有什么计划,有安排吗,有活动吗,有会议吗,有约吗,有空吗,我有会,我的会,我下次,我下一,我今天有,今天有事,明天有事,我明天有,我需要做,什么时候开会
8|call off my appointment|call off,called off,scrap my,remove my appointment,cancel my meeting,cancel my plans,cancel all events,forget the meeting,don t remind me,delete the event,cancel my reminder|取消活动,取消今天,取消明天,取消后天,取消我,取消与,取消和,取消下午,取消早上,取消预订的会议,不要提醒,别提醒,不开会,删除日程,推掉,取消参加
17|let frank know by email|email him,email her,email my,email to,e mail to,send an,send a mail,email back,respond to,reply to,draft an email,send my,let my,tell him,tell her,by email,send email|发邮件,发电邮,发电子邮件,发个邮件,发一封,发封,写邮件,写电子邮件,回复邮件,回邮件,回个邮件,回封,邮寄,发信给,邮件给,电邮给
27|boost the brightness of the light|brightness up,full brightness,raise the light,increase brightness,increase the brightness,increase the light,turn up the lights,turn the lights up,make it brighter,light brighter,lights brighter,more light,boost the brightness|灯光调亮,灯调亮,调亮,增亮,开亮,亮度调高,亮度提高,灯亮,灯开大,灯调大,灯调高,调高亮度,开到最亮,最亮,灯光亮,灯弄亮,亮度加,增加亮度,明亮,亮度调大
24|soften the lighting|less light,lower the lights,lower the light,turn the light down,turn the lights down,turn down the lights,decrease brightness,reduce brightness,reduce the brightness,soften the lighting|亮度调低,变暗,暗点,调暗,暗一,暗些,暗点,暗点儿,灯光调低,灯调低,把灯关小,降低亮度,降低灯,灯调小,灯光调小,光线弱,光线柔
3|turn the music down|turn the music down,turn down the music,too noisy,not so loud,reduce the sound,lower the music,speak lower,a little quieter,more quietly,turn your volume down|降低音,调低音,声音小,音量小,音量降低,音乐调小,声音关小,声音小一点,音量调小,声音低,小一点声,轻一点,轻声点,小声说,小声些,太大了
51|publish a status on twitter|post a,post on,update my,put this on,post to,tweet that,tweet this,post this,write on,add to my facebook,send out,make a post,put on facebook,let everyone know,publish a status|发微博,发推,发个推,发个微,发条微,发条推,发布,发一条,发到,发个状态,发朋友圈,发一则,分享,转发到,发个朋友圈,写个推,更新我的,朋友圈发,上发,上说,写在
37|what is happening in the world|latest,current events,what happened in,top stories,what happened today,what is happening in,what s happening in,whats happening in,what is going on in,what s going on in,anything new,updates on,update me on,what is new in,what s new in,breaking stories,today in,newsfeed,political,world events|最新,今日要闻,要闻,大事,发生了什么,发生什么,有什么新鲜,有什么消息,有什么大,时政,政治,时讯,突发,新鲜事,国内外,国际大事,最新情况,今日热点,头版,体育消息
20|how do you feel about cats|do you think,how do you feel,will you marry,what about you,talk to me,how are you feeling,about yourself,do you ever,do you believe,are you a,are you going,will you be,are you real,do you love,do you feel,do you want,are you able,does your,your name,what are you,can you tell me something,can you do,what do you do,i feel,i m feeling,can we talk,make me happy,tell me about you|你最,你觉得,你认为,你是否,你喜欢,你爱,你有,你想,你知道吗,你说说,你是哪,你是个,你会不会,你能不能,你到底,你长,你真,你可以做,聊聊天,和我聊,我觉得,我感觉,我很,陪我聊,我好,你几岁,你多大,你怎么样
44|what is meant by optimism|what is meant,what do we mean,what do you call,what does the word,tell me the definition,what is an,what is a,what s a,what s an,give me a definition,how do you say,what does it mean,how would you describe,explain the,explain what|什么是,什么叫,什么意,什么意思,是什么意,是啥,指什么,代表什么,怎么解释,怎么理解,怎么讲,是什么意思,是指,词语
59|will it drizzle on saturday|drizzle,showers,raincoat,rainfall,precipitation,windchill,wind chill,snowfall,hurricane,tornado,monsoon,highs,lows,high and low,how warm,how cold,sunblock,sunglasses,is it going to be,wear today,take an umbrella,should i wear,will i need a,will i need an,frost,fog,ice,icy|雨,雪,气候,温度,预报,气象,湿度,气压,着装,穿衣,降水,降雪,阴晴,晴朗,日照,台风,风大,大风,冰雹,温差,最低温,最高温,带件,穿件,穿啥,凉快,热不热,冷不冷,会冷,会热,气温,炎热,出门穿,冷不,要穿,雷暴
39|let us play sudoku|sudoku,word search,rock paper scissors,twenty questions,blackjack,tic tac,connect four,cards,board game,tetris,minecraft,candy crush,monopoly,bingo,fortnite,ludo,scrabble,video games,let s play,can we play,want to play|数独,斗地主,石头剪刀布,五子棋,麻将,猜猜,成语接龙,俄罗斯方块,消消乐,猜一猜,我想玩,陪我玩,玩一下,玩个,我们玩,来玩,玩儿,开始玩
42|play some fm programming|tune to,tune the,local station,listen to the news on,channel,broadcast,public radio,frequency,airwaves,fm programming,bbc one,bbc two,sirius|广播台,中央台,频道,调频,调幅,电台,收音,广播,音乐台,兆赫,广播节目,广播站
38|resume my narration|narration,narrate,read me,book on tape,reading of,next chapter,from where we left off,keep reading,read aloud,reading my,read the next,start reading|有声,念书,听书,读给我听,听完,章节,读一,接着读,继续读,大声读,朗诵,故事书,读本,读下去,读一下
41|play a pod cast show|pod cast show,podcasts,latest episode,next episode,pod casting,previous episode,next show,last episode,serial,listen to the latest|播客,播音,波客,播客节目,博客,最新一期,下一期,上期,上一期,这期,音频节目,网络节目,上一次的节目
53|bring me takeaway for two|buy me,can you order,order a,order some,order food,order me,send me a pizza,order from,order the,bring me takeaway|订外卖,叫外卖,点外卖,订份,买份,买个,送一份,吃披萨,叫份,点个,点点,来一份,下单,帮我点,给我点,订购
55|check the train times|train times,bus times,time does the next,how long to get,how long does it take to get,distance to,travel to,from here to,depart,next bus,next train|班次,最早一班,下一班,怎么到,坐什么车,怎么走,多远,多长时间到,怎么坐,公交线路,乘车,到站,开车去,最近一班
0|have i set any alarms|have i set,have any alarms,alarms set,have an alarm,alarms do i,alarm set for,do i have an alarm,alarm going off,what time did i,check the alarm|闹钟设置,闹钟定,闹钟设,设了闹钟,闹钟会,闹钟响,闹铃是,几个闹钟,有闹钟,有没有闹,闹钟是什么,查看闹钟
34|that tune sounds great|sounds great,thumbs up,add this song,save this song,i like this song,like this track,favorite this,play more like this,great song,i really like,i really love,this is good|这首不错,这首真,这歌不错,好听,我喜欢这首,我喜欢这个,点赞,收藏这首,这首很好,多放,这首好,太棒了
48|anything fun happening nearby|things to do,what s happening near,what s going on around,any concerts,anything fun,happening nearby,local events,events in,events are going,things happening|附近有什么活动,周末有,活动推荐,好玩的活动,当地活动,本地活动,音乐节,最近有什么,看演出,有演出
4|keep quiet for now|keep quiet,stop speaking,don t talk,don t speak,shush,sound off,turn off the sound,silent,silently,please quiet|不要说,静下来,别吵,静一静,把声音关,关声音,关掉声音,别讲话,停止说话,静静
"""
def spec():
    items=[]
    for line in ROWS.strip().splitlines():
        goal,request,a,b=line.split('|')
        items.append((int(goal),request,[' '+s+' 'for s in a.split(',')],b.split(',')))
    return items

class Extension(Program):
    def __init__(self):
        super().__init__()
        self.items=spec()
        self.cut=len(self.fields)
        self.stop=self.cut+len(self.items)
        need((self.cut,self.stop)==(175,199),'addresses')
    def active(self,text):
        ids=super().active(text)
        en,zh=normal(text)
        return ids+[i for i,(_,_,a,b)in enumerate(self.items,self.cut)
                    if any(z in en for z in a)or any(z in zh for z in b)]
    def queries(self):
        X=self.batch([q[1]for q in self.items])
        Y=np.array([q[0]for q in self.items])
        need(np.all(np.diag(X[:,self.cut:self.stop])),'coverage')
        return X,Y
