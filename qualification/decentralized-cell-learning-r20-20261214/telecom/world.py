"""Pinned tau2 device & line tools. Offline only. No dispatch to external APIs."""
import ast
from datetime import date
import hashlib
import json
import logging
from pathlib import Path
import sys
import tomllib
import types

from pydantic import BaseModel, ConfigDict

D = Path(__file__).resolve().parent
M = json.loads((D / 'manifest.json').read_bytes())
PIN = 'd92229001ad574251e4696545abcae1e74c3edaf'
SRC = 'src/tau2/domains/telecom/'
DATA = 'data/tau2/domains/telecom/'
LINE = dict(customer_id='C1001', line_id='L1002')
FIXED = {
    'set_network_mode_preference': dict(mode='4g_5g_preferred'),
    'enable_roaming': LINE,
    'refuel_data': dict(**LINE, gb_amount=2.0),
    **{'grant_' + p: dict(app_name='messaging', permission=p) for p in ('sms','storage')}
}
ACTIONS = ('toggle_airplane_mode', 'reseat_sim_card', 'toggle_data', 'toggle_roaming',
           'toggle_data_saver_mode','toggle_wifi_calling','disconnect_vpn',
           'set_network_mode_preference','grant_sms','grant_storage','enable_roaming',
           'refuel_data','reset_apn_settings','reboot_device')
READS = ('check_network_status', 'check_network_mode_preference','check_sim_status',
         'check_data_restriction_status','check_wifi_calling_status','check_vpn_status',
         'check_apn_settings','check_app_permissions','check_status_bar','run_speed_test','can_send_mms')

def project(name, args):
    if name == 'grant_app_permission':
        name = 'grant_' + str(args.get('permission'))
    if name in ACTIONS and args == FIXED.get(name, {}):
        return name

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Toolkit:
    def __init__(self, db):
        self.db = db

def fetch(repo, path):
    raw = (Path(repo)/path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != M[path]:
        raise ValueError('pinned input mismatch ' + path)
    return raw

def load(repo, name, ns):
    # Strip registration and framework imports. Keep model, transitions,
    # observable reads, state synchronization and reward predicates intact.
    path = SRC + name + '.py'
    tree = ast.parse(fetch(repo, path))
    body = []
    for st in tree.body:
        if isinstance(st, ast.ImportFrom) and (st.module.startswith('tau2.') or st.module == 'loguru'):
            continue
        if name == 'environment' and not isinstance(st, ast.ClassDef):
            continue
        if isinstance(st, ast.ClassDef):
            for f in st.body:
                if isinstance(f, ast.FunctionDef):
                    f.decorator_list = [d for d in f.decorator_list if not (
                        isinstance(d,ast.Call) and isinstance(d.func,ast.Name) and d.func.id=='is_tool')]
            if name == 'environment':
                st.body = [f for f in st.body if isinstance(f, ast.FunctionDef) and f.name=='sync_tools']
        if isinstance(st,(ast.Import,ast.ImportFrom,ast.ClassDef,ast.FunctionDef,ast.Assign,ast.AnnAssign)):
            body.append(st)
    tree.body = body
    mod = types.ModuleType('_tau_offline_' + name)
    sys.modules[mod.__name__] = mod
    mod.__dict__.update(ns)
    exec(compile(tree, path, 'exec'), mod.__dict__)
    ns.update({k:v for k,v in mod.__dict__.items() if getattr(v,'__module__',None)==mod.__name__})

class Suite:
    def __init__(self, repo):
        self.repo = Path(repo)
        ns = dict(ToolKitBase=Toolkit, Environment=object, DB=BaseModel, BaseModelNoExtra=Strict,
                  Tool=object, TelecomRegionalSettings=object, logger=logging.getLogger('simulation'),
                  TELECOM_DB_PATH=self.repo/DATA/'db.toml', get_today=lambda: date(2025,2,25))
        fetch(repo,'src/tau2/environment/environment.py')
        for name in ('data_model','user_data_model','tools','user_tools','environment'):
            load(repo, name, ns)
        self.ns = ns
        self.db, self.udb = [ns[k].model_validate(tomllib.loads(fetch(repo, DATA+f).decode()))
            for k,f in [('TelecomDB','db.toml'),('TelecomUserDB','user_db.toml')]]
        self.tasks = {q['id']: q for q in json.loads(fetch(repo, DATA+'tasks.json'))}
        s = json.loads(fetch(repo, DATA+'split_tasks.json'))
        assert set(s['full']) == self.tasks.keys()
        self.groups = {k:s[k] for k in ('train','test')}
        self.groups['extra'] = sorted(self.tasks.keys() - set(s['train']) - set(s['test']))
        assert list(map(len,self.groups.values())) == [74,40,2171]
        assert set(s['train']).isdisjoint(s['test'])

    def reset(self, key):
        w = self.ns['TelecomEnvironment']()
        w.tools = self.ns['TelecomTools'](self.db.model_copy(deep=True))
        w.user_tools = self.ns['TelecomUserTools'](self.udb.model_copy(deep=True))
        w.sync_tools()
        init = self.tasks[key]['initial_state']
        assert not init['initialization_data'] and not init['message_history']
        for action in init['initialization_actions']:
            f = w.user_tools if action['env_type']=='user' else w.tools
            getattr(f,action['func_name'])(**action['arguments'])
            w.sync_tools()
        return w

    def goal(self, key):
        u = self.tasks[key]['user_scenario']['instructions']
        s = u['reason_for_call'].lower()
        goal = 'mms' if 'mms' in s else 'data' if 'mobile data' in s else 'service'
        return goal, 'abroad' in u['known_info'].lower()

    def score(self, w, key):
        c = self.tasks[key]['evaluation_criteria']
        if c['reward_basis'] != ['ENV_ASSERTION']:
            assert any(x['name']=='transfer_to_human_agents' for x in c['actions'])
            return False
        assert c['env_assertions']
        for a in c['env_assertions']:
            f = w.user_tools if a['env_type']=='user' else w.tools
            if getattr(f, a['func_name'])(**a['arguments']) != a['assert_value']:
                return False
        return True

def act(w, name):
    if name not in ACTIONS:
        raise ValueError('unavailable action')
    obj = w.tools if name in ('enable_roaming','refuel_data') else w.user_tools
    fn = 'grant_app_permission' if name.startswith('grant_') else name
    getattr(obj,fn)(**FIXED.get(name,{}))
    w.sync_tools()

def observe(w):
    out = {}
    for k in READS:
        a = ('messaging',) if k == 'check_app_permissions' else ()
        out[k] = getattr(w.user_tools,k)(*a)
        w.sync_tools()
    u = w.tools.get_data_usage(**LINE)
    w.sync_tools()
    out['exhausted'] = u['data_used_gb'] >= u['data_limit_gb'] + u['data_refueling_gb']
    x = w.tools.get_details_by_id(LINE['line_id'])
    w.sync_tools()
    out['line'] = (x.roaming_enabled,str(x.status))
    return out
