"""Relation phrases compose around a named span. No fact index, search or graph access."""
from collections import Counter
from pathlib import Path
import re
import unicodedata

if __package__:
    from .dataset import vocabulary
else:
    from dataset import vocabulary


def words(text):
    text=unicodedata.normalize('NFKC',text).replace('’',"'").replace('‘',"'")
    text=re.sub(r"(?i)'s\b",' possessive ',text)
    return re.findall(r'[^\W_]+',text,flags=re.UNICODE)


def normalized(term):
    return ''.join(c for c in unicodedata.normalize('NFKD',term.casefold())
                   if unicodedata.category(c)!='Mn')


NON_NAMES=frozenset("""
a an the as or on in for of one yes no are be and not by to is were who what where
which those that been this it person people made actor artist actress author group club
association nation world state head where work religion city country book place location
occupation language capital founder university school team government sports player
""".split())

# Longer, more specific mentions reserve their spans before generic synonyms.
# Groups using the same relation may recur at different places within one query.
LEXICON=[
('P6',r'(?:heads?|chiefs?) of (?:the )?government|lead(?:s|ing)? (?:the )?government|heads? of (?:the )?cabinet|prime ministers?|leaders? of (?:the )?government|government (?:leaders?|heads?)|premiers?|chancellors?'),
('P35',r'(?:heads?|chiefs?) of (?:the )?state|monarchs?|presidents?|sovereigns?|heads? of (?:the )?country|(?:national|current|state) leaders?|rulers?|kings?|queens?'),
('P169',r'chief executive(?: officers?)?|c e o|ceos?'),
('P488',r'chair(?:man|men|woman|person|people|ed|s)?|presiding officers?'),
('P1037',r'directors?(?: or managers?)?|managers?|manage[sd]?|direct(?:ed|ing)(?: or managed)?|person in charge|creative direction|overs(?:ees?|aw) (?:the )?production'),
('P286',r'head coach(?:es)?|coaching staff|coaches|coached|coach'),
('P1308',r'office ?holders?|holder of (?:the )?(?:office|position|post)|occup(?:y|ies|ied) (?:the )?(?:office|position|post)|hold(?:s|ing)? (?:the )?(?:office|post)'),
('P413',r'playing position|position (?:played|occupied)|position (?:on|in) (?:the |his |her |their )?team|team position|speciality|specialty'),
('P937',r'work ?(?:location|place)|location of (?:the )?(?:place of )?work|place of (?:work|employment)|city of employment'),
('P108',r'employers?|employees?|employs?|employed|employing|works? (?:for(?! which)|at)|worked (?:for|at)|company (?:where|which)|company (?:does|did)'),
('P159',r'headquarters?(?: location)?|head ?offices?|headquartered|main offices?|central offices?|corporate offices?|based(?! on)|located at'),
('P740',r'(?:place|city|location|site) of (?:formation|establishment|foundation|inception)|(?:location|place) where (?:the )?(?:company|organization) (?:was )?(?:established|founded)|formed'),
('P112',r'founders?|co founders?|founding (?:member|father|person)|founding|founded|establishment|established|establisher|started|set up'),
('P176',r'manufactur(?:e|ed|ers?|es|ing)|makers?|company (?:that |which )?(?:produces|produced|makes|made)|production company|producing|producer'),
('P178',r'developers?|develop(?:s|ing|ed)?|software companies'),
('P449',r'original (?:broadcasting )?(?:networks?|channels?|broadcasters?)|broadcast(?:er|ing|ed|s)?|aired|airing|air(?:s|ed) on|television network'),
('P800',r'(?:main|notable) (?:pieces?|books?|works?|creations?|writings?|publications?)|masterpieces?|noteworthy (?:pieces?|works?)|(?:best|most) (?:known|famous|notable|recognized|popular|prominent) (?:literary )?(?:works?|books?|piece|publications?)|(?:the )?work (?:for which|that|which)|(?:best )?known for|famous for'),
('P364',r'original language|language of (?:the )?(?:film|movie|tv (?:show|series)|television (?:show|series))'),
('P37',r'official languages?|languages? (?:that )?(?:is |are )?(?:official|officially recognized)|national language|official tongue'),
('P1412',r'native languages?|mother tongues?|languages? spoken(?: written (?:or|and) signed)?|spoken languages?|spoken written (?:or|and) signed|speak write (?:or|and) sign'),
('P407',r'language of (?:the )?(?:work or name|title|name)|writing language'),
('P50',r'authors?|authored|writers?|novelists?|poets?|wrote|penned|written by|composed by'),
('P170',r'creators?|creation of|created|creates|inventors?|invented|designers?|designed|creators? of (?:the )?character|originators?'),
('P175',r'performers?|perform(?:s|ed|ing)?|artists?|singers?|musicians?|sang|sung|bands?|recorded by'),
('P26',r'spouses?|husbands?|wives|wife|partners?|married|marriage partner|significant other'),
('P40',r'children|child|sons?|daughters?|offspring'),
('P69',r'alma mater|education(?:al (?:background|institutions?))?|educated|stud(?:y|ied|ies)|attend(?:ed|s)?|graduat(?:e|ed|ion)|went to school'),
('P106',r'occupations?|careers?|professions?|professional (?:field|role)|jobs?|vocations?|livelihood|(?:do|does|did) for (?:a )?living|line of work'),
('P140',r'religions?|religious (?:beliefs?|affiliations?|faiths?|views?|organization)|faiths?|belief systems?|worldviews?|creeds?'),
('P19',r'place of birth|birth ?(?:place|city|town|location)|born|(?:come|came) into (?:the )?world|city of birth|birth'),
('P20',r'place of death|death ?(?:place|city|location)|pass(?:es|ed)? away|die[sd]?|death|deceased'),
('P27',r'citi[zs]en(?:ship|s)?|nationalit(?:y|ies)|country of allegiance|national status'),
('P495',r'country of origin|country of provenance|originating country|origins?|originat(?:e|es|ed|ing)|originally from|hails?(?: from)?|home to|come(?:s)? from|came from'),
('P30',r'continents?|continental region'),
('P36',r'capital(?: (?:city|cities|town))?|seat of government|governing seat'),
('P136',r'genres?|(?:style|type|category|kind) of (?:literature|music|art|writing|fiction|book|stories)|musical styles?'),
('P641',r'sports?|athletic (?:discipline|activity)|sporting (?:event|activity|discipline)|athletics'),
('LANG',r'languages?(?: s)?|tongues?'),
]
RULES=tuple((pid,re.compile(r'(?<!\w)(?:'+pattern+r')(?!\w)')) for pid,pattern in LEXICON)
AFTER=re.compile(r'\b(?:and|then|also)\s+(?:(?:if so|subsequently)\s+)?(?:who|what|where|which|how|in which|from what)\b')


def contains(pattern,clause):
    return re.search(r'\b(?:'+pattern+r')\b',clause) is not None


def resolve(text):
    """Recognize independent predicates with compositional order estimated separately."""
    chosen=[]
    for pid,pattern in RULES:
        for match in pattern.finditer(text):
            a,b=match.span()
            if any(a<right and b>left for left,right,_ in chosen):
                continue
            chosen.append((a,b,pid))
    chosen.sort()
    present={item[2] for item in chosen}
    extra=[]
    def add(pid,pattern):
        hit=re.search(r'\b(?:'+pattern+r')\b',text)
        if hit:
            extra.append((*hit.span(),pid))
    country=contains('country|nation',text)
    where=contains('where|city|town|location|place|area',text)
    organization=contains('compan(?:y|ies)|organization|firm|institution|corporation|business|group',text)
    if 'P413' not in present and 'P641' in present:
        add('P413','position|role on (?:the )?team')
    if 'P106' not in present and contains('field|for a living|line of business',text):
        add('P106','field|for a living|line of business')
    if 'P937' not in present and where and not ('P108' in present and 'P159' in present):
        add('P937',r'work(?:s|ed|ing)?(?! (?:of|for|entitled|by))|operat(?:e|es|ed)')
    if 'P159' not in present and organization and where and 'P740' not in present:
        add('P159','located|situated')
    if 'P27' not in present and country and not present.intersection({'P495','P19','P20'}):
        add('P27',r'belong(?:s|ed)?(?: to)?|national of|naturalized|holds? a passport|passport')
    if 'P35' not in present and country:
        add('P35',r'leads?|rules?|leader')
    if 'P641' not in present:
        add('P641',r'game|competes? in')
    if 'P50' not in present and not contains('languages?|spoken|signed',text):
        add('P50','written|writing by|composed')
    if 'P495' not in present and country and not contains('official documents',text):
        add('P495',r'produced|manufactured|made|established|held|from$')
    if 'P449' not in present and 'P800' in present:
        add('P449','original network|channel')
    if 'P175' not in present and not contains('sports?',text):
        add('P175',r'recorded|recording artist')
    for a,b,pid in extra:
        if not any(a<e and b>s for s,e,_ in chosen):
            chosen.append((a,b,pid))
    present.update(pid for _,_,pid in chosen)
    output=[]
    for a,b,pid in sorted(chosen):
        phrase=text[a:b]
        if pid in ('P50','P175','P170') and text[b:].strip().startswith('@'):
            if phrase in ('author','writer','artist','performer','creator','musician'):
                continue
        if pid=='P800' and phrase.endswith('known for') and present.intersection({'P136','P641'}):
            continue
        if pid=='P740' and phrase=='formed' and contains('who|person|by whom|individual',text):
            pid='P112'
        if pid=='P19' and phrase=='birthplace':
            if 'P641' in present:
                pid='P495'
            if present.intersection({'P176','P178','P449'}):
                pid='P740'
        if pid=='LANG':
            if present.intersection({'P37','P1412','P364','P407'}):
                continue
            if contains('film|movie|series|tv show|television show',text) and contains('originally|produced|made',text):
                pid='P364'
            elif contains('official|nation|country|national',text):
                pid='P37'
            elif 'P800' in present or contains('title|book|text|work|name of the work',text):
                pid='P407'
            else:
                pid='P1412'
        if pid=='P112' and phrase in ('founded','established') and where and not contains('by|who|whom|person|individual',text):
            pid='P740'
        if pid=='P176' and phrase in ('maker','makers') and not organization:
            pid='P170'
        if pid=='P178' and phrase=='developed' and 'P37' in present:
            pid='P170'
        if pid=='P50' and phrase=='written by' and ('P1412' in present or 'P50' in [v for x,y,v in chosen if x!=a]):
            continue
        if pid=='P495' and phrase in ('hail','hails','hail from','hails from','come from','comes from','originally from'):
            if 'P27' in present:
                continue
            if present.intersection({'P50','P286','P112','P35','P6','P26'}):
                pid='P27'
        if pid=='P495' and not country and present.intersection({'P176','P178','P449'}):
            pid='P740'
        if pid=='P495' and 'P140' in present and not country and contains('whom|who|person',text):
            pid='P112'
        if pid=='P170' and phrase=='created' and country and contains('country where',text):
            pid='P495'
        if pid=='P1308' and present.intersection({'P488','P169','P6','P35'}):
            continue
        if output and output[-1][2]==pid:
            bridge=text[output[-1][1]:a]
            if not contains("of|possessive|whose",bridge):
                continue
        output.append((a,b,pid))
    return output


def order(text,roles):
    """Genitive prefixes unwind right to left. Possessive suffixes expand left to right."""
    i=text.index('@')
    left=[p for a,b,p in roles if b<=i][::-1]
    right=[p for a,b,p in roles if a>i]
    if not left or not right:
        return left+right
    between=text[roles[len(left)-1][1]:i].strip()
    trailing=text[i+1:roles[len(left)][0]].strip()
    if trailing=='possessive' or left[0] in ('P30','P36','P6','P35','P37','P136'):
        return right+left
    if contains('where|which|that|whom|does|did|to which|whose|by whom|organization|company',between):
        if left[0]!='P641' or right[0]!='P495':
            return right+left
    return left[:1]+right+left[1:]


class Parser:
    def __init__(self,entities,relations):
        self.index={}
        self.predicates={pid for _,pid in relations}
        self.nmax=0
        for name,ident in entities:
            label=words(name)
            key=tuple(map(normalized,label))
            if not key:
                continue
            self.index.setdefault(key,{}).setdefault(tuple(label),set()).add(ident)
            self.nmax=max(self.nmax,len(key))

    @classmethod
    def from_folder(cls,folder):
        return cls(*vocabulary(Path(folder)))

    def anchor(self,tokens):
        low=list(map(normalized,tokens))
        found=[]
        for a in range(len(low)):
            for n in range(min(self.nmax,len(low)-a),0,-1):
                key=tuple(low[a:a+n])
                if key not in self.index or (n==1 and low[a] in NON_NAMES):
                    continue
                options=self.index[key]
                exact=tuple(tokens[a:a+n])
                ids=options.get(exact,set().union(*options.values()))
                quality=(n,exact in options,sum(len(k) for k in key))
                found.append((quality,a,a+n,ids))
                break
        if not found:
            return None,'no_name'
        best=max(m[0] for m in found)
        matches=[m for m in found if m[0]==best]
        if len(matches)!=1 or len(matches[0][3])!=1:
            return None,'ambiguous_name'
        _,a,b,ids=matches[0]
        return (a,b,next(iter(ids)),low),None

    def explain(self,question):
        if type(question) is not str or len(question)>8192:
            raise ValueError('one bounded English question required')
        tokens=words(question)
        anchor,why=self.anchor(tokens)
        if why:
            return dict(start=None,relations=(),reason=why)
        a,b,ident,low=anchor
        text=' '.join(low[:a]+['@']+low[b:])
        link=AFTER.search(text)
        if link and link.start()>text.index('@'):
            prefix=text[:link.start()]
            suffix='@ '+text[link.start():]
            program=order(prefix,resolve(prefix))+order(suffix,resolve(suffix))
        else:
            program=order(text,resolve(text))
        if not program:
            why='no_predicate'
        elif not set(program)<=self.predicates:
            why='unsupported_predicate'
        return dict(start=ident,relations=tuple(program),reason=why)

    def parse(self,question):
        result=self.explain(question)
        if result['reason'] is None:
            return result['start'],result['relations']
        return None

    def consensus(self,queries):
        """Strict majority across provided texts. No annotations or hop information."""
        choices=[self.parse(q) for q in queries]
        ballots=Counter(v for v in choices if v is not None)
        if not ballots:
            return None
        best,count=ballots.most_common(1)[0]
        return best if count>=2 and 2*count>len(choices) else None
