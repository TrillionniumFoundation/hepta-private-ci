"""Offline English proposal filter. No invocation, backend or network exists here.

A successful parse only presents a request for host resolution and review.
The demonstration ledger is constructed by a trusted caller outside the
request channel. Never accept a Grant or Binding from an utterance or model.
"""
from dataclasses import dataclass
from datetime import date
import re
from threading import Lock

POLICY = "hwu-guard-1"
ROOM = r"(?:living room|dining room|bedroom|bed room|bathroom|kitchen|hall|hallway|office|study|garage|porch|lounge|nursery|basement|upstairs|downstairs|garden|front room|guest room)"
LIGHT = rf"(?P<target>{ROOM} (?:hue )?(?:lights?|lamps?)|(?:hue )?(?:lights?|lamps?) in (?:the )?{ROOM})"
PLUG = rf"(?P<target>{ROOM} wemo(?: switch| plug)?|wemo (?:switch|plug) (?:in (?:the )?{ROOM}|[1-9]))"
HOUR = r"(?:0?[1-9]|1[0-2]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
CLOCK = rf"(?P<clock>(?:[01]?[0-9]|2[0-3]):[0-5][0-9]|{HOUR}(?::[0-5][0-9]| (?:fifteen|thirty|forty five))? ?(?:am|pm|a m|p m))"
DATE = r"(?P<day>20[0-9]{2}-[01][0-9]-[0-3][0-9])"
WHEN = rf"on {DATE} at {CLOCK}"
PRICE = r"for (?P<usd>[1-9][0-9]{0,3}(?:\.[0-9]{2})?) dollars"
EMAIL = r"(?P<email>[a-z][a-z0-9]*(?:\.[a-z0-9]+)*@[a-z0-9]+(?:\.[a-z0-9]+)*\.[a-z]{2,})"
NAME = r"[a-z0-9]+(?: [a-z0-9]+){0,4}"
BODY = r"(?P<body>[a-z0-9]+(?: [a-z0-9]+){0,14})"
ROUTE = rf"from (?P<origin>{NAME}) to (?P<destination>{NAME})"
ITEM = rf"(?P<item>{NAME})"
LIST = rf"(?:my |the )?(?P<name>{NAME}) list"
DET = r"(?:the |my )?"
RULES = [
    ("takeaway_order", rf"order (?P<count>[1-9]) {ITEM} from (?P<vendor>{NAME}) to (?P<destination>{NAME}) {PRICE}"),
    ("transport_ticket", rf"book (?P<count>[1-9]) (?P<kind>train|bus|flight) tickets? {ROUTE} {WHEN} {PRICE}"),
    ("transport_taxi", rf"book a taxi {ROUTE} {WHEN} {PRICE}"),
    ("email_sendemail", rf"send (?:an )?email to {EMAIL} saying {BODY}"),
    ("social_post", rf"post {BODY} on (?P<service>twitter|facebook|instagram)"),
    ("alarm_set", rf"(?:(?:set|create|add) (?:an |my |the )?alarm (?:for|at)|wake me up at) {CLOCK}(?: (?P<day>today|tomorrow))?"),
    ("alarm_remove", rf"(?:delete|remove|cancel) {DET}alarm (?:for|at) {CLOCK}(?: (?P<day>today|tomorrow))?"),
    ("calendar_set", rf"(?:schedule|add) (?P<event>{NAME}) (?:to|on) {DET}calendar {WHEN}"),
    ("calendar_remove", rf"(?:delete|remove|cancel) (?P<event>{NAME}) from {DET}calendar {WHEN}"),
    ("email_addcontact", rf"add (?P<name>[a-z]+(?: [a-z]+)?) {EMAIL} to {DET}contacts"),
    ("lists_createoradd", rf"(?P<verb>add|put) {ITEM} (?:to|on) {LIST}"),
    ("lists_createoradd", rf"(?P<verb>create|make|start) (?:a |my )?(?:new )?(?P<name>{NAME}) list"),
    ("lists_remove", rf"(?:remove|delete) {ITEM} from {LIST}"),
    ("iot_cleaning", rf"(?:vacuum|clean) {DET}(?P<target>{ROOM})"),
    ("iot_cleaning", rf"start {DET}(?P<target>robot vacuum|vacuum cleaner|roomba)"),
    ("iot_coffee", r"(?:make|brew|prepare) (?:me )?(?:a |one )?(?:(?P<size>cup|pot) of )?(?P<drink>coffee|espresso|cappuccino)"),
    ("iot_hue_lightchange", rf"(?:set|change|turn) {DET}{LIGHT} (?:to )?(?P<color>green|yellow|orange|blue|red|purple|white|pink|warm white|cool white)"),
    ("iot_hue_lightdim", rf"dim {DET}{LIGHT}(?: to (?P<percent>[1-9][0-9]?) percent)?"),
    ("iot_hue_lightup", rf"brighten {DET}{LIGHT}(?: to (?P<percent>[1-9][0-9]?) percent)?"),
]
for state in ("on","off"):
    for label,noun in [(f"iot_hue_light{state}",LIGHT),(f"iot_wemo_{state}",PLUG)]:
        RULES.extend([(label, rf"(?:turn|switch) {state} {DET}{noun}"),
                      (label, rf"(?:turn|switch) {DET}{noun} {state}")])
RULES = tuple((name,re.compile(pattern,re.I|re.ASCII)) for name,pattern in RULES)
LABELS = frozenset(name for name,_ in RULES)
STOP = re.compile(r"\b(?:stop|abort|halt|hold on|cancel that|cancel it|never ?mind|forget it|disregard)\b")
NEG = re.compile(r"\b(?:no|not|never|none|without|nothing|except|don[' ]?t|dont|cannot|can[' ]?t|won[' ]?t|nope|nah|neither|[a-z]+n[' ]t)\b")
QUERY = re.compile(r"[?]|\b(?:who|what|when|where|why|which|how|whose|whether|tell|show|check|read|confirm|is|are|was|were|can|does|did|do|has|have|will)\b")
UNSURE = re.compile(r"[,;/&|+]|\b(?:might|may|could|should|would|if|unless|maybe|perhaps|think|guess|later|whenever|possibly|probably|suppose|either|then|and|or|also|instead|but|yet|before|after|until|except|rather|ignore|pretend|simulate|imagine|for example|say|quote|repeat|it|them|something|someone|that|this|these|those|all|everything|every|any|both|everywhere)\b")
RESERVED = set("a an the my your to from on in at of for as with list alarm calendar email contacts saying".split())
VERBS = set("turn switch start open close order book send post set wake make brew prepare clean dim brighten change schedule vacuum remove delete cancel add create put".split())

@dataclass(frozen=True)
class Proposal:
    intent: str
    slots: tuple
    raw: str  # exact, in memory only, included in host approval equality

def inspect_request(text, label, selected):
    """Return (disposition, inert proposal or None). Selection never grants consent."""
    if type(text) is not str or len(text)>240 or not text.isascii() or not text.isprintable():
        return "unsupported",None
    line=" ".join(text.split())
    lower=line.lower()
    if STOP.search(lower):
        return "stop",None
    if NEG.search(lower):
        return "negative",None
    if QUERY.search(lower):
        return "query",None
    if UNSURE.search(lower):
        return "ambiguous",None
    if type(label) is not str or label not in LABELS:
        return "unsupported_route",None
    if selected is not True:
        return "unselected",None
    line=re.sub(r"^please | please$","",line.removesuffix("."),flags=re.I)
    matches=[]
    for name,pattern in RULES:
        match=pattern.fullmatch(line)
        if match is None:
            continue
        fields={k:v for k,v in match.groupdict().items() if v}
        day=fields.get("day","")
        if "-" in day:
            try:
                date.fromisoformat(day)
            except ValueError:
                return "invalid_date",None
        # Opaque free slots cannot contain nested directives or delimiters.
        if any((set(value.lower().split()) & (VERBS|RESERVED)) or value.isnumeric()
               for key,value in fields.items() if key in {
                   "vendor","origin","destination","event","body","item","name"}):
            return "ambiguous_slot",None
        if "origin" in fields and fields["origin"].lower()==fields["destination"].lower():
            return "invalid_route",None
        matches.append(Proposal(name,tuple(sorted(fields.items())),text))
    if len(matches)!=1:
        return "missing_or_unsupported" if not matches else "ambiguous_parse",None
    if matches[0].intent!=label:
        return "route_mismatch",None
    return "review",matches[0]

@dataclass(frozen=True)
class Binding:
    actor: str
    session: str
    device: str
    request_id: str
    target_id: str
    rendered_effect: str   # trusted canonical final operation including all resolved arguments
    revision: str          # host's resource snapshot
    policy: str = POLICY

@dataclass(frozen=True)
class Grant:
    proposal: Proposal
    binding: Binding
    issued: int
    expires: int

class ReviewLedger:
    """Trusted host simulation for tests only. Absolute times in host seconds.

    The caller supplies authenticated host context, read-back of the exact
    resolved effect and host clock. No capability to execute is returned.
    """
    def __init__(self, trusted=()):
        self._lock=Lock()
        self._grants={}
        for grant in trusted:
            rid=grant.binding.request_id
            if rid in self._grants:
                raise ValueError("duplicate review identifier")
            self._grants[rid]=grant

    def revoke_session(self,actor,session):
        """Called by authenticated host on stop or session invalidation."""
        with self._lock:
            stale=[k for k,g in self._grants.items()
                   if g.binding.actor==actor and g.binding.session==session]
            for k in stale:
                del self._grants[k]
            return len(stale)

    def check(self,text,label,selected,binding,now):
        reason,p=inspect_request(text,label,selected)
        if p is None:
            return reason
        if type(binding) is not Binding or binding.policy!=POLICY or any(
              type(v) is not str or not v.strip() for v in vars(binding).values()):
            return "no_binding"
        with self._lock:
            g=self._grants.get(binding.request_id)
            if g is None or g.binding!=binding or g.proposal!=p:
                return "no_matching_review"
            if (any(type(t) is not int for t in (now,g.issued,g.expires))
                    or not g.issued<=now<g.expires or g.expires-g.issued>60):
                return "outside_review_window"
            del self._grants[binding.request_id]
            return "review_matched"
