"""Use only the byte-pinned, local τ² business methods. No service client."""
import ast
import json
from collections.abc import MutableMapping
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from ..direct_repeated.study import check

COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
PINS = {
    "src/tau2/domains/airline/data_model.py":"a8083e2f590e4b9b66a65d7cd50b7a0247e4fa33d6961aaeb02e4d92488b3cff",
    "src/tau2/domains/airline/tools.py":"6ec01c8c362ab0242eff658fc79547cf9519b93422ab113b6930cb627d202779",
    "data/tau2/domains/airline/db.json":"1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b",
    "src/tau2/domains/retail/data_model.py":"f5ad09590953855cc49d2ab2ad5c0594be408cae74d1500fb278e5a6bf2c50d6",
    "src/tau2/domains/retail/tools.py":"d0a9afdd44dbb1e7b1b4d19e0acf8ba9e3c99db78f775383a4b63fe5b0ccf52a",
    "data/tau2/domains/retail/db.json":"413a65160adbdb5fde0ffc0015c49b6d70250b10c18128de169b597af7766765",
    "src/tau2/utils/text_match.py":"7580b760a4dd88d986e720f45df33b0fc1fafaa44a780d41ce0b6e108f38065a",
}
WRITES = {
    "airline":frozenset(("book_reservation","cancel_reservation","send_certificate",
                         "update_reservation_baggages","update_reservation_flights","update_reservation_passengers")),
    "retail":frozenset(("cancel_pending_order","exchange_delivered_order_items",
                        "modify_pending_order_address","modify_pending_order_items","modify_pending_order_payment",
                        "modify_user_address","return_delivered_order_items")),
}


class DB(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Quiet:
    def debug(self,*args):
        pass

    info = warning = debug


def pinned(base,key):
    expected = PINS[key]
    body = (base/key).read_bytes()
    check(sha256(body).hexdigest()==expected,"unexpected public fixture")
    return body


def env(archive,domain):
    """Strip framework imports, registration and all non-writing public methods."""
    base = Path(archive).resolve().parents[3]
    allow = WRITES[domain]
    models = f"src/tau2/domains/{domain}/data_model.py"
    business = f"src/tau2/domains/{domain}/tools.py"
    files = {k:pinned(base,k) for k in (models,business,"src/tau2/utils/text_match.py",
                                         f"data/tau2/domains/{domain}/db.json")}
    scope = dict(__name__=__name__,DB=DB,ToolKitBase=object,logger=Quiet())
    declared = set()
    for path in ("src/tau2/utils/text_match.py",models,business):
        tree = ast.parse(files[path])
        nodes = []
        for node in tree.body:
            if isinstance(node,ast.ImportFrom) and node.module in ("pydantic","copy","typing"):
                nodes.append(node)
            if isinstance(node,ast.Import) and all(a.name in ("unicodedata","json") for a in node.names):
                nodes.append(node)
            if path==models and isinstance(node,(ast.ClassDef,ast.Assign,ast.AnnAssign)):
                nodes.append(node)
            if isinstance(node,ast.FunctionDef) and node.name in ("_resolve_key_folded","fold_for_match"):
                nodes.append(node)
            if path==business and isinstance(node,ast.ClassDef) and node.name==domain.title()+"Tools":
                methods = []
                for fn in node.body:
                    if not isinstance(fn,ast.FunctionDef):
                        continue
                    if any(ast.unparse(d)=="is_tool(ToolType.WRITE)" for d in fn.decorator_list):
                        declared.add(fn.name)
                    if fn.name in allow or fn.name.startswith("_") and not fn.name.startswith("__"):
                        fn.decorator_list = []
                        methods.append(fn)
                node.body = methods
                nodes.append(node)
        tree.body = nodes
        exec(compile(tree,path,"exec",dont_inherit=True),scope)
    check(declared==allow,"simulator write inventory")
    for node in ast.walk(tree):
        if isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id=="logger":
            check(callable(getattr(scope["logger"],node.attr,None)),"unhandled logging call")
    cls = scope["FlightDB" if domain=="airline" else "RetailDB"]
    model = cls.model_validate(json.loads(files[f"data/tau2/domains/{domain}/db.json"]))
    check(all(isinstance(t,dict) for t in vars(model).values()),"table layout")
    return Engine(model,scope[domain.title()+"Tools"],allow)


class Overlay(MutableMapping):
    """Copy a row on first access, keep the original key iteration order."""
    def __init__(self,base):
        self.base = base
        self.local = {}

    def __getitem__(self,k):
        if k not in self.local:
            self.local[k] = deepcopy(self.base[k])
        return self.local[k]

    def __setitem__(self,k,v):
        self.local[k] = v

    def __delitem__(self,k):
        raise NotImplementedError("deletes are absent from pinned tools")

    def __iter__(self):
        yield from self.base
        yield from (k for k in self.local if k not in self.base)

    def __contains__(self,k):
        return k in self.base or k in self.local

    def __len__(self):
        return len(self.base)+sum(k not in self.base for k in self.local)


def canonical(v):
    return json.dumps(v.model_dump(),sort_keys=True,default=str,allow_nan=False)


def delta(base,db):
    changed = []
    for name,table in vars(db).items():
        raw = getattr(base,name)
        if isinstance(table,Overlay):
            items = table.local
        else:
            check(raw.keys()<=table.keys(),"unexpected table deletion")
            items = table
        for k,v in items.items():
            after = canonical(v)
            if k not in raw or after!=canonical(raw[k]):
                changed.append((name,k,after))
    return tuple(sorted(changed))


@dataclass(frozen=True)
class Action:
    name: str
    arguments: dict


@dataclass(frozen=True)
class Run:
    end: tuple
    errors: tuple
    partial: int
    mutation_steps: int


@dataclass
class Engine:
    base: DB
    toolkit: type
    allow: frozenset

    def start(self,full=False):
        t = self.toolkit()
        t.regional_settings = None
        t.db = self.base.model_copy(deep=True) if full else self.base.model_copy(
                update={name:Overlay(table) for name,table in vars(self.base).items()})
        return t

    def apply(self,t,a):
        check(a.name in self.allow and isinstance(a.arguments,dict),"write allowlist")
        method = getattr(t,a.name)
        args = deepcopy(a.arguments)
        try:
            method(**args)
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError) as e:
            return type(e).__name__
        return ""

    def replay(self,actions,rollback=False,full=False):
        t = self.start(full)
        before = ()
        errors = []
        partial = mutations = 0
        for a in actions:
            if rollback:
                if full:
                    saved = deepcopy(t.db)
                else:
                    saved = deepcopy({k:v.local for k,v in vars(t.db).items()})
            err = self.apply(t,a)
            after = delta(self.base,t.db)
            errors.append(err)
            if err:
                partial += before!=after
                if rollback:
                    if full:
                        t.db = saved
                    else:
                        for name,table in vars(t.db).items():
                            table.local = saved[name]
                    after = delta(self.base,t.db)
                    check(after==before,"rollback")
            mutations += before!=after
            before = after
        return Run(before,tuple(errors),partial,mutations)

    def audit(self,actions):
        """Independent full-copy final state and all error categories."""
        direct = self.start(full=True)
        errors = tuple(self.apply(direct,a) for a in actions)
        changes = delta(self.base,direct.db)
        fast = self.replay(actions)
        check((changes,errors)==(fast.end,fast.errors),"overlay divergence")

    def initial(self):
        return sha256(canonical(self.base).encode()).hexdigest()
