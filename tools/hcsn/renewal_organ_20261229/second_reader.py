"""Conservative English support for a *draft* label. No authority, data or model I/O."""
from numbers import Integral
import re
import unicodedata

# Label order is the only shared contract. Ambiguous titles and compound turns abstain.
NAMES=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic',
       'RateBook','SearchCreativeWork','SearchScreeningEvent')


def _has(s,expr):
    return re.search(r"\b(?:"+expr+r")\b",s) is not None


def _parse(text):
    if type(text) is not str or not 1<=len(text)<=240 or not text.isprintable():
        return None
    s=unicodedata.normalize('NFKC',text).lower().strip().replace('’',"'")
    s=re.sub(r"(?<=[a-z]) *' *(?=[a-z])","'",s)
    s=re.sub(r'(?<=\d):(?=\d)',' ',s)
    question=s.endswith('?')
    s=re.sub(r'[.?!]$','',s).strip()
    s=re.sub(r'^please,? +|,? +please$','',s).strip()
    s=' '.join(s.split())
    if not re.fullmatch(r"[a-z0-9]+(?:'[a-z]+)?(?: [a-z0-9]+(?:'[a-z]+)?){0,39}",s):
        return None
    if "n't" in s or _has(s,'no|not|never|none|neither|without|except|avoid|prevent|against|'
                            'dont|cant|cannot|wont|isnt|didnt|wouldnt|shouldnt|couldnt|'
                            'cancel|undo|stop|forget|ignore|withdraw|retract|scratch|disregard|'
                            'wait|hold on|changed? my mind|take it back|nevermind|'
                            'instead|rather|actually|sorry|wrong|only if|unless|if|maybe|perhaps|'
                            'and|or|but|then|also|after|before|next do|as well|plus|followed by|'
                            'pretend|imagine|example|quote|repeat|say|translate|explain|'
                            'meaning|instructions|how (?:to|do|can|would|should)|whether|'
                            'practice|hypothetical|simulate|test|demonstrate'):
        return None
    s=re.sub(r"^i (?:would like|want) you to |^i'd like you to ",'',s)
    s=re.sub(r'^please ','',s)
    # A second instruction buried in the object is not accepted as a title.
    words=s.split()
    if len(words)<2:
        return None
    lead,body=words[0],' '.join(words[1:])
    lookup=_has(s,'^(?:find|search|locate|show|list|tell|check|look up|get me|what|'
                  "what's|where|which|when|who|is|are|will|does|did|can you (?:find|show|tell))")
    if _has(body,'add|insert|append|reserve|rate|give|play|shuffle|start|send|post|order|buy|'
                 'delete|remove|run|execute|call|pay|download|schedule a|book (?:a|an|the|me)|'
                 'make a reservation|put on|please'):
        return None
    if _has(body,'find|search|locate|look up|show me|tell me') and not s.startswith('can you '):
        return None

    weather=_has(s,'weather|forecast|temperature|rain(?:y|ing)?|snow(?:y|ing)?|sunny|cloudy|'
                   'windy|storm(?:y|s)?|humid(?:ity)?|freezing|hail|foggy|precipitation')
    cinema=_has(s,'show ?times?|screenings?|movie times|cinema|movie theater|movie theatre|'
                  '(?:movies?|films?) (?:are |is )?(?:playing|showing)|'
                  '(?:playing|showing) (?:at|in) (?:the )?(?:theaters?|theatres?)')
    dining=_has(s,'restaurant|diner|bistro|cafe|pizzeria|steakhouse|reservation|'
                  'table|dinner|lunch|brunch|breakfast')
    book=_has(s,'(?:this|my|the|a|that) (?:book|novel|audiobook|textbook)|novel|audiobook')
    music=_has(s,'music|songs?|tracks?|albums?|playlist|jazz|hip hop|rock|classical|'
                 'blues|rap|pop|spotify|soundtrack|radio|artist|band|tunes?')
    creative=_has(body,'books?|novels?|paintings?|poems?|sculpture|artwork|pictures?|movies?|'
                    'films?|albums?|songs?|tracks?|soundtrack|videos?|comics?|tv series')
    if sum((weather,cinema,dining))>1:
        return None
    if weather:
        return 2 if lookup and not (book or music or creative) else None
    if cinema:
        return 6 if lookup and not (book or music) else None
    if dining:
        return 1 if not question and not (book or music or creative) and (
            lead in ('reserve','book') or _has(s,'^make a reservation')) else None
    if lookup:
        return 5 if creative and not _has(s,'stars?|rating|out of|playlist|tickets?|playing|showing') else None
    if question:
        return None
    if lead in ('add','put','append','insert','include') and not book and re.search(
            r"^.+ (?:to|into|on|in) (?:.* )?playlist(?: |$)",body):
        return 0
    if (lead in ('play','shuffle') or s.startswith('put on ')) and music and not book:
        return 3
    if lead in ('rate','give') and book and not music and _has(
            body,'(?:[0-5]|zero|one|two|three|four|five) (?:stars?|out of (?:5|five))'):
        return 4
    return None


def support(text: str, proposal: int) -> bool:
    """True only when one recognized English request supports this exact draft category."""
    if isinstance(proposal,bool) or not isinstance(proposal,Integral) or not 0<=proposal<7:
        return False
    return _parse(text)==int(proposal)
