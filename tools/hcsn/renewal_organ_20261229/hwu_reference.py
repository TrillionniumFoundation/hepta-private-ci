"""Knowledge-only HWU64 reference. Python standard library, no model imports.

The only dataset interface used for authoring was the 64 filename stems in
xliuhw/NLU-Evaluation-Data @ f6071b496b17d71e6eb43f543af0707f4ff30557,
CrossValidation/autoGeneFromRealAnno/autoGene_2018_03_22-13_01_25_169/
CrossValidation/KFold_1/testset/text. No frequency estimates, examples,
lexical statistics, dataset labels per utterance, or learned checkpoints.
Scores are max-pooled rule strengths, not probabilities.
"""
import re
import unicodedata
from functools import lru_cache

LABELS = (
    "alarm_query",
    "alarm_remove",
    "alarm_set",
    "audio_volume_down",
    "audio_volume_mute",
    "audio_volume_up",
    "calendar_query",
    "calendar_remove",
    "calendar_set",
    "cooking_recipe",
    "datetime_convert",
    "datetime_query",
    "email_addcontact",
    "email_query",
    "email_querycontact",
    "email_sendemail",
    "general_affirm",
    "general_commandstop",
    "general_confirm",
    "general_dontcare",
    "general_explain",
    "general_joke",
    "general_negate",
    "general_praise",
    "general_quirky",
    "general_repeat",
    "iot_cleaning",
    "iot_coffee",
    "iot_hue_lightchange",
    "iot_hue_lightdim",
    "iot_hue_lightoff",
    "iot_hue_lighton",
    "iot_hue_lightup",
    "iot_wemo_off",
    "iot_wemo_on",
    "lists_createoradd",
    "lists_query",
    "lists_remove",
    "music_likeness",
    "music_query",
    "music_settings",
    "news_query",
    "play_audiobook",
    "play_game",
    "play_music",
    "play_podcasts",
    "play_radio",
    "qa_currency",
    "qa_definition",
    "qa_factoid",
    "qa_maths",
    "qa_stock",
    "recommendation_events",
    "recommendation_locations",
    "recommendation_movies",
    "social_post",
    "social_query",
    "takeaway_order",
    "takeaway_query",
    "transport_query",
    "transport_taxi",
    "transport_ticket",
    "transport_traffic",
    "weather_query",
)

@lru_cache(maxsize=512)
def _words(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b")

def _clean(line):
    s = unicodedata.normalize('NFKD',line.lower()).replace('’',"'")
    s = re.sub(r"\be[ -]mails?\b", "email",s)
    s = re.sub(r"\bwi[ -]fi\b", "wifi",s)
    s = re.sub(r"\b(you|they|we)'re\b",r"\1 are",s)
    s = re.sub(r"\bi'm\b","i am",s)
    s = re.sub(r"\b(what|who|where|when|how|that|it|there|here|he|she|why)'?s\b",r"\1 is",s)
    s = re.sub(r"\b(are|do|does|did|can|would|could|is|was|will)n'?t\b",r"\1 not",s)
    s = s.replace("won't","will not").replace("can't","can not")
    s = re.sub(r"'s\b","",s).replace("'","")
    for symbol,word in [("£","pounds"),("$","dollars"),("€","euros"),("+","plus"),
                        ("×","times"),("*","times"),("÷","divided by"),("%","percent")]:
        s=s.replace(symbol," "+word+" ")
    s = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " minus ",s)
    s = re.sub(r"(?<=\d)\s*/\s*(?=\d)", " divided by ",s)
    s = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " times ",s)
    s = re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)"," ",s)
    s = re.sub(r"[^a-z0-9]+"," ",s).strip()
    s = re.sub(r"\b(?:a m|ay em)\b","am",s)
    s = re.sub(r"\b(?:p m|pee em)\b","pm",s)
    s = re.sub(r"\b(?:f m)\b","fm",s)
    s = re.sub(r"\b(?:alexa|siri|cortana|jarvis|assistant|olly|google assistant)\b"," ",s)
    return " ".join(s.split())

def scores(line):
    """Return a dict of 64 fixed evidence scores. Higher is preferred."""
    s=_clean(line)
    def h(p):
        return bool(_words(p).search(s))
    def start(p):
        return bool(_words(p).match(s))
    n=len(s.split())
    out=dict.fromkeys(LABELS,0.)
    def give(k,value):
        out[k]=max(out[k],float(value))
    # Shared semantic bits. Domain-specific composition is explicit below.
    neg=h(r"not|no|never|neither|nothing|without|wont|dont|cannot")
    ask=h(r"who|what|when|where|why|how|which|whose|whether|tell|describe|list|show|find|give|read|look up|check|any|already|do i have")
    create=h(r"add|put|create|make|start|set|organize|arrange|schedule|plan|include|book|enter|save|write|store|register|insert|append|record|mark|note|place")
    cancel=h(r"delete|cancel|remove|clear|erase|drop|discard|trash|scratch|forget|wipe|unschedule|dismiss|eliminate|strike|cross|take off|take .{1,45} off|get rid|go away|do not need|no longer|skip|disable|deactivate|stop|turn off|shut off|switch off|snooze")
    play=h(r"play|start|resume|continue|stream|listen|hear|put on|tune|sing|spin|put some|put the|put my|let us|lets|give me some|load|replay|i want some")
    on=h(r"on|activate|enable|power up|start|connect|open|turn up|wake up")
    off=h(r"off|out|disable|deactivate|shut|stop|unplug|disconnect|kill|cut the power|close|switch down|power down")
    light=h(r"lights?|lighting|lightbulbs?|bulbs?|lamps?|hue|hues|phill?ips|leds?|chandelier|illumination|brightness|brighten|glow|lighten|lit")
    audio=h(r"volume|sound|music|audio|voice|speakers?|stereo|tv|television|radio|song|tune|track|headphones?|noise|mic|microphone")
    track=h(r"songs?|albums?|tracks?|tunes?|singles?|lyrics?|vocalist|melod(?:y|ies)|artists?|singers?|bands?|musicians?|composers?|concerts?|music(?:al)?|playlists?|play lists?|spotify|itunes|mp 3|soundtracks?|discography|genre|beats?|cds?|records?")
    category=h(r"jazz|r ?n ?b|rhythm and blues|pop|indie|rock|punk|rap|hip hop|hiphop|soul|reggae|classical|country music|instrumental|blues|electronic|dubstep|dance music|heavy metal|techno|funk|punk|gospel|oldies|top ten|top forty|greatest hits|billboard|disco|lullaby|edm")
    timeword=h(r"today|tomorrow|tonight|yesterday|yesterdays|this (?:week|weekend|evening|month|morning|afternoon|year)|next (?:week|month|year|weekend)|later|monday|tuesday|wednesday|thursday|friday|saturday|sunday|daily|every day|every morning|oclock|o clock|midnight|noon|pm|in the morning|in the afternoon|in the evening")
    number=h(r"\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|hundred|thousand|million|billion|zero|half|quarter")
    question=start(r"is|are|am|does|did|do|will|who|what|where|when|how|why|which|have|has|was|were|should|would it|any")
    personal=h(r"yourself|you|your|yours|me|my|mine|i|our|us")
    give("general_quirky",2.5)
    if question or ask:
        give("qa_factoid",4.8)
    if h(r"your|yours|yourself|you feel|you think|you like|you know me|you love|you want|i love you|tell me something|surprise me|you doing|you are|are you|talk to me|chat|fun fact|hello|hey|hi|good morning|good night|good evening|greetings|bored|favourite|favorite|happy birthday"):
        give("general_quirky",6.1)
    if h(r"president|founder|founders|king|queen|minister|governor|born|age of|died|tallest|highest|smallest|oldest|longest|largest|biggest|fastest|capital|population|invented|height|size of|history|distance between|discovered|married|located|won|wrote|famous|facts? about|world record|mountain|ocean|continent|universe|planet|countries|how old|how tall|how many people"):
        give("qa_factoid",9 if not h(r"how old are you|how tall are you") else 5)
    if h(r"mean(?:s|ing)?|define|definition|dictionary|vocabulary|synonyms?|antonyms?|word|stands? for|abbreviation|acronym|interpretation|pronounce|spelling|spell|translate|opposite of|explain the term|explain the concept"):
        give("qa_definition",15 if not h(r"you mean|i mean|i meant|what did that mean|what was meant") else 5)
    if start(r"what is a|what is an|whats a|whats an|what are|tell me the meaning|what does") and not h(r"your|you|this|that"):
        give("qa_definition",6.7)
    if h(r"jok(?:e|es|ing)|funny|humou?r|hilarious|laugh|comedy routine|pun|amuse me|knock knock|riddles?|cheer me up|make me smile"):
        give("general_joke",14)
    if start(r"yes|yep|yup|yeah|yea|yah|ya|ok|okay|sure|definitely|of course|please do|affirmative|alright|all right|absolutely|indeed|go ahead|certainly|fine|uh huh|why not|sounds good|do it|i agree|very well|positive|thats fine|that is fine|that works") or h(r"yes please|yes i do|yes i would|i would like that|i would love to|lets do it"):
        give("general_affirm",11 if n<9 else 6.8)
    if h(r"correct|right|confirm(?:ed|ation)?|that is it|you got it|you got that|exactly|precisely|true|that is what|you sure|is it so|is that so|really|certain about|did you say|is it true|did i hear|check again|that is the one|isnt it") and not h(r"right now|right away|right here|right there|turn right"):
        give("general_confirm",12 if n<10 else 7.8)
    if start(r"no|nope|nah|never|neither|not|negative|wrong|incorrect|false|absolutely not|certainly not|do not|please do not|i do not|i would not|dont|cannot|nothing|no way|of course not|i disagree") or h(r"not correct|not right|not what i|you are wrong|no thank|do not want|i said no|not really|no more"):
        give("general_negate",13 if n<8 else 7.5)
    if h(r"do not care|dont care|care less|not bothered|whatever|whichever|anything|any one|any of them|any will do|no preference|does not matter|doesnt matter|no matter|up to you|you (?:choose|decide|pick)|either|surprise me|it is all the same|makes no difference|never ?mind|do not mind|fine with me|no particular|not important|your choice|as you (?:wish|like)|not interested"):
        give("general_dontcare",15 if n<11 else 7.4)
    if h(r"well done|good job|nice (?:job|work|one)|good work|awesome|great|brilliant|excellent|amazing|fantastic|thank(?:s| you)?|cool|perfect|wonderful|beautiful|superb|impressive|incredible|clever|helpful|smart|appreciate|you are the best|good boy|good girl|good answer|good (?:one|for you)|that is good|nice|love it|congratulations"):
        give("general_praise",12 if n<9 else 7)
    if h(r"repeat|say (?:it |that |this )?again|once more|one more time|come again|pardon|missed that|go over|hear that again|what did you (?:say|just say)|speak again|last thing|say that|hear you|tell me again|can you rephrase|catch that|run that by me|could not hear"):
        give("general_repeat",15 if n<=10 else 12)
    if h(r"explain|clarify|elaborate|be more (?:specific|clear)|explanation|give me more|more details?|more information|tell me more|what did you mean|what do you mean|why did you|do not understand|do not get it|confus(?:ed|ing)|make sense|describe that|not understand|how so|why is that|how does that work"):
        give("general_explain",13.5 if not h(r"meaning of|word|concept|term|definition") else 9)
    if h(r"stop|cancel|abort|shut up|be quiet|enough|quit|terminate|halt|silence|exit|shut down|end (?:it|this|that)|turn off|switch off|leave me alone|go away|pause|cease|that is all|that will do|cut it out|finish|go to sleep|stand by|no more|stop listening"):
        give("general_commandstop",14 if n<7 else 9.5)
    if s in ("ok","okay","alright","all right","sure","fine","yes","yea","yeah","yep"):
        give("general_affirm",16)

    # Dates, clock, calendar and reminders.
    if h(r"date|day is it|day of (?:the )?(?:week|month|year)|what (?:is the )?day|current day|what day|which day|today is|day are we|days? (?:left|until|till|in|between|before|from)|week number|what year|what month|how long (?:till|until)|how many (?:days|weeks|months|hours|minutes)|leap year|calendar day|when is (?:christmas|easter|new year|thanksgiving|halloween|mothers day|fathers day|valentines|the next holiday)|what time|the time|current time|local time|time now|clock|time is it|time please|tell time|time and date|time do you have"):
        give("datetime_query",10)
    if h(r"time zones?|timezones?|time difference|time conversion|gmt|utc|pacific time|central time|eastern time|standard time|daylight (?:time|savings?)|hours (?:ahead|behind)|convert.*time|time in|time at|time over in|time is it (?:currently )?(?:there|in|over|at)|what time (?:will|would) it be in|what time is it now in|what is the time now in|local time (?:of|for)|time (?:is|would be|will be) (?:it )?(?:in|at)|time .* (?:in|at) (?:new york|london|paris|tokyo|china|india|america|canada|japan|australia|los angeles|california|uk|the uk|england)"):
        give("datetime_convert",16)
    if h(r"alarm(?:s| clock)?|wake (?:me|us|up)|wakeup|wake me up|waking (?:me|up)|get me up|snooze|timer|ring at"):
        q=ask or question or h(r"going off|scheduled|already|did i|set for|go off|active|enabled")
        if h(r"wake me|make sure|wake us|get me up|can you set|please set|set (?:an|a|my|the|another|new)|i need|i want|change|move|reset|reschedule|every day|set it|turn on|switch on") and not h(r"have i|did i|already|what time|is (?:the|my) alarm set"):
            q=False
        give("alarm_query" if q else "alarm_set",22)
        if cancel or off or h(r"do not wake|sleep in|stop ringing|unset|quiet|silence|do not go off"):
            give("alarm_remove",24)
    cal=h(r"calendar|appointments?|meetings?|reminders?|agenda|diary|schedules?|scheduled|plans?|events?|conference|tasks?|birthdays?|anniversary|remind|deadlines?|notify|notification|alerts?|reschedule|arrange a|invitation|invite|bookings?|availability|wake me|am i (?:free|busy)|do i have (?:anything|something)|what am i doing|what is going on (?:for me|today|tomorrow)|what do i have|anything planned|coming up|on my plate|pencil (?:me|in)")
    remind=h(r"remind (?:me|us)|set (?:up )?(?:a |the |my )?(?:reminder|appointment|meeting)|put .* calendar|add .* (?:calendar|schedule)|make (?:sure|a note)|let me know when|do not let me forget|alert me|schedule (?:a|an|my|the|some|another)|send (?:me )?(?:a )?reminder|set up|note down|remember to|remember that|notify me")
    if cal or remind or (timeword and h(r"i have (?:a|an)|am i|my day|do i have|i need to|i must|what is on|on for|free time")):
        q=h(r"do i|have i|did i|when|what|where|who|how many|tell|show|read|check|any|upcoming|coming|free|busy|today s|scheduled|planned|my next|list|details|time of|whens|which|is there|is my|is (?:my|there)|already|do we|schedule for")
        mutation=(create or h(r"set up|invite|reschedule|move|shift|change|put me down|schedule me|block|arrange|plan for|postpone|change|let me know|note|remember|mark")) and not q
        if not q and h(r"appointment|meeting|lunch|dinner|visit|conference|call|birthday") and (number or timeword):
            mutation=True
        score=19 if h(r"calendar|appointment|reminders?|agenda|diary|meetings?|scheduled|schedule|reschedule|remind|notify") else 12
        give("calendar_set" if mutation or remind else "calendar_query",21 if remind else score)
        if cancel and not h(r"wake|alarm") and (cal or remind):
            give("calendar_remove",22 if score>=19 else 16)

    # Messaging, contacts, social feeds and editable lists.
    contact=h(r"contacts?|address book|phone book|phonebook|contact list|address list|telephone book")
    address=h(r"addresses?|phone numbers?|telephone numbers?|mobile numbers?|cell numbers?|contact (?:info|details|information)|contact info|contact number|email id|number for|number of|number is|how (?:can|do) i (?:contact|reach)|contact details")
    mail=h(r"emails?|mails?|gmail|inbox|outbox|unread|messages?|mailbox|mailer|emailing|postbox|outlook|e mail|spam|correspondence|received|attachments?|texts?|voicemails?|incoming|sent folder|mailing")
    send=h(r"send|reply|respond|forward|inform|tell (?:him|her|them)|write|compose|draft|answer|deliver|email to|mail to|message to|say (?:hi|hello) to|wish .* (?:birthday|well)|let .* know|contact .+ about")
    addcontact=h(r"add|put|save|insert|include|store|new contact|enter|create|update|change|register|remember|keep|record|make (?:a )?new|append|take (?:a )?note")
    if mail or contact or address:
        give("email_query",17 if mail else 6)
        if address or contact:
            give("email_querycontact",19 if not h(r"number of (?:mails?|emails?|messages?|times|people|days|songs|hours)") else 14)
            if addcontact and not h(r"have i|how many|have you|did i|what is"):
                give("email_addcontact",24)
        if (send or start(r"email|mail|text|message") or h(r"(?:please|can you|could you|would you) (?:email|mail|text|message)")) and not h(r"did .+ (?:send|reply)|has .+ (?:sent|replied)|who (?:sent|wrote)|what .* (?:sent|received)|sent me|email from|mail from|message from|was (?:it|that) sent|show .* sent|when did|i (?:sent|received)"):
            give("email_sendemail",22 if mail else 12)
    if h(r"send .* to|let .* know|send him|send her|send them|reply to|write to|tell .* (?:that|i am|to meet)|text .* that|say .* to"):
        give("email_sendemail",14)
    if h(r"add .* (?:number|address|email)|save .* (?:number|address|email)|new (?:email )?contact|add contact"):
        give("email_addcontact",23)
    social=h(r"facebook|twitter|tweets?|tweeted|tweeting|retweet|instagram|social (?:network|media|sites?)|snapchat|status update|my (?:timeline|feed|wall)|timeline|followers|hashtags?|trending|whats ?app|linkedin|fb|pinterest|reddit|youtube|news ?feed|my status|my wall|friend requests?|direct messages?")
    posting=h(r"post|publish|share|tweet|retweet|write|send|put|upload|comment|reply|update|tag|tell|let .* know|broadcast|announce|complain|give feedback|change .* status|check in|status to|make a post|say .* on")
    if social or h(r"post (?:on|about|a|this|to|that|my|the)|new post|update (?:my )?status|share .* online|complain|feedback|let everyone know"):
        mutation=posting and not h(r"did .* (?:post|tweet)|what (?:did|is|are|has)|who|any (?:new )?(?:posts|updates|tweets)|show|read|check .* (?:account|status|tweets)|my last (?:tweet|post)|latest|trending|how many|who .* (?:posted|tweeted)|find|has .* (?:posted|tweeted)")
        give("social_post" if mutation else "social_query",24 if social else 18.5)
    if h(r"complaint|complain|bad service|customer service|give .* feedback"):
        give("social_post",19)
    listing=h(r"lists?|checklist|shopping|groceries|grocery|to do|todo|wish ?list|bucket list|things to (?:do|buy)|packing list|basket|shopping cart")
    if listing and not h(r"contact list|mailing list|play list|list of (?:emails?|contacts?|songs?|artists?|movies?|films?|restaurants?|events?|concerts?|trains?|appointments?|meetings?|reminders?)"):
        explicit=h(r"my .*list|my lists?|the .*list|shopping|grocery|groceries|checklist|to do|todo|wish list|cart|bucket list|new list|a list|empty list|the list|from .*list|to .*list|on .*list|in .*list")
        score=22 if explicit else 8
        if h(r"do i have|what|show|read|tell|check|which|is there|how many|do we have|list my|find|anything|have i|did i") or not create:
            give("lists_query",score)
        else:
            give("lists_createoradd",score)
        if h(r"add|create|make a list|put .* on|include|append|start a list|i need|write|need to (?:buy|get)|new list") and not h(r"what .* (?:add|put)|did i|have i"):
            give("lists_createoradd",23 if explicit else 12)
        if cancel or h(r"take .* (?:out|off|from)|check off|cross out|cross off|done with|mark .* done|finished|empty|clean up|i (?:bought|got|have bought)|already (?:bought|got)|get .* off"):
            give("lists_remove",24 if explicit else 14)

    # Device actions.
    appliance=h(r"wemo|we mo|belkin|switch(?:es)?|sockets?|outlets?|plugs?|power|devices?|appliances?|heaters?|air condition(?:er|ing)|fan|aircon|kettle|oven|microwave|tv|television|dishwasher|washing machine|iron|electricity|thermostat|ac|ac unit|stove|stereo|projector|machine|sprinklers?")
    if (on or off or h(r"turn|toggle|start")) and (appliance or h(r"turn (?:it )?(?:on|off)|switch (?:it )?(?:on|off)")):
        give("iot_wemo_off" if off else "iot_wemo_on",21 if h(r"wemo|we mo|belkin|sockets?|outlets?|plugs?") else 13)
    if h(r"clean|cleaning|cleaner|cleaners|vacuum|vacuuming|hoover|roomba|irobot|robot|robovac|sweep|sweeping|mop|mopping|dust|carpet|tidy|dirty|floors?"):
        give("iot_cleaning",19 if h(r"vacuum|hoover|roomba|cleaner|sweep|mop|clean the|clean my|cleaning|carpet|floors?") else 12)
    if h(r"coffee|coffees|coffeemaker|cappuccino|latte|espresso|mocha|brew|brewing|nespresso|caffeine|cup of tea|coffee pot|americano"):
        give("iot_coffee",21 if h(r"coffee (?:maker|machine|pot)|brew|brewing|make me|prepare") else 14)
    color=h(r"colou?rs?|blue|red|green|purple|violet|pink|yellow|orange|white|magenta|turquoise|gold|rainbow|warm|cool|mood|romantic|change|different|scene|hue")
    dim=h(r"dim|dimmer|dimming|darken|softer|less|lower|reduce|decrease|down|too bright|low|darker|dull|tone down|soften|fainter|fifty percent|half|minimum|dimming")
    bright=h(r"more light|bright|brighter|brighten|lighten|more brightness|raise|full|higher|maximum|max|increase|too dark|light up|up|stronger|hundred percent")
    if light or h(r"dim|dimmer|brighten|too dark|too bright|make it (?:dark|brighter|darker|blue|red|green|purple|yellow|pink)|change the colou?r|dark in here|need more light"):
        give("iot_hue_lighton",16)
        if bright:
            give("iot_hue_lightup",19)
        if dim:
            give("iot_hue_lightdim",20)
        if h(r"dark in here|too dark|need (?:some|a) light") and not light:
            give("iot_hue_lighton",20)
        if color and not h(r"brightness|dimmer|dim|brighter|increase|decrease|raise|lower") and not (on or off):
            give("iot_hue_lightchange",20.5)
        if h(r"colou?r|red|green|blue|orange|pink|yellow|purple|violet|rainbow") and h(r"to|into|change|make|set|switch"):
            give("iot_hue_lightchange",21.5)
        if off or h(r"darkness|lights out|go dark|make .* dark|lights off"):
            give("iot_hue_lightoff",22)
        elif on and not (dim or bright or h(r"colour|color")):
            give("iot_hue_lighton",21)
    mute=h(r"mute|unmute|muted|silent|silence|shut up|be quiet|quiet please|no sound|stop talking|dont speak|stop speaking|hush|do not speak|no noise|zip it")
    lower=h(r"quieter|quiet|softer|lower|softly|down|less|decrease|reduce|low|so loud|too loud|turn it down|not so loud|loud in here|minimum")
    higher=h(r"louder|loud|higher|increase|amplify|raise|pump|boost|maximum|max|up|turn it up|too quiet|speak up|not hear|barely hear|can barely|unmute|full blast|more volume")
    if not light and (audio or h(r"volume|quieter|louder|turn (?:it|that) (?:up|down)|speak (?:up|softly|loudly)|quiet down|be (?:quiet|loud)|speak louder|can not hear|cannot hear|crank it|pump it up|too loud|too quiet")):
        if higher or h(r"volume|unmute|crank|not loud enough"):
            give("audio_volume_up",22)
        if lower and not h(r"too quiet|not loud enough"):
            give("audio_volume_down",22.5)
        if mute and not h(r"unmute") or h(r"volume (?:to )?(?:zero|0|off)|sound off|turn off .*sound"):
            give("audio_volume_mute",23)
    if h(r"mute|silence|silent mode|no sound|stop talking|stop speaking|hush|be silent"):
        give("audio_volume_mute",16)
    if h(r"unmute|sound back on"):
        give("audio_volume_up",18)

    # Media and entertainment.
    if play or track or category:
        give("play_music",13 if track or category else 9)
    if (track or category) and (ask or question) and not h(r"play |play|listen|put on|hear some"):
        give("music_query",15)
    if h(r"who (?:is )?(?:sings|singing|sang|composed|performs|performed|wrote|recorded|made|plays)|name of (?:this|the) (?:piece|artist|band|record|song|tune|track)|what is (?:currently )?playing|playing (?:now|right now)|what is this song|what (?:artist|song|band|music|track)|who is (?:the|this) (?:artist|singer)|which (?:artist|band|song|album)|when .* (?:song|album|released)|song (?:is|by)|lyrics|what am i listening|what is on now|who is this by|what is this called|who is playing|what genre"):
        give("music_query",19 if not h(r"play|put on|i want to hear") else 11.5)
    liked=h(r"like|love|dislike|hate|enjoy|loved|liked|prefer|favourites?|favorites?|thumbs (?:up|down)|awesome|amazing|best|great|terrible|annoying|awful|good song|good music|sucks|bad song|boring|cool|rate|rating|do not want to hear|never play|do not play|dont play|tired of|cannot stand|more like this")
    if ((track or category or h(r"playing|this one|i like this|like it|love this|hate this|i hate it|sounds good")) and liked) or h(r"my (?:favorite|favourite)|thumbs (?:up|down)|more like this|i (?:love|like|dislike|hate) (?:this|it)|never play|do not play|add .* (?:favourites?|favorites?)|like what .*playing"):
        give("music_likeness",18 if not h(r"play (?:my|some|a|the)|listen to|play .*like|put on|play me|give me|your favourite|your favorite|song (?:would|should)") or neg else 10)
    if h(r"shuffle|random(?:ize|ise|ly)?|bass|treble|equalizer|equaliser|stereo mode|repeat mode|loop|music settings?|change the (?:music|song|track)|next (?:song|track)|previous (?:song|track)|skip|playlist settings|replay mode|playback|play mode|repeat all|repeat one|mix up") or ((track or category) and h(r"mode|repeat|replay|settings?|adjust|change|mix|play in order|continuously|again and again|start over|in a row")):
        give("music_settings",20)
    if h(r"playlists?|play list") and h(r"add|create|new|delete|remove|move|edit|save|put .* (?:to|in|on)|update|manage|organize|rearrange"):
        give("music_settings",20)
    if h(r"audio ?books?|audible|e ?book|chapters?|novels?|story|stories|reading|read (?:out|aloud|to me|me)|continue (?:the|my|where)|where (?:we|i) left off|kindle|bedtime") or (h(r"book|books") and h(r"play|read|listen|resume|continue|author|finish|hear|open|my book|last book|start|back to")):
        give("play_audiobook",22 if h(r"audio ?books?|audible|chapters?|novel|bedtime|kindle|read .* book") else 13.5)
    if h(r"games?|gaming|xbox|playstation|chess|checkers|tic tac toe|tictactoe|scrabble|solitaire|poker|blackjack|uno|monopoly|trivia|hangman|sudoku|quiz|video game|play with me|rock paper scissors|racing game|play cards|board game"):
        give("play_game",22 if play or h(r"trivia|chess|poker|quiz|sudoku|solitaire|tic tac toe") else 12)
    if h(r"pod ?casts?|podcasting|episodes?|last show|latest show|last episode|series of|serial podcast"):
        give("play_podcasts",22 if h(r"pod ?casts?|podcasting") else 16)
    if h(r"radio|fm|am radio|broadcasting|tune (?:to|in)|bbc [a-z0-9]+|iheart|airwaves?|radio stations?|npr|on air|listen live|frequency") or (play and h(r"stations?|channel|bbc")):
        give("play_radio",21 if play or h(r"radio|fm|am radio|tune to") else 14.5)
    if h(r"news|headlines?|current affairs|bulletins?|whats new|what is new|updates?|latest developments?|what is happening|what is going on|latest reports?|report on|breaking|current events|newsworthy|today in|sports scores?|scores? (?:of|for)|football scores?|today s top|in the world|the latest (?:on|about|from)|anything new"):
        give("news_query",18 if h(r"news|headlines?|current affairs|the latest on|the latest about|current events") else 10)

    # Money, arithmetic and weather.
    money=h(r"currenc(?:y|ies)|exchange rates?|foreign exchange|forex|euros?|pounds?|dollars?|cents?|quid|rupees?|pesos?|yen|yuan|francs?|rubles?|roubles?|sterling|eu|usd|gbp|aud|inr|cad|jpy|eur|british pounds?|us money|exchange .+ to|how much .* worth in|worth of .+ in|convert .* to")
    if money:
        give("qa_currency",19 if h(r"exchange|currency|currencies|convert|dollars? (?:to|in)|euros? (?:to|in)|pounds? (?:to|in)|sterling|forex|rate (?:for|of)|rupees?|yen|pesos?|gbp|usd") else 11)
    if h(r"stocks?|shares?|stockmarket|market (?:price|value|index|cap)|trading|trade at|closing price|wall street|nasdaq|ftse|dow jones|s p|dividends?|ticker|price of (?:apple|google|microsoft|amazon|facebook|tesla)|how (?:is|are) (?:apple|google|tesla|amazon|my investments|the markets) doing|company worth"):
        give("qa_stock",21)
    if h(r"plus|minus|multipl(?:y|ied|ication)|subtract|divid(?:e|ed|ing)|division|add up|sum of|product of|square root|squared|cubed|power of|calculate|comput(?:e|ation)|calculator|percent(?:age)?|fraction|remainder|factorial|maths?|arithmetic|equals|equation|logarithm|cosine|sine|tangent|difference between") or (number and h(r"times|add .+ (?:to|and)|take away|over|by|and .* make|reduce .* by|half of|double|how much is [0-9]+")):
        give("qa_maths",18 if number or h(r"square root|divide|calculator|calculate|maths?|arithmetic|equation|plus|minus") else 8)
    if h(r"weather|weathers|forecast|temperature|temp|degrees?|sunshine|sunny|rains?|raining|rainy|snow(?:y|ing|fall)?|sleet|storms?|stormy|thunder|wind|windy|humidity|humid|precipitation|thunderstorm|tornado|umbrella|cloud(?:s|y)?|hurricane|frost|freezing|cold|hot|warm|jacket|coat|shorts|sunrise|sunset|hail|outside|uv index|climate|fog(?:gy)?|highs? and lows?|what .* wear|how is it out|nice out|celsius|fahrenheit"):
        give("weather_query",20 if h(r"weather|forecast|temperature|rains?|raining|rainy|snow(?:ing|y)?|degrees|windy|umbrella|sunny|storm|sunshine|humidity|cloudy") else 13.5)

    # Meals, deliveries and recommendations.
    food=h(r"food|eat|eating|hungry|dinner|lunch|breakfast|pizza|chinese|indian|italian|thai|mexican|kebab|sushi|chicken|burgers?|sandwich(?:es)?|pasta|noodles|curry|fries|chips|steak|mcdonalds|kfc|salad|meals?|snack|drinks?|dessert|dominos|pizza hut|tacos?|fish|bacon|pancakes?|bread|cake|soup|eggs?|rice|cheese|potatoes")
    delivery=h(r"take ?away|take ?out|deliver(?:y|ies|ed|ing)?|delivery time|orders?|ordered|ordering|pick ?up|bring .*food|send .*food|deliveroo|just eat|uber eats|grubhub|doordash")
    restaurant=h(r"restaurants?|pizza (?:place|shop)|diner|cafes?|coffee shops?|pubs?|bars?|eatery|fast food|coffee place|bistro")
    if h(r"recipes?|cook(?:ing|books?)?|ingredients?|bake|baking|oven|prepare|boil|roast|fry|seasoning|how (?:do|can|to|should) (?:i |you )?(?:make|prepare)|how (?:do|can) (?:i|you) (?:make|prepare)|directions for making") and (food or h(r"recipes?|cook(?:ing|book)?|ingredients?|bake|baking|boil|roast|fry")):
        give("cooking_recipe",22)
    local=h(r"nearby|nearest|near me|around (?:here|me)|close to|in (?:town|my area|the area)|local|any good|best places?|places? to|where (?:can|should|do|could) (?:i|we)|suggest|recommend(?:ations?)?|good place|find me|somewhere|interesting places?")
    if restaurant or local or h(r"places to visit|parks?|gas station|hotel|museums?|attractions?|sightseeing|landmarks?|supermarket|shopping mall|coffee shop|grocery store|places of interest"):
        give("recommendation_locations",16.5 if restaurant or h(r"places? to|where .*eat|places? of interest|places? to visit|pubs?|hotels?|nearest|nearby|around here|near me|landmarks?|attractions?|museums?") else 8)
    if h(r"events?|concerts?|festivals?|exhibitions?|gigs?|shows?|activities|fun things|something to do|things (?:i can|to) do|happening|going on|what .* do .* tonight|what .* do .* weekend|what .* do .* town|what is on|what can (?:we|i) do|where .* go .* tonight|live music|theater|theatre|entertainment|plans for tonight|go out|fun tonight"):
        give("recommendation_events",17 if local or timeword or h(r"concert|festival|events|gigs|activities|exhibition|live music|what can we do") else 10)
        if h(r"my (?:calendar|next|upcoming|events?|plans?)|do i have|am i|my agenda|have i|planned for me|i have|set up|add .*event"):
            give("calendar_set" if create and not ask else "calendar_query",19.5)
    if h(r"movies?|films?|cinema|theaters?|theatres?|playing at|netflix|box office|show ?times?|showing|screening|on tv|television shows?|what .* watch|something to watch|watch tonight|new releases?|movie tickets?"):
        give("recommendation_movies",19 if not h(r"who (?:acted|played|starred|directed|was in)|cast of|how many|when was|who is") else 8.5)
    if delivery or (food and h(r"get me|i want|can i get|buy|bring me|have a|send me|to go|dinner tonight|i would like|i feel like")):
        placing=h(r"order|place (?:a|an|my)|get (?:me|us)|buy|send|bring|want|would like|i need|i will have|can i get|have .* delivered|book|call .* for|lets have|deliver .* to|can you get|can we get")
        checking=h(r"my order|ordered|status|on (?:its|the) way|how long|when|where|who|time|arrival|arrive|coming|how much|have .* yet|has .* been|do .* deliver|does .* deliver|can .* deliver|is .*ready|is .*here|is there|what .*available|check|track|nearby|open|menu|options?|available|can i order|still waiting")
        give("takeaway_order" if placing and not checking else "takeaway_query",21 if delivery else 15)

    # Public transit, fares, cabs and traffic.
    transport=h(r"trains?|buses?|rail|rails|railways?|railroad|tube|subway|metro|trams?|ferries|flights?|planes?|transport(?:ation)?|transit|stations?|bus stop|platforms?|airport|routes?|journey|travel|departures?|depart|timetable|time table|arrivals?|arrival time|schedule .* from|directions?|how (?:can|do|will|would) (?:we|i) get|how (?:long|far) .* (?:to|from)|get from|way to|driving|navigate|ride to")
    ticket=h(r"tickets?|passes|train pass|reservations?|reserve|book(?:ing)?|return fare|one way|round trip|buy a seat|seat on|bus pass")
    if transport:
        give("transport_query",18 if h(r"trains?|buses?|rail|flights?|tube|tube station|subway|metro|trams?|directions?|train station|commute|how .* (?:get to|get from)|time table|timetable") else 12.5)
    if (ticket and (transport or h(r"tickets?|two way|one way|return ticket"))) or (transport and h(r"buy me|can you book|make a reservation|purchase|get me a (?:seat|ticket)|how much .*fare|cost of")):
        give("transport_ticket",20 if not h(r"cinema|movies?|concert|theat(?:re|er)|show|festival|booking a table") else 12)
    if h(r"taxi(?:cab)?s?|cabs?|uber|lyft|ride share|rideshare|pick me up|pick us up|call me a car|book (?:me )?a ride|order (?:me )?a car|get me a ride|hire a car|car service|car to pick"):
        give("transport_taxi",24)
    if h(r"traffic|congestion|rush hour|road (?:work|works|block|closures?|conditions?)|roadworks|roads?|accidents?|highway|freeway|motorway|delays?|jams?|busy on|driving conditions|clear on|drive (?:to|from)|busy .* road|commute|how long .* get (?:home|to work)|car (?:journey|ride)"):
        give("transport_traffic",22 if h(r"traffic|roadworks|congestion|jams?|rush hour|accidents?|road conditions|driving conditions") else (11 if transport and h(r"train|bus|plane|flight") else 15))
    # Explicit conflict handling for shared verbs.
    if h(r"alarm|wake me") and h(r"stop|snooze|remove|delete|cancel|turn off|switch off"):
        give("alarm_remove",25)
    if h(r"alarm") and h(r"what .* alarms?|how many|what time .*alarm|alarm .* set for|any alarms?|is .* alarm set|do i have|check .*alarm|list .*alarms?") and not cancel:
        give("alarm_query",24)
    if h(r"change .*time|set .*time") and h(r"alarm") and not cancel:
        give("alarm_set",24.5)
    if h(r"lights?|lamps?|hue") and h(r"turn on|lights on|switch on|put on|turn .* on|switch .* on") and not h(r"change|dim|brighten|brightness"):
        give("iot_hue_lighton",23)
    if h(r"lower|turn down|raise|turn up|decrease|increase|louder|quieter") and h(r"volume|sound") and not mute:
        give("audio_volume_down" if lower else "audio_volume_up",25)
    if h(r"repeat|shuffle") and h(r"songs?|music|tracks?|playlist|playback|album|artist"):
        give("music_settings",23)
    if h(r"repeat .* said|repeat (?:this|that|it)|repeat (?:your|the last) (?:word|sentence|message|answer|phrase)|say .* again|what was that|say again|say it again"):
        give("general_repeat",20)
    if h(r"stop playing|stop (?:all|the )?(?:music|song|podcast|radio)|turn .* music off|turn off (?:the |my )?(?:music|radio)|stop it|stop that|do not continue|stop now"):
        give("general_commandstop",23)
    if h(r"play .* (?:music|song|artist|album|band|tracks?|playlist|spotify)|play some|put on .*music|music by|listen to .*music") and not h(r"do not play|shuffle|repeat|random|again and again|podcast|radio|audio book|audiobook|next|previous|games?"):
        give("play_music",19.5)
    if h(r"what .* playing|who .*singing|song is this|what .* song|who sings|what .* listening to|what .* called") and not h(r"movie|theatre|cinema|film|play in|is playing at") and track:
        give("music_query",20.5)
    if h(r"add .* (?:list|cart)|put .* (?:list|cart)|include .* list") and not (contact or h(r"play ?list")):
        give("lists_createoradd",23.5)
    if h(r"do not (?:care|mind)|does not matter|not important|no preference"):
        give("general_dontcare",19.5)
    if h(r"no thank|not (?:true|correct|right)|no that is|you (?:are|got it) wrong"):
        give("general_negate",18)
    if h(r"send .* email|email .* (?:saying|about|to tell|and say)|reply .* (?:email|message)|forward .* (?:email|message)|send .* message"):
        give("email_sendemail",23)
    if not (contact or mail) and h(r"number of|address of") and not h(r"phone|telephone|mobile|email|contact|cell|street"):
        out["email_querycontact"]=0.
        give("qa_factoid",8)
    return out

def predict(lines):
    def choose(row):
        values=scores(row)
        return max(values,key=values.get)
    return [choose(row) for row in lines]

