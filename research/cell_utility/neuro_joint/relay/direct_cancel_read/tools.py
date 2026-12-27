"""Only the local public airline read methods, without framework registration."""
import ast,json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from ..direct_compose_state.simulator import DB,COMMIT,pinned
from ..direct_repeated.study import check

POLICY = "10dc0525421521208be39cee235bba84a16e2bcba9899eb93d92cd81d2f62fc4"
METHODS = {"_get_reservation","_get_flight","_get_flight_instance",
           "get_reservation_details","get_flight_status"}


def open_fixture(archive):
    root = Path(archive).resolve().parents[3]
    policy = (root/"data/tau2/domains/airline/policy.md").read_bytes()
    check(sha256(policy).hexdigest()==POLICY,"policy version")
    scope = dict(__name__=__name__,DB=DB,ToolKitBase=object)
    for path in ("src/tau2/utils/text_match.py","src/tau2/domains/airline/data_model.py",
                 "src/tau2/domains/airline/tools.py"):
        tree = ast.parse(pinned(root,path))
        nodes = []
        for node in tree.body:
            if isinstance(node,ast.ImportFrom) and node.module in ("pydantic","typing"):
                nodes.append(node)
            if isinstance(node,ast.Import) and all(a.name=="unicodedata" for a in node.names):
                nodes.append(node)
            if path.endswith("/data_model.py") and isinstance(node,(ast.ClassDef,ast.Assign,ast.AnnAssign)):
                nodes.append(node)
            if isinstance(node,ast.FunctionDef) and node.name in ("fold_for_match","_resolve_key_folded"):
                nodes.append(node)
            if isinstance(node,ast.ClassDef) and node.name=="AirlineTools":
                fns = [f for f in node.body if isinstance(f,ast.FunctionDef) and f.name in METHODS]
                check({f.name for f in fns}==METHODS,"read dependencies")
                for f in fns:
                    if not f.name.startswith("_"):
                        check([ast.unparse(v) for v in f.decorator_list]==["is_tool(ToolType.READ)"],"read only")
                        f.decorator_list = []
                node.body = fns
                nodes.append(node)
        tree.body = nodes
        exec(compile(tree,path,"exec",dont_inherit=True),scope)
    db = scope["FlightDB"].model_validate(json.loads(pinned(root,"data/tau2/domains/airline/db.json")))
    cls = scope["AirlineTools"]
    check({k for k in vars(cls) if not k.startswith("_")}=={"get_flight_status","get_reservation_details"},
          "public surface")
    tools = cls()
    tools.db = db
    check(len(db.reservations)==2000 and len(db.users)==500,"fixture size")
    roster = {k:r.user_id for k,r in db.reservations.items()}
    check(set(roster.values())<=set(db.users),"accounts")
    return SimpleNamespace(accounts=tuple(db.users),roster=roster,tools=tools)
