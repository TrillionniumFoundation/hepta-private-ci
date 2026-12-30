"""Independent event definitions for a dialogue role. Natural time values are not state IDs."""
import re

KEYS="alarm calendar unrelated create get prompt confirm offer done yes no amend final unsure".split()
ORDER={name:i for i,name in enumerate(KEYS)}
ROWS=[
("alarm",11,r"alarms?|alarm clock|wake up call|wake me|wake us|wake up at"),
("alarm",8,r"be woken|need to get up|awaken me|buzz me|wake up in the morning"),
("calendar",11,r"calendar|appointments?|meetings?|events?|schedule book|agenda"),
("calendar",8,r"block (?:off|out) time|add (?:it|that|this) to my schedule|availability|am i free"),
("unrelated",12,r"flights?|planes?|trains?|bus(?:es)?|cabs?|taxis?|rides?|uber|lyft|tickets?|reservation|booking|hotels?|movies?|theater|theatre|cinema|restaurants?|dinner reservation|table for|doctors?|dentists?|cars?|apartments?|banks?|balance|transfer|weather|forecast|attractions?|salons?|haircuts?|sports?|rental|account|concerts?|museums?|places? to (?:eat|visit)|shows?|directions?|find a house|homes? for|tourist|payments?|trips?|service provider"),
("unrelated",10,r"order food|play some|send (?:a|an|my)|message|music|songs?|reserve a|reserve the|find me a|search for a|book me a|train station|pick me up|drop me off"),
("create",10,r"create|set|add|make|new|schedule|put|plan|arrange|insert|record|place|set up|register|start|book|organize|mark|save|want an alarm|need an alarm|wake me|wake us|wake up at|set one|woken|make sure i (?:wake|get) up"),
("create",7,r"need to get up|alarm for|meet with|put it on|have to get up|alarm at|appointment for|event for"),
("get",11,r"find|list|show|read|display|check|tell me|look up|retrieve|fetch|how many|what time|which|when is|when are|any alarms|my alarms"),
("get",9,r"already|do i have|are there|is there|have i|what are|what alarms|what s on|anything on|am i free|available times?|what is on|how about my"),
("prompt",11,r"what (?:date|time|day|should|would|do|shall|will)|when|for what|which day|what name|what title|tell me (?:the|a)|what is the name|what s the name|call it|name it|what to call|what (?:is|are) you|could you give"),
("confirm",11,r"confirm|is (?:that|this|it) (?:all |information |everything |still )?(?:correct|right|okay|ok|accurate|fine|good)|is (?:that|this) so|does (?:that|this|it) (?:sound|look|seem|work)|make sure|have (?:i|we) got|did i get|please verify|you want me to|you would like (?:me|to)|shall i|should i|can i (?:go ahead|proceed)|is everything (?:ok|right|correct)|right$|correct$"),
("confirm",8,r"you (?:want|need|are looking)|you d like|may i|going to|to be sure|go ahead and|to check|is this what|is that what|do i have"),
("offer",12,r"would you (?:also )?like me to|do you want me to|can i (?:also )?help|interested in|anything else|something else|do you (?:also )?need|how else|what else|what can i do|another (?:request|thing)|can i assist|is there (?:anything|something)"),
("done",12,r"successfully|i have (?:set|made|added|placed|scheduled|created)|i ve (?:set|made|added|placed|scheduled|created)|has been|have been|all set|is now|is set|is scheduled|was able to|it s set|it is set|went through|completed|done|created your|added to|set your alarm|will go off|will wake you|is added|is on your calendar"),
("yes",11,r"yes|yeah|yep|yup|indeed|absolutely|correct|right|sounds (?:great|good|fine|perfect)|looks (?:great|good|fine|perfect)|sure|ok|okay|alright|all right|please do|go ahead|please proceed|perfect|that works|that will work|fine|exactly|affirmative|you got it|that s it|that is it|that s the one|that is good|great|you can|i confirm|that s good|you may|please continue"),
("no",12,r"no|nope|incorrect|wrong|dont|do not|not|isnt|is not|cancel|stop|never mind|nevermind|actually|rather|instead|hold on|wait|change"),
("amend",10,r"instead|change|switch|make it|correction|sorry|meant|different|actually|rather|wrong|not|no|move it|later|earlier|how about"),
("final",10,r"thanks|thank you|that s all|thats all|that is all|nothing else|no more|bye|goodbye|good bye|have a (?:good|nice)|all i (?:need|needed)|no further"),
("unsure",10,r"or|if|maybe|not sure|not yet|hold on|wait|might|whether|could be"),
]
RX=[re.compile(r"\b(?:"+row[2]+r")\b") for row in ROWS]


def table():
    w=[[0]*len(KEYS) for _ in ROWS]
    for i,(label,value,_) in enumerate(ROWS):
        w[i][ORDER[label]]=value
    return w


def lookup(t):
    return tuple(i for i,pat in enumerate(RX) if pat.search(t))
