"""Hand-authored semantic classes, ordered pulse receptors and a child of the sealed story field."""
from pathlib import Path
from copy import deepcopy
from functools import lru_cache
import sys,json,re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_organ import require,digest,readouts,bank,encode
from story_blind import CHILD
# IDs 21..31 are the unused rows of the parent field.
CONTINUE,STORE,WAKE,PLACE,CLEAR,PRONOUN,PARA,CONVERT,SOURCE,INIT,HINT=range(21,32)
OPTION=(CONTINUE,STORE,PRONOUN,PARA,CONVERT,HINT)
DECISIONS=('recall','keep','pronoun','role','change','backfill')
def author(path):
    require(digest(path.read_bytes())==CHILD)
    w=json.loads(path.read_bytes())
    require(len(w['events'])==21 and w['weights'][21:]==[[0,0]]*11)
    w['events']+=['restore_prior','store_current','touch','location','remove','implicit',
                  'alternate_locative','converted','source','initial','retrospective']
    w['weights'][21:]=[[0,1],[0,1],[1,0],[1,0],[1,0],[0,0],[0,0],[0,0],[1,0],[1,0],[0,0]]
    # A cue is a pair (preceding action class, current lexical class).
    groups={
      'stay':'is are was were stays stay remains remain present lies lie sits sit located exists exist found held kept keeps contains contain rests rest remain',
      'go':'go goes went going come comes came flow flows flowing flowed move moves moved moving fall falls fell falling run runs rise rises rising leave leaves reach reaches reached travels travel travels traveled travelling enter enters entering entered return returns returned returning transfer transferred sent send sends push pushes pushed pull pulled pulls take takes takes taken put puts poured pour passes passed pass passing carry carries carried carrying blow blows blown blown pumped pump pumping washed washes wash goes slide slides rolled rolls drain drains drained leak leaks seep seeps sink sinks absorb absorbs absorbed add adds added thrown fly flies spill spills drop drops dropped dropping travels collect collects collected releases released release releasing spreads spread back blown lifted carried escape escapes expelled transported turns up down placed fill fills filled trapped trapped placed make way',
      'birth':'born created forms form formed forming creates create creating produces produce produced producing resulting results generated generate generates generating creates makes make made making becomes become became becoming builds built build appears appear develops develop happens happens occurs occur grow grows grown gets causes cause causing emerges emerge forming contains begins starts',
      'convert':'turn turns turned turning transform transforms transformed transforming convert converts converted converting change changes changed changing became becoming becomes become condense condenses condensed evaporate evaporated evaporates evaporating melts melt melted freezes freeze frozen cools mixes combined combines combine breaks broken break breaks splits split separates separates dissolves dissolved',
      'gone':'disappears disappear vanishes vanish consumed destroyed lost removed removed used dies die decomposes ends gone finished disappears burns burned burnt destroyed decays',
      'article':'a an the their its your my our his her some this these that those each another many several',
      'place':'in into on onto at inside within',
      'other':'to through towards toward under above around over beneath along near outside across throughout below between by against underneath upon behind past',
      'source':'from out off',
      'pro':'it they them itself themselves',
      'and':'and or then but while when which where until as if once with later after before because eventually again during resulting',
      'adj':'tiny small large big hot wet cool dry cold warm fine new other different deep little giant old heated higher lower more much own very hard high low heavy tiny larger larger huge smaller',
      'direct':'reaches reach enter enters entered leave leaves covers cover covered enters joins join hits hit touches touch surrounds surround onto',
      'verb':'starts get gets getting got can could may will would should have had has must used causes need needs helps helps allows use uses called taking begins causing become happens being through start doing done'
    }
    codes={k:i for i,k in enumerate(['plain',*groups],1)}
    lex={}
    for k,words in groups.items():
        for s in words.split():lex.setdefault(s,codes[k])
    for override in ('direct','convert'):
        for word in groups[override].split():lex[word]=codes[override]
    # Hand-assign sparse role scores, not corpus-frequency estimates.
    table={}
    for left,x in codes.items():
        for right,y in codes.items():
            primary=int(right=='place')
            alternate=int(right=='other' and left in ('go','stay','birth','plain','direct'))
            src=int(right=='source')
            death=int(right=='gone')
            convert=int(right=='convert')
            creation=int(right=='birth' or (left=='convert' and right=='place'))
            pron=int(right=='pro')
            direct=int(right=='direct')
            if any((primary,alternate,src,death,convert,creation,pron,direct)):
                table[str(x+64*y)]=[primary,alternate,src,death,convert,creation,pron,direct]
    w.update(roles=codes,dictionary=lex,transition=table,
       stop='of for per than such during about until to as between with on from by through and or then so toward that how if other which at in is after before when they it gets them get'.split(),
       exclude='way process time result more form number amount rest kind part type point direction enough order something pieces piece pressure higher heat minutes day use place stage way size series shape same liquid gas lot one top bottom'.split(),
       prefix='the a an their your my our his her these its that some each this'.split(),
       transfer='turn turns turned turning becomes become becoming became transform transforms transformed transforming convert converts converted converting changes change changing changed'.split())
    return w
def variant(base,mask):
    require(0<=mask<64)
    w=deepcopy(base)
    for j,k in enumerate(OPTION):w['weights'][k][0]=(mask>>j)&1
    return w
def tokens(s):return tuple(re.findall(r"[a-z]+(?:'[a-z]+)?|[0-9]+|[.,;:]",s.casefold()))
def singular(w):
    if len(w)<=3 or w.endswith(('us','ss','is','ous','gas','ness')):return w
    if w.endswith('ies'):return w[:-3]+'y'
    if w.endswith(('ches','shes','sses','xes','zes')):return w[:-2]
    if w.endswith('s'):return w[:-1]
    return w
def stems(a):return tuple(map(singular,a))
def aliases(noun):
    return tuple(sorted({stems(tokens(s))for s in noun.split(';')if tokens(s)},key=lambda s:(-len(s),s)))
