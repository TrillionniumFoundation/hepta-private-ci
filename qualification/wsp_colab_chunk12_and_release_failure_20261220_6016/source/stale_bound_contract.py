"""Three explicitly frozen scopes; proof algorithms live in unchanged audited modules.
No open-ended task registry and no substitution of old observations for new ones.
"""
from contextlib import contextmanager
import stale_bound_legacy as _old
import stale_bound_current as _current
import stale_bound_v5 as _new

REQUEST=_new.REQUEST
KEY=_new.KEY
ADAPTER=_new.ADAPTER
REQUESTS=(_old.REQUEST,_current.REQUEST,_new.REQUEST)
KEYS=(_old.KEY,_current.KEY,_new.KEY)
MANAGER_PHASE=_old.MANAGER_PHASE
ROUTER_PHASE=_old.ROUTER_PHASE
OBS_SCHEMA=_old.OBS_SCHEMA
PROOF_SCHEMA=_old.PROOF_SCHEMA
ROUTER_SCHEMA=_old.ROUTER_SCHEMA
# Share the actual denial type; inner manager catches it before context exit.
ContractError=_old.ContractError
def need(ok,code):
 if not ok:raise ContractError(code)
def _request(value):
 if value==_old.REQUEST:return _old
 if value==_current.REQUEST:return _current
 if value==_new.REQUEST:return _new
 raise ContractError("STALE_BOUND_REQUEST_SCOPE")
def _key(value):
 if value==_old.KEY:return _old
 if value==_current.KEY:return _current
 if value==_new.KEY:return _new
 raise ContractError("STALE_BOUND_REQUEST_SCOPE")
def _manager(record):
 need(type(record) is dict,"STALE_BOUND_ORIGINAL_MANAGER_CHANGED")
 return _key(record.get("key"))
def _router(record):
 need(type(record) is dict,"STALE_BOUND_ORIGINAL_ROUTER_CHANGED")
 return _request(record.get("request_id"))
def _call(module,name,*args,**kwargs):
 try:return getattr(module,name)(*args,**kwargs)
 except (_old.ContractError,_current.ContractError,_new.ContractError) as exc:
  raise ContractError(exc.code) from None
def canonical(value):return _old.canonical(value)
def digest(value):return _old.digest(value)
def stamp(value):return _call(_old,"stamp",value)
def key_for_request(request_id):return _request(request_id).KEY
def original_manager(record):return _call(_manager(record),"original_manager",record)
def original_router(record):return _call(_router(record),"original_router",record)
def scope(record):return _call(_manager(record),"scope")
def observation(value,checked,maximum_age=60):
 need(type(value) is dict and type(value.get("scope")) is dict,"STALE_BOUND_TYPED_SCOPE_INVALID")
 return _call(_request(value["scope"].get("request_id")),"observation",value,checked,maximum_age)
def ledger_evidence(database,observed_at,record):
 return _call(_manager(record),"ledger_evidence",database,observed_at)
def validate_ledger(value):
 need(type(value) is dict,"STALE_BOUND_LEDGER_INVALID")
 endpoint=value.get("endpoint")
 modules=[m for m in (_old,_current,_new) if m.ORIGINAL_MANAGER["endpoint"]==endpoint]
 need(len(modules)==1,"STALE_BOUND_LEDGER_INVALID")
 return _call(modules[0],"validate_ledger",value)
def manager_transition(original,ledger,observations,checked_at):
 return _call(_manager(original),"manager_transition",original,ledger,observations,checked_at)
def validate_manager_terminal(record):
 return _call(_manager(record),"validate_manager_terminal",record)
def observe_and_prepare(original,ledger,backend,clock,sleeper):
 return _call(_manager(original),"observe_and_prepare",original,ledger,backend,clock,sleeper)
def router_transition(original,manager,at):
 module=_router(original)
 need(_manager(manager) is module,"STALE_BOUND_CROSS_SCOPE_MANAGER")
 return _call(module,"router_transition",original,manager,at)
def validate_router_terminal(record):
 return _call(_router(record),"validate_router_terminal",record)
@contextmanager
def readonly_authorization():
 try:
  with _old.readonly_authorization():yield
 except (_old.ContractError,_current.ContractError,_new.ContractError) as exc:
  raise ContractError(exc.code) from None

modules=(_old,_current,_new)
for field in ("REQUEST","KEY","ADAPTER"):
 need(len({getattr(m,field) for m in modules})==3,"STALE_BOUND_THREE_DISTINCT_FIXED_SCOPES")
need(len({m.ORIGINAL_MANAGER["endpoint"] for m in modules})==3,"STALE_BOUND_ENDPOINT_SCOPE_COLLISION")
for field in ("MANAGER_PHASE","ROUTER_PHASE","OBS_SCHEMA","PROOF_SCHEMA","ROUTER_SCHEMA"):
 need(len({getattr(m,field) for m in modules})==1,"STALE_BOUND_PROOF_SCHEMA_CHANGED")
