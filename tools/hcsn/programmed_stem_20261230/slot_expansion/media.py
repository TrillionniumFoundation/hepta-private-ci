"""Class-specific span grammars, avoiding catalogs of individual works and performers."""
import re
from .field import CUT, MASK, phrase, trim
from .context import temporal, NUMBER, WHEN
from .lexicon import SCREEN, WORK, MUSIC, GENRE


def cut(x,a,b,left='',right=''):
    a,b = trim(x.text,a,b)
    if left:
        m = re.match(left,x.text[a:b])
        if m:
            a+=m.end()
    if right:
        m = re.search(right+r'$',x.text[a:b])
        if m:
            b = a+m.start()
    return trim(x.text,a,b)


def rate(x):
    matches = list(re.finditer(rf"(?<!\w){NUMBER}(?!\w)",x.mask,re.I))
    for m in matches[:]:
        if re.search(r"\b(?:out of|(?<!rating )(?<!score )of)\s*$",x.text[:m.start()],re.I):
            x.propose('best_rating',*m.span())
    x.lex({'rating_unit':'stars|points'},lower=True)
    matches = list(re.finditer(rf"(?<!\w){NUMBER}(?!\w)",x.mask,re.I))
    if not matches:
        return
    def worth(m):
        before,after = x.text[:m.start()],x.text[m.end():]
        return (int(bool(re.match(r'\s+(?:out of|of \d|stars?|points?|rating|start)\b',after,re.I))),
                int(bool(re.search(r"\b(?:score of|rating of|give|a)\s+$",before,re.I))),m.start())
    score = max(matches,key=worth)
    x.propose('rating_value',*score.span())
    x.lex({'object_select':'this current|current|this','object_part_of_series_type':'series|saga|chronicle',
           'object_type':'novel|album|textbook|book|essay'},lower=True)
    # Titles follow a rating introduced with 'to', or precede a trailing rating.
    for a,b in x.remains():
        a,b = cut(x,a,b,r"(?i)^(?:i would |please )?(?:(?:give|mark|rate)\b\s*)?")
        a,b = cut(x,a,b,r"^(?:(?:rating|start|stars?|points?) )?(?:to )?(?:the |my )?",
                  r"(?:\s+(?:should get|deserves|for a rating))?(?:\s+a)?(?:\s+(?:rating|score) of)?")
        if a>=b:
            continue
        s = x.text[a:b]
        if s.lower() in {'a','the','of','out of','to','my','for a rating','rating','star','start','score','a rating of',
                          'a score of','rating to','to the','rating of','should get','deserves','out of a'}:
            continue
        if s[0].isupper() or len(s.split())>=2 or s[0].isdigit():
            x.propose('object_name',a,b,'position')


def creative(x):
    a,b = cut(x,0,len(x.text),
              r"(?i)^.*?\b(?:look up and find|find|fine|get|search|locate|look(?:ing)? for|look up|watch|see|need)"
              r"(?:\s+(?:me|for))?\b",r"(?i)(?:,\s*)?please(?: search)?")
    a,b = cut(x,a,b,r"^(?:the |a |an )?")
    a,b = cut(x,a,b,r"(?i)^(?:(?:creative )?works?\b(?: associated with)?|creative works?\b)?")
    if a>=b:
        return
    types = [m for m in phrase(WORK).finditer(x.text[a:b]) if m.start()==0 or m.end()==b-a]
    if types:
        def rank(m):
            common = m[0][0].islower() or m[0].startswith('TV ')
            return common,len(m[0]),m.start()
        m = max(types,key=rank)
        if m.end()-m.start()<b-a:
            x.propose('object_type',a+m.start(),a+m.end(),'lexicon')
            if m.start()==0:
                a+=m.end()
            else:
                b = a+m.start()
    a,b = cut(x,a,b,r"^(?:called |named |titled |for |of |with the (?:name|title)(?: of)? |the )?")
    x.propose('object_name',a,b,'position')


def screening(x):
    temporal(x)
    x.lex(SCREEN,lower=True)
    # A proper venue ending is a stronger boundary than a generic movie title.
    venue = r"\b(?:theatres?|theaters?|cinemas?|company|group|entertainment|corporation|cineplex|multiplex)\b"
    for m in reversed(list(re.finditer(venue,x.mask,re.I))):
        if m[0][0].islower() and m[0].lower() not in ('theatres','theaters','cinemas'):
            continue
        prefix = x.mask[:m.start()]
        edges = list(re.finditer(r"(?:\b(?:at|in|for|of|show me|find)\s+(?:(?:the|my favorite)\s+)?|\x00\s*)",prefix))
        if not edges:
            continue
        start = edges[-1].end()
        if start<m.start() and not x.text[start].isupper() and m[0][0].isupper():
            continue
        x.propose('location_name',start,m.end(),'position')
    x.regex('object_type',r'(?<=\\d)(?:movie times|movie schedules?|times|schedule)\\b',flags=0)
    for m in re.finditer(r"\b(?:can|may|could|should)\s+(I)\b",x.mask,re.I):
        x.hide(*m.span(1))
    for a,b in x.remains():
        a,b = trim(x.text,a,b)
        if a>=b:
            continue
        s = x.text[a:b]
        # Distinguish capitalized names from the lower-case grammatical context.
        words = list(re.finditer(r"[^\W_]+(?:[-'’][^\W_]+)*",s))
        content = [m for m in words if (m[0][0].isupper() or m[0][0].isdigit()) and
                   not (m.start()==0 and a==0 and m[0].lower() in
                        {'the','what','what\'s','is','can','find','fine','give','i','check','where','when','show','will','may'})]
        if content:
            first,last = content[0],content[-1]
            left,right = a+first.start(),a+last.end()
            if re.search(r'\b(?:theatres?|theaters?|cinemas?|company|group|entertainment|corporation|cineplex|multiplex)\b',
                         x.text[left:right],re.I):
                slot = 'location_name'
            elif re.search(r'\b(?:at|in)\s+(?:the\s+)?$',s[:first.start()],re.I):
                slot = 'location_name'
            elif re.search(r'\bfor\s+(?:the\s+)?$',s[:first.start()],re.I) and re.search(r'\bfor only\b',s[last.end():],re.I):
                slot = 'location_name'
            else:
                slot = 'movie_name'
            x.propose(slot,left,right,'case')
        else:
            m = re.search(r'\b(?:see|playing|showing|with|for|is|shows)\s+(.+?)(?:\s+(?:playing|showing|at|in|near))?$',s,re.I)
            if m and m[1].strip().lower() not in ('this','a','any','the','to me','foreign','only','a list of','me','there','a movie'):
                x.propose('movie_name',a+m.start(1),a+m.end(1),'residual')


def add(x):
    text = x.text
    action = re.search(r'\b(?:add|put|have|insert|include|append)\b',text,re.I)
    offset = action.end() if action else 0
    split = list(re.finditer(r'\s(?:to|onto|in|into)\s+',text[offset:],re.I))
    if split:
        def priority(m):
            left,right = text[:offset+m.start()],text[offset+m.end():]
            return (int(bool(re.match(r"(?:my|the|playlist|[\w-]+['’]s)\b",right,re.I))),
                    int(m[0].strip().lower()=='onto'),-int(left.endswith('needs')),m.start())
        join = max(split,key=priority)
        left = (offset,offset+join.start())
        right = (offset+join.end(),len(text))
    elif action and action.start()>0:
        right = cut(x,0,action.start(),r"(?i)^(?:to|onto|for)\s+(?:the )?",r"(?i)(?:please|can you)")
        left = (offset,len(text))
    else:
        return
    a,b = cut(x,*right,r"^(?:the )?",r"(?:\s+(?:playlist|soundtrack))?(?:\s+under my name)?")
    credit = re.search(r"\s+list (?:of )?(?:the )?works of\s+(.+)$",text[a:b],re.I)
    if credit:
        left = a+credit.start(1),a+credit.end(1)
        b = a+credit.start()
    owner = re.match(r"(?i)(?:my|[\w-]+['’]s)\b",text[a:b])
    if owner:
        x.propose('playlist_owner',a,a+owner.end(),'lexicon')
        a+=owner.end()
    end_owner = re.search(r'(?i)\bunder\s+(my)\s+name',text)
    if end_owner:
        x.propose('playlist_owner',*end_owner.span(1))
    a,b = cut(x,a,b,r"^(?:playlist\b(?:\s+(?:called|named))?\s*)?")
    x.propose('playlist',a,b,'position')
    a,b = cut(x,*left,r"^(?:(?:[Ii]'d like for|this|the|some|a|an|current)\s+){0,3}",
              r"(?i)(?:\s+(?:needs to be added|to be an addition|music|songs))?")
    if a>=b:
        return
    items = [m for m in phrase('album|artist|song|track|tune').finditer(text[a:b])
             if m[0].islower() and (len(text[a:b].split())<5 or m.start()==0)]
    if items and (items[0].start()==0 or items[-1].end()==b-a):
        m = items[0] if items[0].start()==0 else items[-1]
        x.propose('music_item',a+m.start(),a+m.end(),'lexicon')
        if m.start()==0:
            a+=m.end()
        else:
            b = a+m.start()
        a,b = cut(x,a,b,r"(?i)^(?:(?:by|from) (?:the )?)?",r"(?i)(?:['’]s| newest)?")
        x.propose('artist',a,b)
    else:
        fragment = text[a:b]
        title = bool(re.search(r"(?i)\b(?:of|a|the|in|to|us|for|at|you|my|is|me|and|from|anthem|song|life|young|heart|this|it|love)\b|\d",fragment))
        features = ['add_default']
        if title:
            features.append('work_words')
        if len(fragment.split())>3:
            features.append('long_work')
        if re.match(r"(?:'s|\s+(?:music|songs|newest))\b",text[b:],re.I):
            features.append('artist_link')
        x.vote(a,b,features)


def music(x):
    x.lex({'service':MUSIC['service'],'year':MUSIC['year']})
    x.regex('year',r'\b(?:19|20)\d\d\b','lexicon')
    x.lex({'sort':MUSIC['sort'],'music_item':MUSIC['music_item']},lower=True)
    x.regex('music_item',r'\b(?:them|theme)\b(?=\s+from\s+(?:the\s+)?artist)')
    if re.search(r'\bgenre\b',x.text,re.I):
        x.regex('genre',r'\b(?:from|in)\s+(?:the\s+)?([^\x00]+?)\s+genre\b',group=1)
    for a,b in x.remains():
        a,b = trim(x.text,a,b)
        s = x.text[a:b]
        if not s:
            continue
        # Split a title from an artist or a playlist by explicit constructions.
        fragments = re.finditer(r"(?:^|\b(?:by|from|off|on|into|through|to|and|in)\s+)"
                                r"(.+?)(?=\s+(?:by|from|off|on|into|through|to|and|in)\b|$)",s)
        for part in fragments:
            i,j = a+part.start(1),a+part.end(1)
            i,j = cut(x,i,j,r"^(?:(?:by|from|to|and|on|into|through|in|off)\s+)+")
            i,j = cut(x,i,j,r"(?i)^(?:(?:can you |please |let's |let me |i want |i'd like |start |find |go |use |"
                           r"open |proceed with |put |turn )*)(?:(?:play|playing|listen|hear|put|open|use|go)\b\s*)?")
            i,j = cut(x,i,j,r"^(?:(?:a|an|some|my|the|artist|any|anything|music|something|stuff|service|songs|play|please|to|by|from|into|and)\b\s*)*",
                      r"(?:[.,]?\s+(?:music|songs?|playlist|please|did|[aA]ny|that's|sort it|will do|stereo)|['’]s)*")
            if i>=j:
                continue
            fragment = x.text[i:j]
            if fragment.lower() in {'in','on','from','by','to','into','at','artist','any','off','genre','sounds',
                                    'will do','turn','can you','did','through',"that's",'the stereo','sort it','stereo','that','any',
                                    'find','please','i want','listen','go','something','stuff','s','put','use','anything','of','service','and'}:
                continue
            before,after = x.text[:i],x.text[j:]
            ownership = re.match(r"(.+?)['’]s\s+(.+)",fragment)
            if ownership:
                x.propose('artist',i+ownership.start(1),i+ownership.end(1),'syntax')
                x.propose('album',i+ownership.start(2),i+ownership.end(2),'syntax')
                continue
            features = ['music_default']
            if re.search(r'\bplaylist\b',after,re.I) or re.search(r'\bmy\s+$',before,re.I):
                features.append('collection')
            if phrase(GENRE).search(fragment) and not re.search(r'\b(?:by|artist|from)\s*$',before,re.I) and not re.search(r'\b(?:by|on|from)\b',after,re.I):
                features.append('style')
            if re.search(r'\bservice to play\b',before,re.I) or re.match(r"^\d{2}s\s",fragment,re.I):
                features.append('collection')
            if re.search(r"\b(?:by|artist|from|into)\s+(?:the )?$",before,re.I):
                features.append('performed_by')
            if re.match(r"[.,]?\s+(?:by|from)\b",after,re.I) and not re.match(
                    r"\s+from\s+(?:the )?(?:\d{4}|\w+ties)\b",after,re.I):
                features.append('credit_follows')
            if re.match(r"\s+album\b",after):
                features.append('explicit_album')
            if re.search(r'\b(?:song|track|tune)\s+$',before,re.I):
                features.append('explicit_track')
            if re.match(r"\s+on\b",after):
                features.append('station_follows')
            if len(fragment.split())>=4 and 'credit_follows' not in features:
                features.append('long_title')
            if re.search(r'\b(?:best|some|top|hear|good|can you)\b',before,re.I):
                features.append('described_artist')
            x.vote(i,j,features)
