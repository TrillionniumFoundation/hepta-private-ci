"""New positive anchors and service exclusions. First 20 event locations are read-only."""
import re
from turn_events import ROWS as SOURCE, KEYS as OLD, RX as BASE_RX
KEYS=["cal_anchor","clock_anchor","service_switch","new_set","ask_time","echo","copula","consent","danger"]+OLD
ROWS=SOURCE+[
("cal_anchor",12,r"calendar|agenda|personal schedule|my schedule|my planner|block off time|put (?:it |that )?on my schedule"),
("cal_anchor",8,r"(?:add|create|make|schedule|put|enter|set up|plan|book) (?:me |a |an |the |this |my |new |another |some )*(?:meeting|event)\b|meeting with|meet with"),
("cal_anchor",-9,r"event tickets?|tickets? (?:for|to)|buy tickets?|hair appointment|dental appointment|doctor appointment"),
("clock_anchor",12,r"alarms?|wake me|wake up call|wake us|wake up (?:at|by|before)|woken up|wake (?:him|her)|morning wake up"),
("clock_anchor",8,r"i (?:need|have|want) to (?:wake|get) up|to get me up|awaken me|wake up tomorrow|i need waking"),
("clock_anchor",-12,r"fire alarm|security alarm|car alarm|smoke alarm|alarm system|alarm clocks? for sale"),
("service_switch",10,r"search for|find me|reserve (?:me |a )|buy|need (?:a |an )?(?:ride|cab|taxi|flight|train|room)|book (?:me |a |an |the )?(?:trip|bus|restaurant|ticket|hotel|flight)|check the weather|make (?:me |a )?reservation|change the subject"),
("new_set",10,r"make (?:a|an|me)|create|set up|add|put|include|new alarm|new event|log|set (?:an|a|my|the)|save|wake (?:me|us)|please schedule|need to (?:wake|get) up|alarm for"),
("ask_time",12,r"(?:which|what|when|how many|any) (?:of |are |is |time |my |the |existing |other |upcoming )*(?:alarm|alarms|events|meetings)|when (?:is|are|will)|show (?:me )?(?:my|the)|list|already (?:set|have)|do i have|i have set|i ve set|existing alarms?|read (?:me )?(?:the |my )?alarms?|what time (?:is|are|did|does)|am i free|do i (?:currently )?have"),
("echo",10,r"confirm|verify|to be (?:clear|sure)|just to|correct|right|is (?:that|this) (?:it|ok|okay|good|fine|true|what)|does (?:that|this|it)|have i got|to make sure|please check|do i have (?:it|that|this)|would that work|acceptable|sound good"),
("copula",9,r"you want|you need|you are (?:asking|looking|requesting)|you d like|you would like|should i|shall i|am i to|can i go ahead|i (?:will|am going to|can) (?:set|add|schedule|create)|i ll (?:set|add|schedule|create)"),
("consent",11,r"yes|yep|yeah|yup|indeed|certainly|absolutely|sure|ok|okay|all right|alright|correct|right|that s it|that is it|exactly|great|perfect|good|go ahead|do it|please do|looks fine|that works|fine|proceed|that s true|you got|is true|affirmative|that is it|that will work|sounds good|please continue"),
("danger",12,r"no|nope|wrong|dont|not|never|actually|instead|cancel|change|stop|wait|different|rather|another time|except|just kidding|ignore that|mistake|incorrect|disagree|only if|unless|hold off|hold on"),
]
ORDER={k:i for i,k in enumerate(KEYS)}
RX=BASE_RX+[re.compile(r"\b(?:"+row[2]+r")\b") for row in ROWS[len(SOURCE):]]


def lookup(t):
    return tuple(i for i,pat in enumerate(RX) if pat.search(t))


def table():
    w=[[0]*len(KEYS) for _ in ROWS]
    for i,(name,v,_) in enumerate(ROWS):
        w[i][ORDER[name]]=v
    return w
