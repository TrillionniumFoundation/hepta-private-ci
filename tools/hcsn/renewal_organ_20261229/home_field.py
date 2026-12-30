"""64 English home intents, as object and conditional verb field pairs.

Each row has (domain, object terms, conditional action terms, independent cues,
default, disqualifying terms). No corpus-dependent term or document frequencies.
"""
import re
import numpy as np

ALARM="alarm alarms wake wakeup snooze timer timers wake_me wake_up"
SET="set create make schedule put start add get need new arrange remind book"
DEL="delete cancel remove clear erase stop disable off forget dismiss turn_off switch_off rid_of"
ASK="what when how which tell list read check have any show do are is my whats give"
CAL="calendar agenda schedule appointment appointments meeting meetings reminder reminders event events plans diary conference remind"
VOL="volume sound audio speaker speakers music voice"
DOWN="down decrease lower reduce quieter softer less low quiet too_loud"
UP="up increase raise louder higher more loud too_quiet"
OFF="off stop switch_off turn_off power_off shut_down cut kill disable"
ON="on activate start enable switch_on turn_on power_on"
MAIL="email emails mail mails inbox message messages e_mail e_mails"
CONTACT="address addresses contacts contact phone_number number directory address_book email_address"
LAMP="light lights lamp lamps bulb bulbs lighting bedroom_light hue philips"
WEMO="wemo plug socket outlet plugs switch switches appliance appliances fan heater power kettle we_mo"
LIST="list lists shopping shopping_list to_do todo to_do_list grocery groceries checklist shoppinglist"
MUSIC="music playing song songs album artist band playlist track tracks singer record tune genre audio"
TRAN="bus buses train trains station flight flights transport railway rail metro subway public_transport tram coach transit airport"
SOCIAL="facebook twitter instagram social social_media post posts tweet tweets timeline feed status wall"
FOOD="order takeaway takeout take_out delivery pizza chinese food dinner restaurant sushi curry lunch indian takeaway_food take_away"
Q="what who where which when is whats tell how"
PLAY="play put_on hear listen start stream some turn_on"
R={}


def row(name,domain="",verb="",cue="",default=0,block=""):
    if name in R:
        raise ValueError(name)
    R[name]=(domain.split(),verb.split(),cue.split(),default,block.split())


row("alarm_query",ALARM,"what when any check how list tell which time_is do_i have_i","what_time_is_my_alarm",3,DEL)
row("alarm_remove",ALARM,DEL+" turn_it_off","cancel_alarm stop_alarm snooze",0)
row("alarm_set",ALARM,SET+" tomorrow am pm morning at for in","wake_me wake_up set_alarm set_an_alarm",2,DEL)
row("audio_volume_down",VOL,DOWN,"turn_it_down quieter turn_down lower_the_volume too_loud softer speak_softly")
row("audio_volume_mute",VOL,"mute silence quiet off","mute silence shut_up no_sound silent be_quiet")
row("audio_volume_up",VOL,UP,"turn_it_up turn_up louder speak_up too_quiet speak_louder")
row("calendar_query",CAL,ASK+" busy free next upcoming coming","whats_on_my_calendar am_i_free my_schedule",4,DEL)
row("calendar_remove",CAL,DEL+" drop","cancel_my_meeting cancel_my_appointment delete_event")
row("calendar_set",CAL,SET+" appointment tomorrow invite","remind_me add_to_my_calendar schedule_a_meeting",1,DEL)
row("cooking_recipe","cook cooking make recipe ingredients bake prepare recipes oven ingredient",
    "can how food make bake get find show","recipe recipes ingredients how_do_i_cook how_to_cook how_to_make how_do_i_make how_long_do_i_cook",0)
row("datetime_convert","time clock hour hours date","difference ahead behind london paris tokyo york in there between zone",
    "time_zone time_difference time_is_it_in time_in what_time_in time_is_it_now_in timezones time_zones")
row("datetime_query","time date day week today month year clock weekday tomorrow yesterday weekend",Q+" now todays",
    "the_date todays_date what_day what_is_today what_time_is_it day_of_the_week current_time what_date",2)
row("email_addcontact",CONTACT+" "+MAIL,"store add save create new update",
    "add_contact add_a_contact new_contact my_contacts address_book",0,"remove delete")
row("email_query",MAIL,"read check inbox new unread received senders many any last latest got from",
    "inbox read_my_mail read_my_email any_new_emails",5,"send write compose")
row("email_querycontact",CONTACT,Q+" find look give get contact for show",
    "email_address contact_information contact_details phone_number number_for",2,"add create save")
row("email_sendemail",MAIL,"send write compose reply forward draft to respond",
    "send_an_email email_to email_my send_email mail_to write_an_email",0)
row("general_affirm","yes yeah yep sure ok okay correct absolutely right please fine affirmative",
    "yes yeah sure ok okay please","yes_please that_is_right of_course sounds_good absolutely yup",0)
row("general_commandstop","stop cancel enough finish end exit","now please that it doing",
    "stop never_mind forget_it shut_down thats_enough halt quit",1,ALARM+" "+CAL)
row("general_confirm","confirm confirmation confirm_that confirmed","yes please it that",
    "confirm confirmed go_ahead do_it are_you_sure correct that_is_correct",2)
row("general_dontcare","whatever either","anything","whatever dont_care don_t_care do_not_care doesnt_matter doesn_t_matter no_preference up_to_you any_will_do no_matter")
row("general_explain","explain understand elaborate mean clarify","that again it you",
    "explain clarify elaborate what_do_you_mean understand_that why_did_you")
row("general_joke","jokes joke funny laugh humor humour","tell say me","jokes joke funny make_me_laugh")
row("general_negate","no nope not wrong negative","no thanks dont dont_do",
    "no_thanks nope incorrect wrong negative do_not no_way")
row("general_praise","good great awesome nice thanks thank perfect excellent love well",
    "you work done job very","thank_you thanks well_done good_job awesome great_job excellent brilliant amazing")
row("general_quirky","you your yourself how are why name i robot human assistant",
    "yourself you your like do favorite favourite feel can","how_are_you your_name who_are_you what_can_you_do do_you_like",1)
row("general_repeat","repeat again pardon","say that you it this please",
    "repeat pardon again say_that_again come_again once_more what_did_you_say")
row("iot_cleaning","vacuum hoover cleaner clean cleaning robot floor floors house roomba",ON+" "+OFF+" room",
    "vacuum hoover roomba cleaning clean_the clean_up sweep mop",2)
row("iot_coffee","coffee espresso cappuccino coffeemaker machine maker brew",SET+" "+ON+" "+OFF,
    "coffee brew espresso cappuccino latte",3)
row("iot_hue_lightchange",LAMP,"change colour color red green purple pink blue yellow orange white mode romantic mood",
    "light_color light_colour colour color change_the_lights",1)
row("iot_hue_lightdim",LAMP,DOWN+" darker dark dim brightness", "dim dimmer darken too_bright less_bright")
row("iot_hue_lightoff",LAMP,OFF,"lights_off light_off turn_off_the_lights switch_off_the_lights")
row("iot_hue_lighton",LAMP,ON,"lights_on light_on turn_on_the_lights switch_on_the_lights",1,OFF)
row("iot_hue_lightup",LAMP,UP+" brighter bright brightness brighten", "brighten brighter more_light too_dark",0,DOWN)
row("iot_wemo_off",WEMO,OFF,"wemo_off plug_off",1,LAMP)
row("iot_wemo_on",WEMO,ON,"wemo_on plug_on",2,LAMP+" "+OFF)
row("lists_createoradd",LIST,SET+" include append buy","shopping_list_add add_to_my_list make_a_list add_to_the_list",1,DEL)
row("lists_query",LIST,ASK+" on see contents things items","on_my_list read_my_list whats_on_the_list",4,DEL)
row("lists_remove",LIST,DEL+" take cross empty","remove_from take_off cross_off")
row("music_likeness",MUSIC,"like love dislike hate favourite favorite great good bad rate prefer enjoy",
    "this_song_is i_like_this like_this_song love_this_song my_favourite_song thumbs_up")
row("music_query",MUSIC,"who what name artist sings singing called which that this by year",
    "who_sings what_song who_is_playing who_is_singing song_is_this what_is_playing",3)
row("music_settings",MUSIC,"settings shuffle repeat next bass skip previous pause change equalizer mode treble",
    "shuffle skip_song next_song next_track repeat_this_song equalizer bass")
row("news_query","news sport sports headlines latest happening update current breaking",
    "tell me latest today update read show new","news headlines current_events breaking_news whats_happening",4)
row("play_audiobook","book read audio story novel audiobook audiobooks chapter",PLAY+" read resume continue",
    "audiobook audio_book audiobooks read_me_a_book chapter listen_to_a_book",1)
row("play_game","game games chess trivia cards quiz gaming puzzles",PLAY+" lets want",
    "play_a_game games game chess quiz trivia")
row("play_music",MUSIC+" pop rock classical jazz rap country spotify blues albums",PLAY+" want resume",
    "some_music play_music play_some play_a_song listen_to play",1)
row("play_podcasts","podcast podcasts episode series pod",PLAY+" latest new next", "podcast podcasts pod_cast podcast_episode",4)
row("play_radio","radio station fm am stations bbc",PLAY+" tune switch", "radio fm radio_station tune_in",4)
row("qa_currency","exchange currency dollar dollars pounds euro euros yen rupees sterling pound rate rates",
    "to many much in convert today worth","exchange_rate currency currency_exchange exchange_rates convert",3)
row("qa_definition","word define definition meaning means term mean","the of does what",
    "define definition meaning what_does means mean",2)
row("qa_factoid","what where when which who why how tall long old many name world history capital",
    "was did does has been is first invented born","who_was what_is_the_capital how_many_people",2)
row("qa_maths","calculate plus minus add times divide multiplied percent square sum multiply equals",
    "what by and is of two ten","plus minus calculate divided_by times multiplied_by square_root percent subtract multiplication",4)
row("qa_stock","stocks stock shares market share price trading value nasdaq dow ftse",
    "what current today price cost worth is","stock stocks shares stock_market share_price stock_price dow_jones",4)
row("recommendation_events","events event happening city area around near nearby local town",
    "going tonight happening this weekend today are happening around", "whats_going_on going_on events_near local_events happening_in things_to_do",1,CAL.replace("events","").replace("event",""))
row("recommendation_locations","restaurant restaurants bar hotel place places pub cafe store eat shop food best nearest nearby close",
    "recommend nearby near nearest where best close good local find","places_to place_to_eat where_can_i_eat recommend_a_restaurant near_me",4,"order delivery")
row("recommendation_movies","movie movies cinema films film theater theatre",
    "good recommend watch playing tonight for showing which new","movies movie films cinema recommend_a_movie",4)
row("social_post",SOCIAL,"share write put send update post tweet change publish",
    "post_on send_a_tweet tweet post_to update_my_status post_this",2)
row("social_query",SOCIAL,"check latest show read new what messages any look news",
    "check_my_facebook facebook_feed my_timeline social_media",4)
row("takeaway_order",FOOD,"get want bring deliver buy call order place me ordering",
    "order_a order_some order_me delivery_for takeaway takeout food_delivery",2)
row("takeaway_query",FOOD,"where long status track time when arrive arrived coming much how",
    "my_order order_status how_long_until where_is_my_food track_my",1)
row("transport_query",TRAN,"next when which where time how schedule timetable leave arrives goes get",
    "next_bus next_train train_times bus_stop bus_times timetable how_do_i_get",4)
row("transport_taxi","taxi cab ride uber lyft taxis",SET+" call hail get to car",
    "taxi cab uber lyft taxis ride_home",4)
row("transport_ticket",TRAN+" ticket tickets","book buy reserve want need get ticket tickets fare cost",
    "ticket tickets book_a_flight book_a_train",1)
row("transport_traffic","traffic road roads jam congestion route highway drive commute",
    "now like what heavy how long takes","traffic congestion road_conditions roadworks traffic_jam",4)
row("weather_query","weather sunny sun rain hot raining cold rainy wind cloudy snow storm snowing warm degrees outside forecast temperature climate windy umbrella coat",
    "need should will like today tomorrow in weekend next what how","weather forecast rain raining sunny temperature snow umbrella cloudy windy snowing",4)


def build():
    names=sorted(R)
    if len(names)!=64:
        raise ValueError('class count')
    vocab=sorted(set(s for row in R.values() for col in (0,1,2,4) for s in row[col]))
    pos={k:i for i,k in enumerate(vocab)}
    field=np.zeros((len(vocab),64,4),dtype='u1')
    for i,n in enumerate(names):
        for j,col in enumerate((0,1,2,4)):
            for k in R[n][col]:
                field[pos[k],i,j]=1
    return names,vocab,field,np.array([R[k][3] for k in names],dtype='u1')


def encode(lines,vocab,field,default):
    pos={tuple(k.split('_')):i for i,k in enumerate(vocab)}
    limit=max(map(len,pos))
    counts=np.zeros((len(lines),64,4),dtype='<i4')
    for i,line in enumerate(lines):
        u=re.findall(r'[a-z0-9]+',line.lower())
        hits=set()
        for j in range(len(u)):
            for k in range(1,min(limit,len(u)-j)+1):
                h=pos.get(tuple(u[j:j+k]))
                if h is not None:
                    hits.add(h)
        if hits:
            counts[i]=field[sorted(hits)].sum(0)
    d,v,h,block=counts.transpose(2,0,1)
    # Domain evidence and independent phrase filters initiate the two events.
    # The second is enabled by an observed domain. Vetoes suppress the vote.
    first=np.minimum(31,11*(d>0)+3*np.minimum(2,np.maximum(0,d-1))+15*(h>0)+3*(h>1))
    last=(d>0)*(default+10*(v>0)+3*(v>1)+2*(v>2))
    gate=(block==0)
    # Layout: two 32-class partitions, two events, 32 response channels.
    return np.stack([gate*first,gate*last],axis=2).reshape(-1,2,32,2).transpose(0,1,3,2).astype('<f4')/32
