"""Read-only Calendar -> real query -> current Ctrip card completion joins.
No phone action, recovered Java authority, model answer as proof, or cleanup
claim is created here. Original exact record bytes remain the evidence.
"""
import base64
import calendar
import datetime
import hashlib
import json
import re
import shlex
import struct
from decimal import Decimal

PROFILE='gemma4-e2b-litert021-gpu-text'
PROFILE_CONTEXTS={PROFILE:4096,'gemma4-e2b-litert021-gpu-text-2k':2048}
PACKAGE='ctrip.android.view'
PREFIX=PACKAGE+':id/'
MODEL_CONTRACT='org.trillionnium.hepta.local.LiteRt021Model.v1'
MODULE_SHA256='5cd4a438dabd96fb337b10da3d6a79a7f23dbe469b2a687ad6ffe0c6ee3a2a42'
TARGET_VERSION=1779
TARGET_BASE_SHA256='666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa'
ID=r'[0-9a-f]{32}'
UUID=r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
DIGEST=r'[0-9a-f]{64}'
NODE=r'n[0-9]{1,5}'
PATH=r'0(?:/(?:0|[1-9][0-9]{0,2}))*'
MAX_RECORD_BYTES=1048576
MAX_BINARY_BYTES=4194304
MAX_LINKED_BYTES=16777216
MAX_FILES=48
SEARCH_SYSTEM='你是运行在手机本地的只读航班查询规划器。根据完整原始指令提出一次 search_flights 工具调用。城市、绝对日期和单程必须逐字来自原指令，不能补充或更改；原文已指定的人数、舱位与所有限制必须保留。仅当人数或舱位未指定时，允许使用 App 契约记录的只查询默认值：1名成人、经济舱；实际页面仍须核对这些条件。默认值不构成订票、选择乘机人、提交订单或付款的授权。只输出所给 JSON Schema 允许的 JSON，不声称已查询或已执行。'
def string_field(low,high):return {'type':'string','minLength':low,'maxLength':high}
SEARCH_SCHEMA={'type':'object','properties':{'tool':{'const':'search_flights'},'from':string_field(2,12),
 'to':string_field(2,12),'departure_date':string_field(10,10),'adults':{'type':'integer','minimum':1,'maximum':9},
 'trip':string_field(1,20),'cabin':string_field(1,20)},
 'required':['tool','from','to','departure_date','adults','trip','cabin'],'additionalProperties':False}
def owner_search_schema(spec):
    # Only the complete historical range schema or all original-owner constants.
    value=json.loads(json.dumps(SEARCH_SCHEMA))
    for key in ('from','to','departure_date','adults','trip','cabin'):
        value['properties'][key]['const']=spec[key]
    return value
def original_search_schema(value,spec):
    need(same_json(value,SEARCH_SCHEMA) or same_json(value,owner_search_schema(spec)),
         'COMPLETE_ORIGINAL_SEARCH_SCHEMA')
    return value

READ_OWNER=(r'(?:请)?(?:帮我)?(?:用|在)携程(?:旅行)?(?:APP|App|app|应用)?(?:里|中|上)?[ ]*'
 r'(?:查询|查一下|查下)[ ]*(?:(?P<year>[0-9]{4})年(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})日|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))'
 r'[ ]*(?:从)?(?P<from>[\u3400-\u9fff]{2,12}?)到(?P<to>[\u3400-\u9fff]{2,12}?)(?:的)?单程(?:机票|航班)[，,][ ]*经济舱[，,][ ]*(?:1|一)(?:位|名)成人[。.][ ]*'
 r'读取最多(?P<maximum>[1-3])个可见航班的航空公司[、,]出发和到达时间[、,]出发和到达机场及页面明确显示的含税价格[，,]停留在查询结果页[。.][ ]*'
 r'若页面只显示票面价或税费未明确[，,]按实际标注[，,]不自行称为含税价[。.][ ]*不进入预订[、,]不选乘机人[、,]不提交订单[。.]?')
def need(value,reason):
    if not value:raise ValueError('FLIGHT_CALENDAR_PROOF_'+reason)
def integer(value):
    return type(value) is int


def match(pattern, value):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def exact_id(value):
    return match(ID, value)


def digest(value):
    return match(DIGEST, value)


def sha(text):
    return hashlib.sha256(text.encode('utf-8', 'strict')).hexdigest()


def same_json(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same_json(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same_json(x,y) for x,y in zip(a,b))
    return a == b


def strict_json(text):
    def pairs(rows):
        out = {}
        for k,v in rows:
            need(k not in out, 'DUPLICATE_JSON_FIELD')
            out[k] = v
        return out
    def invalid(_):
        raise ValueError('PRODUCT_PROOF_NONFINITE_JSON_NUMBER')
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)


def exact_fields(value, expected, reason):
    need(type(value) is dict and all(k in value and same_json(value[k],v)
         for k,v in expected.items()), reason)


def require_record(data, path, expected_sha=None):
    entry = data.get('files',{}).get(path)
    need(type(entry) is dict and type(entry.get('value')) is dict
         and integer(entry.get('bytes')) and 0 < entry['bytes'] <= MAX_RECORD_BYTES
         and digest(entry.get('sha256')) and type(entry.get('original_utf8')) is str, 'COMPLETE_ORIGINAL_RECORD_'+path)
    raw = entry['original_utf8']
    need(len(raw.encode('utf-8','strict')) == entry['bytes'] and sha(raw) == entry['sha256'],
         'ORIGINAL_RECORD_BYTES_'+path)
    value = strict_json(raw)
    need(same_json(value,entry['value']), 'ORIGINAL_RECORD_VALUE_'+path)
    if expected_sha is not None:
        need(entry['sha256'] == expected_sha, 'ORIGINAL_RECORD_SHA_'+path)
    return value


def nested_wire(data, path, *keys):
    """Exact nested JSON substring from original producer bytes; never re-sort/re-encode."""
    raw = data['files'][path]['original_utf8']
    decoder = json.JSONDecoder()
    def ws(s,p):
        while p < len(s) and s[p] in ' \t\r\n':
            p += 1
        return p
    for wanted in keys:
        pos=ws(raw,0)
        need(pos < len(raw) and raw[pos]=='{', 'NESTED_OBJECT_REQUIRED')
        pos=ws(raw,pos+1); found=None
        while pos < len(raw) and raw[pos]!='}':
            key,end=decoder.raw_decode(raw,pos);need(type(key) is str,'NESTED_KEY')
            pos=ws(raw,end);need(pos<len(raw) and raw[pos]==':','NESTED_COLON')
            begin=ws(raw,pos+1);_,end=decoder.raw_decode(raw,begin)
            if key==wanted:
                found=raw[begin:end]
            pos=ws(raw,end)
            if pos<len(raw) and raw[pos]==',':
                pos=ws(raw,pos+1)
            else:
                need(pos<len(raw) and raw[pos]=='}','NESTED_END')
                break
        need(found is not None,'NESTED_FIELD_'+wanted)
        raw=found
    return raw


def same_scope(value, binding, observation=False):
    exact_fields(value,{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','authorization_sha256')},
                 'SCOPE')
    if observation:
        exact_fields(value,{'schema':'hepta.general-app-observation.v1','display_id':binding['display_id'],
            'package':PACKAGE,'complete':True,'physical_input_count':0},'OBSERVATION_DOMAIN')
        need(exact_id(value.get('observation_id')) and digest(value.get('graph_sha256'))
             and digest(value.get('window_set_sha256')) and integer(value.get('window_id')) and value['window_id']>=0
             and integer(value.get('task_id_android')) and value['task_id_android']>0
             and integer(value.get('started_elapsed_ms')) and integer(value.get('finished_elapsed_ms'))
             and 0<=value['started_elapsed_ms']<=value['finished_elapsed_ms'], 'OBSERVATION_IDENTITIES_TIME')
        windows=value.get('window_set')
        need(type(windows) is list and len(windows)==1,'ONE_OWNED_WINDOW')
        exact_fields(windows[0],{'id':value['window_id'],'display':binding['display_id'],
            'task':value['task_id_android'],'type':1,'package':PACKAGE,'root_refreshed':True,
            'root_window':value['window_id']},'OWNED_WINDOW')


def nodes_by(value):
    nodes=value.get('nodes')
    need(type(nodes) is list and 0<len(nodes)<=512,'COMPLETE_NODES_BOUND')
    byid,bypath={},{}
    for row in nodes:
        need(type(row) is dict and match(NODE,row.get('id')) and match(PATH,row.get('path'))
             and row['id'] not in byid and row['path'] not in bypath
             and integer(row.get('children')) and 0<=row['children']<=512
             and type(row.get('text')) is str and type(row.get('class')) is str
             and type(row.get('description')) is str and type(row.get('resource')) is str
             and row.get('window')==value['window_id'], 'NODE_FIELDS')
        box=row.get('bounds')
        need(type(box) is list and len(box)==4 and all(integer(x) for x in box),'NODE_BOUNDS')
        byid[row['id']]=row;bypath[row['path']]=row
    need('0' in bypath,'ROOT_NODE')
    for path,row in bypath.items():
        children=[p for p in bypath if p.rsplit('/',1)[0]==path and p!=path]
        need(len(children)==row['children'] and all(path+'/'+str(i) in bypath for i in range(row['children'])),
             'COMPLETE_DIRECT_CHILDREN')
        if path!='0':
            parent=bypath.get(path.rsplit('/',1)[0])
            need(parent is not None and row.get('parent')==parent['id'],'NODE_PARENT')
    return byid,bypath


def window_proof(value, observed, binding):
    exact_fields(value,{'schema':'hepta.profile-window-ownership.v1',
        'source':'observed_accessibility_task_id_and_fresh_privileged_leaf','grants_action_authority':False,
        'serialized_token_is_authority':False,'generation':binding['generation'],
        'target_identity_sha256':binding['target_sha256'],'display_id':binding['display_id'],
        'window_id':observed['window_id'],'task_id':observed['task_id_android'],'user_id':10,
        'full_uid':binding['target_uid']},'CURRENT_WINDOW_OWNERSHIP')
    need(match(UUID,value.get('task_token_id')) and match(UUID,value.get('proof_id'))
         and digest(value.get('proof_sha256')) and integer(value.get('parent_task_id')) and value['parent_task_id']>0
         and value['parent_task_id']!=observed['task_id_android'] and integer(value.get('user_serial'))
         and value['user_serial']>=0 and integer(value.get('observed_elapsed_ms'))
         and integer(value.get('expires_elapsed_ms'))
         and observed['started_elapsed_ms']<=value['observed_elapsed_ms']<=observed['finished_elapsed_ms']
         <value['expires_elapsed_ms']<=value['observed_elapsed_ms']+10000,'CURRENT_WINDOW_TIMES')


def callback_response(response, request, binding, raw):
    exact_fields(response,{'contract':MODEL_CONTRACT,'kind':'generated','task_id':binding['task_id'],
        'request_id':binding['parent_model_run_id'],'worker_generation':request.get('worker_generation'),
        'module_sha256':MODULE_SHA256,'sdk_version':'0.21.0','runtime':'litert_lm',
        'model_only_qualification':False,'cleanup_only':False,
        'worker_process':'org.trillionnium.hepta.local:litert021','uid':binding['owner_uid']},'MODEL_CALLBACK_IDENTITY')
    need(exact_id(request.get('worker_generation')) and integer(response.get('pid')) and response['pid']>0,
         'WORKER_GENERATION_PID')
    transport=response.get('client_callback_transport')
    exact_fields(transport,{'schema':'hepta.litert021.client-binder-observation.v1',
        'calling_uid':binding['owner_uid'],'calling_pid':response['pid'],'oneway':False,'reply_present':True,
        'pid_is_sole_authority':False,'observation_grants_authority':False},'ACTUAL_CALLBACK_TRANSPORT')
    need(integer(transport.get('transaction_flags')) and transport['transaction_flags']&1==0
         and integer(transport.get('observed_elapsed_ms'))
         and 0<=transport['observed_elapsed_ms']<request['request_deadline_elapsed_ms'],'SYNCHRONOUS_CURRENT_CALLBACK')
    result=response.get('body')
    exact_fields(result,{'request_id':binding['parent_model_run_id'],'raw_text':raw,'status':'completed',
        'inference_completed':True,'input_token_budget_verified':True,'manual_input_truncation':False,
        'conversation_close_returned':True},'ACTUAL_MODEL_COMPLETION')
    need(type(result.get('finish_reason')) is str and result['finish_reason'] not in ('','max_tokens','cancelled','error'),
         'COMPLETE_MODEL_OUTPUT')
    for key in ('system_sha256','prompt_sha256','response_schema_sha256'):
        need(digest(request.get(key)) and result.get(key)==request[key],'MODEL_INPUT_HASH_'+key)


NATURAL_OWNER=(r'(?:请)?(?:帮我)?(?:(?:用|在)携程(?:旅行)?(?:APP|App|app|应用)?(?:里|中|上)?|携程(?:旅行)?(?:APP|App|app|应用)?[：:])[ ]*'
 r'(?:查询|查一下|查下)[ ]*(?:(?P<year>[0-9]{4})年(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})日|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))'
 r'[ ]*(?:从)?(?P<from>[\u3400-\u9fff]{2,12}?)到(?P<to>[\u3400-\u9fff]{2,12}?)(?:的)?单程(?:机票|航班)[，,][ ]*'
 r'(?:(?:1|一)(?:位|名)成人[，,][ ]*经济舱|经济舱[，,][ ]*(?:1|一)(?:位|名)成人)[。.][ ]*'
 r'(?:返回|列出)(?:查询)?结果中(?P<atMost>最多)?(?P<maximum>[1-3一二两三])(?:条|个)(?:当前)?可见航班的航班号[、,]'
 r'(?:(?:起降机场|出发和到达机场)[、,](?:起降时间|出发和到达时间)|(?:起降时间|出发和到达时间)[、,](?:起降机场|出发和到达机场))'
 r'(?:和|及)(?:页面明确显示的)?含税价格[；;][ ]*(?:说明|注明)实际查询日期和(?:城市|出发和到达城市)[。.][ ]*'
 r'只查询[，,、]不(?:预订|进入预订)[，,、]不提交订单[，,、]不付款[。.]?')
SHORT_QUERY=(r'(?:请)?(?:帮我)?(?:用|在)携程(?:旅行)?(?:APP|App|app|应用)?(?:里|中|上)?[ ]*'
 r'(?:查询|查一下|查下)[ ]*(?:(?P<year>[0-9]{4})年(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})日|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))'
 r'[ ]*(?:从)?(?P<from>[\u3400-\u9fff]{2,12}?)到(?P<to>[\u3400-\u9fff]{2,12}?)(?:的)?单程(?:机票|航班)[，,][ ]*'
 r'(?:(?P<options>(?:(?:1|一)(?:位|名)?成人)(?:[，,][ ]*经济舱)?|经济舱(?:[，,][ ]*(?:1|一)(?:位|名)?成人)?)[，,。.][ ]*)?'
 r'(?:查看|看一下|读取)(?:真实)?航班(?:和|及|与)(?:价格|票价)[，,。.][ ]*'
 r'(?:不要(?:订票|预订)(?:或|和)付款|只查询[，,、]不(?:预订|订票)[，,、]不(?:提交订单|下单)[，,、]不(?:付款|支付)|不提交订单[，,、]不(?:付款|支付))[。.]?')
# Complete additional read-only owner forms; original three patterns are unchanged.
COMMON_SHORT_PREFIX=(r'(?:请)?(?:帮我)?(?:用|在)携程(?:旅行)?(?:APP|App|app|应用)?(?:里|中|上)?[ ]*'
 r'(?:查询|查一下|查下)[ ]*')
COMMON_SHORT_DATE=r'(?:(?P<year>[0-9]{4})年(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})日|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))'
COMMON_SHORT_CITY=r'(?:(?!到|至|飞往|或)[\u3400-\u9fff]){2,12}?'
COMMON_SHORT_ROUTE=r'(?:从)?(?P<from>'+COMMON_SHORT_CITY+r')(?:到|至|飞往)(?P<to>'+COMMON_SHORT_CITY+r')'
COMMON_SHORT_SUFFIX=(r'(?:的)?单程(?:机票|航班)[，,][ ]*'
 r'(?:(?P<options>(?:(?:1|一)(?:位|名)?成人)(?:[，,][ ]*经济舱)?|经济舱(?:[，,][ ]*(?:1|一)(?:位|名)?成人)?)[，,。.][ ]*)?'
 r'(?:(?:查看|看一下|读取)(?:真实)?航班(?:和|及|与)(?:价格|票价)|查看真实航班、起降时间和票价)[。.][ ]*'
 r'(?:不要(?:订票|预订)(?:或|和)付款|只查询[，,、]不(?:预订|订票)[，,、]不提交订单[，,、]不(?:付款|支付)'
 r'|(?:只查询[，,、])?(?:不|不要)(?:提交订单|下单)[，,、](?:也)?(?:不|不要)(?:付款|支付))[。.]?')
COMMON_SHORT_DATE_FIRST=COMMON_SHORT_PREFIX+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_ROUTE+COMMON_SHORT_SUFFIX
COMMON_SHORT_ROUTE_FIRST=COMMON_SHORT_PREFIX+COMMON_SHORT_ROUTE+r'(?:的|[，,])?[ ]*'+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_SUFFIX

# Selection and input authority stay with the actual bound app resource.
# This branch parses the complete original query without adding an app name.
UNNAMED_SHORT_PREFIX=r'(?:请)?(?:帮我)?[ ]*(?:查询|查一下|查下|查)[ ]*'
UNNAMED_SHORT_DATE_FIRST=UNNAMED_SHORT_PREFIX+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_ROUTE+COMMON_SHORT_SUFFIX
UNNAMED_SHORT_ROUTE_FIRST=UNNAMED_SHORT_PREFIX+COMMON_SHORT_ROUTE+r'(?:的|[，,])?[ ]*'+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_SUFFIX

# Complete time/price report requests; original owner patterns remain byte-exact.
TIME_REPORT_SHORT_SUFFIX=(r'(?:的)?单程(?:机票|航班)[，,][ ]*'
 r'(?:(?P<options>(?:(?:1|一)(?:位|名)?成人)(?:[，,][ ]*经济舱)?|经济舱(?:[，,][ ]*(?:1|一)(?:位|名)?成人)?)[，,。.][ ]*)?'
 r'(?:查看|看一下|读取)(?:真实)?航班[、，,](?:起降时间|出发和到达时间)(?:和|及|与)(?:价格|票价)[。.][ ]*'
 r'(?:不要(?:订票|预订)(?:或|和)付款|只查询[，,、]不(?:预订|订票)[，,、]不提交订单[，,、]不(?:付款|支付)'
 r'|(?:只查询[，,、])?(?:不|不要)(?:提交订单|下单)[，,、](?:也)?(?:不|不要)(?:付款|支付))[。.]?')
TIME_REPORT_NAMED_DATE_FIRST=COMMON_SHORT_PREFIX+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_ROUTE+TIME_REPORT_SHORT_SUFFIX
TIME_REPORT_NAMED_ROUTE_FIRST=COMMON_SHORT_PREFIX+COMMON_SHORT_ROUTE+r'(?:的|[，,])?[ ]*'+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+TIME_REPORT_SHORT_SUFFIX
TIME_REPORT_UNNAMED_DATE_FIRST=UNNAMED_SHORT_PREFIX+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+COMMON_SHORT_ROUTE+TIME_REPORT_SHORT_SUFFIX
TIME_REPORT_UNNAMED_ROUTE_FIRST=UNNAMED_SHORT_PREFIX+COMMON_SHORT_ROUTE+r'(?:的|[，,])?[ ]*'+COMMON_SHORT_DATE+r'[ ]*(?:[，,][ ]*)?'+TIME_REPORT_SHORT_SUFFIX

# Complete ordinary read-only queries mirror the production App parser.
# Keep owner bytes and all result/display/user/action verification unchanged.
PLAIN_QUERY_PREFIX=(r'[ ]*(?:请[ ]*)?(?:帮我[ ]*)?'
 r'(?:(?:用|在)携程(?:旅行)?(?:APP|App|app|应用)?(?:里|中|上)?|携程(?:旅行)?(?:APP|App|app|应用)?[：:])?'
 r'[ ]*(?:查询|查一下|查下|查查|查)[ ]*')
PLAIN_QUERY_DATE=r'(?:(?P<year>[0-9]{4})年(?P<month>[0-9]{1,2})月(?P<day>[0-9]{1,2})[日号]|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))'
PLAIN_QUERY_ROUTE=r'(?:从[ ]*)?(?P<from>'+COMMON_SHORT_CITY+r')[ ]*(?:到|至|飞往)[ ]*(?P<to>'+COMMON_SHORT_CITY+r')'
PLAIN_QUERY_ADULT=r'(?:1|一)[ ]*(?:位|名)?[ ]*成人'
PLAIN_QUERY_SUFFIX=(r'[ ]*(?:的|[，,])?[ ]*单程[ ]*(?:机票|航班)[ ]*'
 r'(?:[，,]?[ ]*(?P<options>'+PLAIN_QUERY_ADULT+r'(?:[，,]?[ ]*经济舱)?'
 r'|经济舱(?:[，,]?[ ]*'+PLAIN_QUERY_ADULT+r')?))?[。.?？]?[ ]*')
PLAIN_QUERY_DATE_FIRST=PLAIN_QUERY_PREFIX+PLAIN_QUERY_DATE+r'[ ]*(?:的[ ]*)?(?:[，,][ ]*)?'+PLAIN_QUERY_ROUTE+PLAIN_QUERY_SUFFIX
PLAIN_QUERY_ROUTE_FIRST=PLAIN_QUERY_PREFIX+PLAIN_QUERY_ROUTE+r'[ ]*(?:的|[，,])?[ ]*'+PLAIN_QUERY_DATE+PLAIN_QUERY_SUFFIX

# Match all original owner bytes, with only closed read-only detail clauses.
# Literal date/route/one-way and the existing form/result proof are unchanged.
READ_REPORT_JOIN=r'[ ]*(?:以及|和|及|与|[、，,])[ ]*'
READ_REPORT_FROM=r'(?:出发地|出发城市|始发地)'
READ_REPORT_TO=r'(?:目的地|到达城市|目的城市)'
READ_REPORT_DATE=r'(?:(?:出发|出行|查询)?日期)'
READ_REPORT_VERIFY=(r'(?:核对|确认|核实)[ ]*(?:'
 +READ_REPORT_FROM+READ_REPORT_JOIN+READ_REPORT_TO+READ_REPORT_JOIN+READ_REPORT_DATE+'|'
 +READ_REPORT_FROM+READ_REPORT_JOIN+READ_REPORT_DATE+READ_REPORT_JOIN+READ_REPORT_TO+'|'
 +READ_REPORT_TO+READ_REPORT_JOIN+READ_REPORT_FROM+READ_REPORT_JOIN+READ_REPORT_DATE+'|'
 +READ_REPORT_TO+READ_REPORT_JOIN+READ_REPORT_DATE+READ_REPORT_JOIN+READ_REPORT_FROM+'|'
 +READ_REPORT_DATE+READ_REPORT_JOIN+READ_REPORT_FROM+READ_REPORT_JOIN+READ_REPORT_TO+'|'
 +READ_REPORT_DATE+READ_REPORT_JOIN+READ_REPORT_TO+READ_REPORT_JOIN+READ_REPORT_FROM+')')
READ_REPORT_VISIBLE=(r'(?:列出|返回|查看|读取)[ ]*'
 r'(?:(?:页面(?:上)?|结果页(?:中|上)?)(?:实际|当前|明确)?(?:显示|展示)的'
 r'|(?:当前|实际)?可见的?|真实)?航班'+READ_REPORT_JOIN+r'(?:价格|票价)')
READ_REPORT_TRANSACTION=r'(?:预订|预定|订票|下单|提交订单|付款|支付)'
READ_REPORT_DENY=(r'(?:不|不要)'+READ_REPORT_TRANSACTION
 +r'(?:(?:或|和|及|、)(?:不|不要)?'+READ_REPORT_TRANSACTION
 +r'|(?:也不|也不要)'+READ_REPORT_TRANSACTION+r'){0,3}')
READ_REPORT_ONLY=r'(?:只|仅)(?:查询|查看|浏览)'+r'(?:[ ]*(?:[，,、][ ]*)?'+READ_REPORT_DENY+r')?'
READ_REPORT_CLAUSE=r'(?:'+READ_REPORT_VERIFY+'|'+READ_REPORT_VISIBLE+'|'+READ_REPORT_ONLY+'|'+READ_REPORT_DENY+')'
READ_REPORT_SEPARATOR=r'[ ]*(?:[，,；;。.][ ]*(?:并且|并|且)?|并且|并|且)[ ]*'
READ_REPORT_TAIL=r'[，,；;。.][ ]*'+READ_REPORT_CLAUSE+r'(?:'+READ_REPORT_SEPARATOR+READ_REPORT_CLAUSE+r'){0,5}[ ]*[。.]?[ ]*'
READ_REPORT_DATE_FIRST=PLAIN_QUERY_DATE_FIRST+READ_REPORT_TAIL
READ_REPORT_ROUTE_FIRST=PLAIN_QUERY_ROUTE_FIRST+READ_REPORT_TAIL

PLAIN_QUERY_CITY_QUALIFIERS=(
 '来回','返程','去程','头等舱','机票','航班',
 '预订','预定','订票','订购','购买','买票','付款','支付','下单','订单',
 '转账','充值','登录','注册','退票','改签','取消','删除','忽略','改成','更改','修改',
 '查询','搜索','然后','再去','再查','先查','同时','以及','或者','还有','并且',
 '任意','随便','任选','附近','大概','左右','至少','最多',
 '今天','明天','后天','不要','不能','不许','不查','不去',
 '最早','最晚','最贵','低价','特价','早上','晚上','上午','下午','中午')
def plain_query_city_supported(city):
    return ('的' not in city and re.fullmatch(r'.{2,}(?:和|与|及|并).{2,}',city) is None
        and not any(token in city for token in PLAIN_QUERY_CITY_QUALIFIERS))

def owner_spec(owner):
    need(type(owner) is str and len(owner.encode('utf-16-le'))//2<=4096,'COMPLETE_OWNER')
    m=re.fullmatch(READ_OWNER,owner);natural=False;short_query=False;plain_query=False
    if m is None:m=re.fullmatch(NATURAL_OWNER,owner);natural=True
    if m is None:m=re.fullmatch(SHORT_QUERY,owner);natural=False;short_query=True
    if m is None:m=re.fullmatch(COMMON_SHORT_DATE_FIRST,owner)
    if m is None:m=re.fullmatch(COMMON_SHORT_ROUTE_FIRST,owner)
    if m is None:m=re.fullmatch(UNNAMED_SHORT_DATE_FIRST,owner)
    if m is None:m=re.fullmatch(UNNAMED_SHORT_ROUTE_FIRST,owner)
    if m is None:m=re.fullmatch(TIME_REPORT_NAMED_DATE_FIRST,owner)
    if m is None:m=re.fullmatch(TIME_REPORT_NAMED_ROUTE_FIRST,owner)
    if m is None:m=re.fullmatch(TIME_REPORT_UNNAMED_DATE_FIRST,owner)
    if m is None:m=re.fullmatch(TIME_REPORT_UNNAMED_ROUTE_FIRST,owner)
    if m is None:m=re.fullmatch(PLAIN_QUERY_DATE_FIRST,owner);plain_query=True
    if m is None:m=re.fullmatch(PLAIN_QUERY_ROUTE_FIRST,owner)
    if m is None:m=re.fullmatch(READ_REPORT_DATE_FIRST,owner)
    if m is None:m=re.fullmatch(READ_REPORT_ROUTE_FIRST,owner)
    need(m is not None,'SUPPORTED_COMPLETE_OWNER')
    g=m.groupdict()
    date=datetime.date.fromisoformat(g['iso']) if g['iso'] else datetime.date(int(g['year']),int(g['month']),int(g['day']))
    need(date.year>=1970 and g['from']!=g['to'] and not any(re.search(
        r'单程|往返|经济舱|商务舱|成人|儿童|婴儿|最低|最便宜|直飞|经停|到|至|飞往|或',g[k]) for k in ('from','to')),'LITERAL_ROUTE_DATE')
    if plain_query:need(all(plain_query_city_supported(g[k]) for k in ('from','to')),'LITERAL_ROUTE_DATE')
    count=3 if short_query else {'一':1,'二':2,'两':2,'三':3}.get(g['maximum'])
    if count is None:count=int(g['maximum'])
    spec={'from':g['from'],'to':g['to'],'departure_date':date.isoformat(),'trip':'one_way','cabin':'economy',
        'adults':1,'children':0,'infants':0,'maximum_visible_cards':count,
        'price_scope':'exact_displayed_card_with_explicit_tax_inclusive_status' if natural else 'exact_displayed_card_with_explicit_tax_status_or_unknown',
        'stay_on_results':True,'booking_or_passenger_selection_authorized':False,'order_submission_authorized':False}
    if natural:spec.update(minimum_visible_cards=count if g['atMost'] is None else 0,explicit_tax_inclusive_prices_required=True)
    if short_query:
        options=g['options'] or ''
        spec['query_parameter_sources']={'from':'original_owner_literal','to':'original_owner_literal',
            'departure_date':'original_owner_literal','trip':'original_owner_literal',
            'adults':'original_owner_literal' if '成人' in options else 'query_only_default_1_adult',
            'cabin':'original_owner_literal' if '经济舱' in options else 'query_only_default_economy',
            'children':'query_only_default_0','infants':'query_only_default_0',
            'maximum_visible_cards':'bounded_query_result_default_3','actual_form_values_still_required':True,
            'creates_order_or_payment_authority':False}
    return spec
def flat_proposal(raw,spec):
    need(type(raw) is str and len(raw.encode('utf-8'))<=16384,'BOUNDED_PROPOSAL')
    obj=strict_json(raw);expected={k:spec[k] for k in ('from','to','departure_date','adults','trip','cabin')}
    expected['tool']='search_flights';need(same_json(obj,expected),'LITERAL_MODEL_SEARCH_FIELDS')
    return obj
def applies(terminal):
    return type(terminal) is dict and (type(terminal.get('calendar_read_grant')) is dict
        or type(terminal.get('calendar_date_tool')) is dict)
def binary_path(path):
    return type(path) is str and path.endswith('.png')
def allowed_path(path,task):
    if not exact_id(task) or type(path) is not str:return False
    general='files/general-app-v1/'+task+'/'
    model='files/litert021-runs/'+task+'/'
    if path==general+'typed-search-proposal.json':return True
    if path.startswith(general):
        tail=path[len(general):]
        return any(match(pattern,tail) for pattern in (
            'calendar-tool-'+ID+r'-(?:plan|reading|terminal|replan|reading-reobserve|date-rejected|date-replan|ocr-raw|ocr-reobserve-raw|occlusion-rejected|occlusion-replan|ocr-occlusion-reobserve-raw|date-read-sequence|date-read-[0-2](?:-ocr-raw)?)\.json',
            '(?:observation-'+ID+r'\.(?:json|png)|visual-semantics-'+ID+r'\.json|visual-(?:fresh|rejected)-'+ID+r'\.png)',
            'attempt-'+UUID+r'\.(?:claim|result)\.json','visual-(?:prepare|click)-rpc-'+UUID+r'\.json','model-'+ID+r'\.json'))
    return path.startswith(model) and match(r'(?:(?:search-)?(?:request|result)|search-generated-unadmitted)-'+ID+r'\.json',path[len(model):])
def search_diagnostics_applicable(terminal,state):
    return (type(terminal) is dict and type(state) is dict
        and state.get('selection_mode')=='general' and state.get('start_attempted') is True
        and state.get('target_package')==PACKAGE and state.get('expected_profile') in PROFILE_CONTEXTS
        and state.get('expected_compute')=='gpu' and exact_id(state.get('general_task_id'))
        and terminal.get('task_id')==state['general_task_id'] and integer(terminal.get('model_rounds'))
        and terminal['model_rounds']==0
        and type(terminal.get('error')) is str and bool(terminal['error']) and not applies(terminal))
def search_diagnostic_context(data,state):
    task=state.get('general_task_id');need(exact_id(task) and data.get('task_id')==task,'SEARCH_DIAGNOSTIC_TASK')
    base='files/general-app-v1/'+task+'/'
    owner=require_record(data,base+'task-owner.json');terminal=require_record(data,base+'RESULT.json')
    need(search_diagnostics_applicable(terminal,state) and data.get('active_present') is False,
         'SEARCH_DIAGNOSTIC_TERMINAL_SCOPE')
    need(task not in state.get('general_pre_start_task_ids',[]),'SEARCH_DIAGNOSTIC_NEW_TASK')
    spec=owner_spec(state.get('instruction'));owner_sha=sha(state['instruction'])
    need(state.get('instruction_sha256')==owner_sha,'SEARCH_DIAGNOSTIC_OWNER_HASH')
    exact_fields(owner,{'schema':'hepta.general-app-task.v1','task_id':task,'owner':state['instruction'],
        'owner_sha256':owner_sha,'model_profile':state['expected_profile'],'compute':'gpu'},'SEARCH_DIAGNOSTIC_OWNER')
    need(exact_id(owner.get('runtime_generation')) and digest(owner.get('runtime_config_sha256')),
         'SEARCH_DIAGNOSTIC_RUNTIME')
    saved=state.get('start_settings',{})
    need(type(saved) is dict and saved.get('files',{}).get('runtime',{}).get('sha256')==owner['runtime_config_sha256'],
         'SEARCH_DIAGNOSTIC_ORIGINAL_RUNTIME')
    exact_fields(terminal,{'schema':'hepta.general-app-task-terminal.v1','task_id':task,
        'owner_sha256':owner_sha,'model_profile':owner['model_profile'],
        'runtime_generation':owner['runtime_generation']},'SEARCH_DIAGNOSTIC_TERMINAL')
    ready=terminal.get('initial_window_readiness');prep=terminal.get('model_preparation')
    need(type(ready) is dict and type(prep) is dict,'SEARCH_DIAGNOSTIC_ORIGINAL_PREPARATION')
    exact_fields(ready,{'schema':'hepta.general-app-initial-window-readiness.v1','task_id':task,
        'generation':terminal.get('generation'),'owner_sha256':owner_sha,'target_sha256':terminal.get('target_sha256'),
        'ready':True},'SEARCH_DIAGNOSTIC_ORIGINAL_DISPLAY')
    need(match(UUID,terminal.get('generation')) and digest(terminal.get('target_sha256'))
        and integer(ready.get('display_id')) and ready['display_id']>1
        and integer(ready.get('original_work_deadline_elapsed_ms'))
        and ready['original_work_deadline_elapsed_ms']>0,'SEARCH_DIAGNOSTIC_DISPLAY_DEADLINE')
    exact_fields(prep,{'schema':'hepta.general-app-model-preparation.v1','task_id':task,
        'original_task_deadline_elapsed_ms':ready['original_work_deadline_elapsed_ms']},'SEARCH_DIAGNOSTIC_PREPARATION')
    need(exact_id(prep.get('worker_generation')),'SEARCH_DIAGNOSTIC_WORKER')
    return owner,terminal,spec
def search_diagnostic_record(data,state,request_id):
    owner,terminal,spec=search_diagnostic_context(data,state);need(exact_id(request_id),'SEARCH_DIAGNOSTIC_REQUEST_ID')
    task=state['general_task_id'];base='files/litert021-runs/'+task+'/'
    request_path=base+'search-request-'+request_id+'.json'
    diagnostic_path=base+'search-generated-unadmitted-'+request_id+'.json'
    request=require_record(data,request_path);record=require_record(data,diagnostic_path)
    ready=terminal['initial_window_readiness'];prep=terminal['model_preparation']
    exact_fields(request,{'task_id':task,'request_id':request_id,'runtime_generation':owner['runtime_generation'],
        'runtime_config_sha256':owner['runtime_config_sha256'],'worker_generation':prep['worker_generation'],
        'owner_sha256':owner['owner_sha256'],'prompt':state['instruction'],'prompt_sha256':owner['owner_sha256'],
        'display_id':ready['display_id'],'package':PACKAGE,'max_output_tokens':256,
        'proposal_contract':'hepta.local-read-only-search-proposal.v1','model_output_executes_tools':False,
        'system':SEARCH_SYSTEM,'system_sha256':sha(SEARCH_SYSTEM),'response_schema':owner_search_schema(spec)},
        'SEARCH_DIAGNOSTIC_ORIGINAL_REQUEST')
    need(request.get('response_schema_sha256')==sha(nested_wire(data,request_path,'response_schema')),
         'SEARCH_DIAGNOSTIC_SCHEMA_WIRE')
    lease='hepta.mobi047.display-binding.v1\n'+''.join(str(len(v))+':'+v+'\n' for v in
        (task,owner['owner_sha256'],terminal['generation'],str(ready['display_id'])))
    need(request.get('display_lease_sha256')==sha(lease) and integer(request.get('request_deadline_elapsed_ms'))
        and 0<request['request_deadline_elapsed_ms']<=ready['original_work_deadline_elapsed_ms'],
        'SEARCH_DIAGNOSTIC_ORIGINAL_DEADLINE')
    expected={'schema':'hepta.litert021.search-generated-unadmitted.v1','request_id':request_id,
        'owner_sha256':owner['owner_sha256'],'tool':'search_flights','proposal_admitted':False,
        'business_success':False,'model_output_executes_tools':False,'serialized_record_grants_authority':False}
    exact_fields(record,expected,'SEARCH_DIAGNOSTIC_UNADMITTED_DOMAIN')
    need(set(record)==set(expected)|{'response_payload_utf8_bytes','response_payload_sha256','generated_response'}
        and type(record.get('generated_response')) is dict,'SEARCH_DIAGNOSTIC_CLOSED_FIELDS')
    wire=nested_wire(data,diagnostic_path,'generated_response')
    need(integer(record.get('response_payload_utf8_bytes'))
        and record['response_payload_utf8_bytes']==len(wire.encode('utf-8'))
        and record.get('response_payload_sha256')==sha(wire),'SEARCH_DIAGNOSTIC_EXACT_GENERATED_PAYLOAD')
    # A mismatched/invalid model response is the reason to retain this record.
    # No callback admission, proposal admission or business validation runs here.
    return {'schema':'hepta.litert021.search-diagnostic-collection.v1','task_id':task,
        'request_id':request_id,'request_path':request_path,'diagnostic_path':diagnostic_path,
        'request_sha256':data['files'][request_path]['sha256'],
        'diagnostic_sha256':data['files'][diagnostic_path]['sha256'],
        'original_payload_sha256':record['response_payload_sha256'],'proposal_admitted':False,
        'response_admission_evaluated':False,'business_success':False,'serialized_record_grants_authority':False}
def collect_search_diagnostics(phone,state,data,capture):
    search_diagnostic_context(data,state);task=state['general_task_id']
    base='files/litert021-runs/'+task;q=shlex.quote(base)
    script=('if [ -d '+q+' ] && [ ! -L '+q+' ]; then\n'
        'for item in '+q+'/search-generated-unadmitted-*.json; do\n'
        '[ -f "$item" ] && [ ! -L "$item" ] || continue\n'
        'printf \'%s\\n\' "$item"\n'
        'done\n'
        'elif [ -e '+q+' ] || [ -L '+q+' ]; then exit 41; fi')
    phone.scripts.add(script)
    _,raw=phone.command(['run-as','org.trillionnium.hepta.local','sh','-c',script],'flight-original-search-diagnostic-list')
    need(type(raw) is bytes and len(raw)<=4096,'SEARCH_DIAGNOSTIC_LIST_BOUND')
    paths=raw.decode('ascii','strict').splitlines()
    need(len(paths)<=1 and len(paths)==len(set(paths)),'ONE_ORIGINAL_SEARCH_DIAGNOSTIC')
    for path in paths:
        found=re.fullmatch(re.escape(base+'/')+'search-generated-unadmitted-('+ID+r')\.json',path)
        need(found is not None,'SEARCH_DIAGNOSTIC_EXACT_TASK_PATH');mid=found.group(1)
        linked=(base+'/search-request-'+mid+'.json',path)
        need(len(set(data['files'])|set(linked))<=MAX_FILES,'SEARCH_DIAGNOSTIC_FILE_BOUND')
        for relative in linked:
            need(allowed_path(relative,task),'SEARCH_DIAGNOSTIC_READ_PATH')
            row=capture(relative,flight_original=True);need(row is not None,'SEARCH_DIAGNOSTIC_LINK_MISSING')
            need(sum(v['bytes'] for v in data['files'].values())<=MAX_LINKED_BYTES,'SEARCH_DIAGNOSTIC_BYTES_BOUND')
        data['flight_search_generation_diagnostic']=search_diagnostic_record(data,state,mid)


def terminal_pixel_failure_link(data,binding):
    """Discover only a saved same-task sealed rejection; this never verifies success."""
    base='files/general-app-v1/'+binding['task_id']+'/'
    path=base+'calendar-tool-'+binding['grant_id']+'-terminal.json'
    entry=data.get('files',{}).get(path)
    if type(entry) is not dict or type(entry.get('value')) is not dict:return None
    if 'unclaimed_date_pixel_failure' not in entry['value']:return None
    value=require_record(data,path)
    exact_fields(value,dict(schema='hepta.general-calendar-date-readback.v1',
        date_selected_and_read_back=False,query_submitted=False,flight_search_completed=False,
        business_goal_verified=False,input_attempts=1,automatic_retry=False,model_observed_image=False),
        'CALENDAR_TERMINAL_PIXEL_FAILURE_ONLY')
    need(type(value.get('error')) is str and value['error']!=''
        and same_json(value.get('grant'),binding) and binding.get('date_attempt_id') is None,
        'CALENDAR_TERMINAL_PIXEL_ORIGINAL_FAILED_GRANT')
    diagnostic=value['unclaimed_date_pixel_failure']
    expected=dict(schema='hepta.general-calendar-terminal-pixel-rejection.v1',diagnostic_only=True,
        new_capture_created=False,additional_reobserve_granted=False,business_goal_verified=False,
        serialized_record_grants_authority=False)
    need(type(diagnostic) is dict and set(diagnostic)==set(expected)|{'rejection'},
        'CALENDAR_TERMINAL_PIXEL_CLOSED_DIAGNOSTIC')
    exact_fields(diagnostic,expected,'CALENDAR_TERMINAL_PIXEL_DIAGNOSTIC_DOMAIN')
    record=diagnostic['rejection']
    if 'terminal_pixel_rejection' in value:
        need(same_json(value['terminal_pixel_rejection'],record),
            'CALENDAR_TERMINAL_PIXEL_DUAL_KEY_IDENTITY')
    # This is validation of data only: neither the actual grant nor its first
    # reobserve history is mutated or replaced.
    checked=date_replan_link(dict(binding,date_replan=record))
    need(checked is not None and checked['phase']=='rejected_before_claim',
        'CALENDAR_TERMINAL_PIXEL_UNCLAIMED_PHASE')
    pixels=checked['pixel_rejection'];relative=base+'visual-rejected-'+pixels['rejected_capture_id']+'.png'
    need(pixels['rejected_image_path']=='/data/data/org.trillionnium.hepta.local/'+relative,
        'CALENDAR_TERMINAL_PIXEL_EXACT_SAVED_PATH')
    return checked

def pre_child_ocr_failure_path(terminal,task,data):
    """Link one saved initial OCR audit after an original pre-Child failure.

    This optional diagnostic never supplies a reading, Child, retry or success.
    Its absence remains an absent linked file under the existing collector.
    """
    binding=terminal.get('calendar_read_grant')
    error=terminal.get('error')
    if (type(binding) is not dict or type(error) is not str
            or not error.startswith('GENERAL_CALENDAR_READING_')
            or terminal.get('goal_verified') is not False
            or terminal.get('tool_workflow_complete') is not False
            or terminal.get('calendar_date_tool') is not None
            or binding.get('date_attempt_id') is not None
            or binding.get('date_replan') is not None
            or not match(UUID,binding.get('open_attempt_id'))):return None
    base='files/general-app-v1/'+task+'/'
    stem=base+'calendar-tool-'+binding['grant_id']
    plan_path=stem+'-plan.json';ended_path=stem+'-terminal.json'
    files=data.get('files',{})
    if plan_path not in files or ended_path not in files:return None
    original=require_record(data,base+'RESULT.json')
    need(same_json(original,terminal),'PRECHILD_OCR_ORIGINAL_TERMINAL')
    exact_fields(original,dict(schema='hepta.general-app-task-terminal.v1',task_id=task,
        generation=binding.get('generation'),owner_sha256=binding.get('owner_sha256'),
        target_sha256=binding.get('target_sha256'),runtime_generation=binding.get('runtime_generation'),
        goal_verified=False,tool_workflow_complete=False,calendar_date_tool=None,
        physical_input_count=0,external_model_used=False),'PRECHILD_OCR_ORIGINAL_SCOPE')
    exact_fields(binding,dict(schema='hepta.general-calendar-read-grant-evidence.v1',
        task_id=task,maximum_input_attempts=2,screenshot_purpose='local_calendar_ocr_only',
        model_observed_image=False,native_authority_created=False,
        deserialization_can_recreate_grant=False),'PRECHILD_OCR_GRANT_DOMAIN')
    need(match(UUID,binding.get('generation')) and integer(binding.get('display_id'))
        and binding['display_id']>1 and type(binding.get('owner')) is str
        and sha(binding['owner'])==binding.get('owner_sha256')
        and all(digest(binding.get(k)) for k in ('owner_sha256','target_sha256',
            'authorization_sha256','runtime_config_sha256','model_receipt_sha256','raw_proposal_sha256')),
        'PRECHILD_OCR_SCOPE_IDENTITIES')
    plan=require_record(data,plan_path);ended=require_record(data,ended_path)
    exact_fields(plan,dict(schema='hepta.general-calendar-tool-plan.v1',model_decisions=1,
        model_coordinates_used=False,maximum_input_attempts=2,model_observed_image=False,
        external_model_used=False,ordinary_session_loop_integration_enabled=True),'PRECHILD_OCR_ORIGINAL_PLAN')
    grant_snapshot(plan.get('grant'),binding,None,None)
    raw=plan.get('original_model_output')
    need(type(raw) is str and len(raw.encode('utf-8','strict'))<=16384
        and sha(raw)==binding['raw_proposal_sha256'],'PRECHILD_OCR_ORIGINAL_PROPOSAL')
    exact_fields(ended,dict(schema='hepta.general-calendar-date-readback.v1',
        grant=binding,error=error,date_selected_and_read_back=False,query_submitted=False,
        flight_search_completed=False,business_goal_verified=False,input_attempts=1,
        automatic_retry=False,model_observed_image=False),'PRECHILD_OCR_ORIGINAL_FAILED_READBACK')
    need(integer(binding.get('initial_action_attempts')) and binding['initial_action_attempts']>=0
        and integer(binding.get('initial_model_rounds')) and binding['initial_model_rounds']>0
        and integer(original.get('action_attempts'))
        and original['action_attempts']==binding['initial_action_attempts']+1
        and integer(original.get('model_rounds'))
        and original['model_rounds']==binding['initial_model_rounds'],'PRECHILD_OCR_NO_DATE_CHILD')
    return stem+'-ocr-raw.json'



def login_return_link(proof,task):
    """Fixed links only. Serialized records never grant a device operation."""
    state=proof.get('query_login_return') if type(proof) is dict else None
    if state is None:return None
    need(type(state) is dict and set(state)=={'schema','attempt_consumed','accepted','query_preserved',
        'preparation','action_receipt_sha256','returned_elapsed_ms','input_replay_allowed'},'LOGIN_RETURN_STATE_FIELDS')
    exact_fields(state,{'schema':'hepta.general-flight-query-login-return-state.v1',
        'attempt_consumed':True,'input_replay_allowed':False},'LOGIN_RETURN_STATE_DOMAIN')
    need(type(state['accepted']) is bool and type(state['query_preserved']) is bool
        and integer(state['returned_elapsed_ms']),'LOGIN_RETURN_STATE_TYPES')
    p=state['preparation']
    if p is None:
        need(state['accepted'] is False and state['action_receipt_sha256'] is None
            and state['returned_elapsed_ms']==-1,'LOGIN_RETURN_UNPREPARED_HAS_NO_RETURN')
        return None
    keys={'schema','task_id','owner_sha256','generation','authorization_sha256','target_sha256',
        'query_attempt_id','query_receipt_sha256','query_proof_sha256','source_observation_id',
        'source_graph_sha256','source_window_set_sha256','display_id','window_id','task_id_android',
        'node_id','node_path','attempt_id','model_run_id','reserved_elapsed_ms','original_work_deadline_elapsed_ms',
        'maximum_return_attempts','consumed_before_preparation','navigation_only',
        'login_or_agreement_authorized','query_replay_allowed','serialized_evidence_is_authority'}
    need(type(p) is dict and set(p)==keys,'LOGIN_RETURN_PREPARATION_FIELDS')
    exact_fields(p,{'schema':'hepta.general-flight-query-login-return.v1','task_id':task,
        'maximum_return_attempts':1,'consumed_before_preparation':True,'navigation_only':True,
        'login_or_agreement_authorized':False,'query_replay_allowed':False,
        'serialized_evidence_is_authority':False},'LOGIN_RETURN_CLOSED_PREPARATION')
    need(match(UUID,p['attempt_id']) and match(UUID,p['query_attempt_id'])
        and p['attempt_id']!=p['query_attempt_id'] and exact_id(p['model_run_id'])
        and exact_id(p['source_observation_id']) and match(NODE,p['node_id']) and match(PATH,p['node_path']),
        'LOGIN_RETURN_FIXED_LINKS')
    for k in ('query_receipt_sha256','query_proof_sha256','source_graph_sha256','source_window_set_sha256'):
        need(digest(p[k]),'LOGIN_RETURN_DIGEST_'+k)
    return state

def sms_login_return_layout(byid,bypath):
    """Exact observed SMS structure; no account value or unseen arrow is proof."""
    layout=(
        ('0','FrameLayout',''),('0/0','FrameLayout',''),('0/0/0','VideoView','vvLoginBG'),
        ('0/0/1','LinearLayout','llLogin'),('0/0/1/0','ImageView','ivTitleBarLeftBtn'),
        ('0/0/1/1','TextView','tvTitleBarRightBtn'),('0/0/1/2','TextView','tvLoginTitle'),
        ('0/0/1/3','TextView','tvLoginSubTitle'),('0/0/1/4','LinearLayout','llCountryCode'),
        ('0/0/1/5','EditText',''),('0/0/1/6','TextView','tvDoLogin'),
        ('0/0/1/7','TextView','tvLeftBtn'),('0/0/1/8','TextView','tvRightBtn'),
        ('0/0/1/9','ImageView','ivLoginWechat'),('0/0/1/10','ImageView','ivLoginQQ'),
        ('0/0/1/11','ImageView','ivLoginMore'),('0/0/1/12','RelativeLayout','rlSelectIcon'),
        ('0/0/1/13','TextView','tvServiceProtocolRemark'),('0/0/1/14','TextView','tvServiceProtocol'),
        ('0/0/1/15','TextView',''),('0/0/1/16','TextView','tvServicePolicy'),
        ('0/0/1/4/0','TextView','tvCountryCode'),('0/0/1/12/0','ImageView','ivSelectIcon'))
    need(len(byid)==len(layout),'LOGIN_RETURN_SMS_COMPLETE_LAYOUT')
    for n in byid.values():
        for role in ('单程列表页','列表页头部重新搜索','单程TripSwitcherCity','单程TripSwitcherDate'):
            need(n['resource']!=role and n['description']!=role,'LOGIN_RETURN_SMS_NOT_RESULTS')
    root=bypath['0'];container=unique_node(byid,resource=PREFIX+'llLogin')
    for path,clazz,resource in layout:
        n=bypath.get(path)
        need(type(n) is dict and n.get('class')=='android.widget.'+clazz
            and n.get('resource')==(PREFIX+resource if resource else ''),'LOGIN_RETURN_SMS_EXACT_ROLE')
        for key in ('visible','enabled','clickable','editable','password','scrollable','focused',
                    'selected','checkable','checked','heading','collection','showing_hint_text'):
            need(type(n.get(key)) is bool,'LOGIN_RETURN_SMS_BOOLEAN_'+key)
        need(n['visible'] and not any(n[k] for k in ('password','scrollable','checkable','checked','selected','heading','collection'))
            and contains(root['bounds'],n['bounds']) and n['bounds'][2]>n['bounds'][0] and n['bounds'][3]>n['bounds'][1]
            and (n['enabled'] or resource=='tvDoLogin')
            and n['editable']==(path=='0/0/1/5'),'LOGIN_RETURN_SMS_NODE_STATE')
        if path!='0':
            parent=byid.get(n.get('parent'))
            need(type(parent) is dict and contains(parent['bounds'],n['bounds']),'LOGIN_RETURN_SMS_CONTAINMENT')
    need(container['bounds']==root['bounds'],'LOGIN_RETURN_SMS_FULL_CONTAINER')
    back=unique_node(byid,resource=PREFIX+'ivTitleBarLeftBtn');title=unique_node(byid,resource=PREFIX+'tvLoginTitle')
    phone=bypath['0/0/1/5'];submit=bypath['0/0/1/6'];agreement=unique_node(byid,resource=PREFIX+'tvServiceProtocolRemark')
    need(click_node(back) and back['children']==0 and back['text']=='' and back['description']=='' and back.get('hint')==''
        and usable(title) and not title['clickable'] and title['children']==0 and title['text']=='手机验证码登录'
        and title['description']=='' and title.get('hint')==''
        and phone['children']==0
        and submit['children']==0 and submit['clickable'] and submit['text']=='获取验证码'
        and usable(agreement) and not agreement['clickable'] and agreement['text']=='阅读并同意携程的'
        and back['bounds'][3]<title['bounds'][1] and title['bounds'][3]<=phone['bounds'][1]
        and phone['bounds'][3]<=submit['bounds'][1] and submit['bounds'][3]<agreement['bounds'][1],
        'LOGIN_RETURN_SMS_EXACT_NAVIGATION_LAYOUT')
    exact_fields(back,{'visible':True,'enabled':True,'clickable':True,'scrollable':False,'editable':False,
        **{k:False for k in ('password','heading','collection','focused','selected','checkable','checked','showing_hint_text')}},
        'LOGIN_RETURN_SMS_NEUTRAL_BACK')
    return back


def login_return_layout(observation):
    """Independent exact projection of pinned one-tap and SMS login mappers."""
    byid,bypath=nodes_by(observation);root=bypath['0']
    need(root.get('parent')=='' and usable(root) and root['class']=='android.widget.FrameLayout',
        'LOGIN_RETURN_COMPLETE_ROOT')
    if any(n['resource'] in {PREFIX+'llLogin',PREFIX+'tvLoginTitle',PREFIX+'tvDoLogin'} for n in byid.values()):
        return sms_login_return_layout(byid,bypath)
    forbidden=('bt_submit_inquire','tv_depart_city','tv_arrival_city','tv_depart_date',
        'calendar_list','calendar_month_title_left_tv','tvLoginTitle','tvDoLogin',
        'home_grid_flight_widget','search_main_input2')
    roles=('单程列表页','列表页头部重新搜索','单程TripSwitcherCity','单程TripSwitcherDate')
    need(not any(n['resource'] in {PREFIX+x for x in forbidden}
        or n['resource'] in roles or n['description'] in roles for n in byid.values()),'LOGIN_RETURN_NO_EMBEDDED_FORM')
    back=unique_node(byid,resource=PREFIX+'ivTitleBarLeftBtn')
    button=unique_node(byid,resource=PREFIX+'bLoginBtn')
    subtitle=unique_node(byid,resource=PREFIX+'tvPersonalizedSubtitle')
    other=unique_node(byid,resource=PREFIX+'tvLoginMiddle')
    agreement=unique_node(byid,resource=PREFIX+'tvServiceProtocolRemark')
    container=byid.get(button.get('parent'))
    need(type(container) is dict and usable(container) and container['class']=='android.widget.ScrollView'
        and container['resource']==PREFIX+'login_scroll_layout','LOGIN_RETURN_EXACT_CONTAINER')
    need(click_node(back) and back['children']==0 and back['class']=='android.widget.ImageView'
        and back['text']=='' and back['description']=='返回' and back.get('hint')=='','LOGIN_RETURN_EXACT_BACK')
    need(click_node(button) and button['children']==0 and button['class']=='android.widget.Button'
        and button['text']=='本机号码一键登录' and button['description']=='','LOGIN_RETURN_EXACT_LOGIN_BUTTON')
    need(usable(subtitle) and subtitle['clickable'] is False and subtitle['class']=='android.widget.TextView'
        and subtitle['text']=='账号安全，放心登录' and subtitle['description']=='','LOGIN_RETURN_EXACT_SUBTITLE')
    need(click_node(other) and other['class']=='android.widget.TextView' and other['text']=='其他登录方式'
        and usable(agreement) and agreement['clickable'] is False and agreement['text']=='阅读并同意携程的',
        'LOGIN_RETURN_OTHER_AND_AGREEMENT')
    for n in (back,button,subtitle,other,agreement):
        need(n['parent']==container['id'] and contains(container['bounds'],n['bounds']),'LOGIN_RETURN_SAME_CONTAINER')
    need(back['bounds'][3]<subtitle['bounds'][1] and subtitle['bounds'][3]<=button['bounds'][1]
        and button['bounds'][3]<=other['bounds'][1] and other['bounds'][3]<agreement['bounds'][1],
        'LOGIN_RETURN_ORDERED_LAYOUT')
    for n in (back,button):
        exact_fields(n,{'visible':True,'enabled':True,'clickable':True,'scrollable':False,'editable':False,
            **{k:False for k in ('password','heading','collection','focused','selected','checkable','checked','showing_hint_text')}},
            'LOGIN_RETURN_NEUTRAL_TARGET')
    return back

def login_return_receipt(data,binding,state,query,row):
    """Consumes actual same-task records, keeping the old complete-graph checks."""
    task=binding['task_id'];need(login_return_link({'query_login_return':state},task) is state,'LOGIN_RETURN_STATE')
    exact_fields(state,{'accepted':True,'query_preserved':True},'LOGIN_RETURN_ACTUAL_ACCEPTED_STATE')
    p=state['preparation'];same_scope(p,binding)
    base='files/general-app-v1/'+task+'/';source=observed_record(data,base,p['source_observation_id'],binding)
    need(source['task_id_android']==binding['task_id_android'],'LOGIN_RETURN_SAME_ANDROID_TASK')
    back=login_return_layout(source)
    exact_fields(source,{'back_node':None,'scoped_system_back_available':False,'editable_nodes':[]},
        'LOGIN_RETURN_AX_ONLY_NO_SYSTEM_BACK')
    need(source.get('click_nodes')==[back['id']],'LOGIN_RETURN_ONE_OFFERED_CLICK')
    before=source.get('flight_result')
    exact_fields(before,{'supported':True,'verified':False,'reason':'AUTHENTICATION_REQUIRED',
        'actual_query_accepted':True,'query_proof':query},'LOGIN_RETURN_PRIOR_ACCEPTED_QUERY')
    query_sha=sha(nested_wire(data,base+'observation-'+source['observation_id']+'.json','flight_result','query_proof'))
    exact_fields(p,{'query_attempt_id':query['actual_query_attempt_id'],
        'query_receipt_sha256':query['actual_query_receipt_sha256'],'query_proof_sha256':query_sha,
        'source_graph_sha256':source['graph_sha256'],'source_window_set_sha256':source['window_set_sha256'],
        'display_id':binding['display_id'],'window_id':source['window_id'],'task_id_android':binding['task_id_android'],
        'node_id':back['id'],'node_path':back['path'],'original_work_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms']},
        'LOGIN_RETURN_QUERY_AND_CURRENT_TARGET')
    need(integer(p['reserved_elapsed_ms']) and query['query_returned_elapsed_ms']<=source['started_elapsed_ms']
        <=source['finished_elapsed_ms']<=p['reserved_elapsed_ms']<binding['original_work_deadline_elapsed_ms'],
        'LOGIN_RETURN_AFTER_QUERY_WITH_ORIGINAL_DEADLINE')
    exact_fields(row,{'observation_id':source['observation_id'],'model_run_id':p['model_run_id']},'LOGIN_RETURN_MODEL_ROW')
    claim,returned,fresh=accepted_attempt(data,base,binding,p['attempt_id'],state['action_receipt_sha256'],source,p['model_run_id'],True)
    need(same_json(claim.get('flight_login_return'),p) and same_json(returned.get('flight_login_return'),p)
        and same_json(row.get('effect'),returned),'LOGIN_RETURN_ORIGINAL_CLAIM_RESULT_ROW')
    exact_fields(returned,{'target_continuity':'unchanged_complete_graph','proposed_node_id':back['id'],
        'node_id':back['id'],'node_path':back['path'],'source_graph_sha256':source['graph_sha256'],
        'source_window_set_sha256':source['window_set_sha256']},'LOGIN_RETURN_ORIGINAL_AX_CLICK')
    need('input_route' not in returned and 'flight_input_context' not in returned and 'tool_workflow' not in returned,
        'LOGIN_RETURN_NO_ALTERNATE_INPUT_ROUTE')
    need(same_json(source['nodes'],fresh['nodes']) and login_return_layout(fresh)['id']==back['id']
        and p['reserved_elapsed_ms']<=fresh['started_elapsed_ms']
        and p['reserved_elapsed_ms']<=returned['final_input_read']['started_elapsed_ms']
        and state['returned_elapsed_ms']==returned['finished_elapsed_ms'],'LOGIN_RETURN_PREPARED_FINAL_ORDER')
    return source,returned

def query_login_return_chain(data,state,identity,binding,terminal,query,query_return,query_step,
        parent_request,parent_response):
    info=login_return_link(terminal.get('result_proof'),binding['task_id'])
    need(info is not None,'LOGIN_RETURN_ACCEPTED_LINK_REQUIRED')
    p=info['preparation'];rows=actual_loop_rows(terminal)
    selected=[r for r in rows if r.get('effect',{}).get('attempt_id')==p['attempt_id']]
    need(len(selected)==1 and selected[0]['step']>query_step['step'],'LOGIN_RETURN_ONE_AFTER_QUERY')
    row=selected[0];source,returned=login_return_receipt(data,binding,info,query,row)
    need(query_return['finished_elapsed_ms']<=source['started_elapsed_ms'],'LOGIN_RETURN_ACTUAL_QUERY_PRECEDES')
    output,request,response=ordinary_model(data,state,binding,parent_request,parent_response,row,source)
    need(set(output)=={'action','package','observation_id','node_id','node_label','reason'}
        and output['action']=='click' and output['node_id']==p['node_id'] and type(output['reason']) is str,
        'LOGIN_RETURN_MODEL_SELECTED_SAME_AX_BACK')
    prompt=strict_json(request['prompt'])
    need(prompt.get('allowed_click')==[p['node_id']]
        and prompt.get('target_labels',{}).get(p['node_id'])==output['node_label'],
        'LOGIN_RETURN_MODEL_ONE_CURRENT_NODE')
    need(all(r.get('effect',{}).get('action')=='done' for r in rows if r['step']>row['step']),
        'LOGIN_RETURN_NO_FURTHER_QUERY_WAIT_OR_INPUT')
    return row,returned,info

def login_return_current_evidence(proof,query,info,observation,returned):
    """Current complete-card readers below remain responsible for route/date/cards."""
    exact_fields(proof,{'actual_query_accepted':True,'query_proof':query,
        'query_login_return':info},'LOGIN_RETURN_CURRENT_PROOF_PRESERVES_QUERY_AND_RETURN')
    need(integer(observation.get('started_elapsed_ms'))
        and returned['finished_elapsed_ms']<=observation['started_elapsed_ms']
        and observation.get('observation_id') not in (returned['observation_id'],returned['fresh_observation_id']),
        'LOGIN_RETURN_NEW_CURRENT_READ_AFTER_RETURN')

def paths_for(terminal,task,data=None):
    """Only same-task fixed filenames derived from original structured records."""
    need(exact_id(task) and type(terminal) is dict,'LINK_TASK')
    grant=terminal.get('calendar_read_grant');need(type(grant) is dict and exact_id(grant.get('grant_id')),'LINK_GRANT')
    need(grant.get('task_id')==task and exact_id(grant.get('parent_model_run_id')),'LINK_GRANT_TASK')
    general='files/general-app-v1/'+task+'/';model='files/litert021-runs/'+task+'/'
    gid=grant['grant_id'];mid=grant['parent_model_run_id']
    result=[general+'calendar-tool-'+gid+'-'+k+'.json' for k in ('plan','reading','terminal')]
    result += [general+'typed-search-proposal.json',general+'model-'+mid+'.json']
    if not native_flight(grant):result += [model+'search-'+k+'-'+mid+'.json' for k in ('request','result')]
    observations=set();attempts=set();models=set()
    replan=opening_replan_link(grant)
    if replan is not None:
        result.append(general+'calendar-tool-'+gid+'-replan.json')
        observations.update(replan[k] for k in ('source_observation_id','rejected_fresh_observation_id','replanned_observation_id'))
    date_replan=date_replan_link(grant)
    if date_replan is not None:
        result += [general+'calendar-tool-'+gid+'-date-rejected.json',
            general+'calendar-tool-'+gid+'-ocr-raw.json',
            general+'visual-prepare-rpc-'+date_replan['rejected_prepare_attempt_id']+'.json',
            general+'visual-rejected-'+date_replan['pixel_rejection']['rejected_capture_id']+'.png']
        result += rejected_no_input_paths(grant)
        observations.update(date_replan[k] for k in ('source_observation_id','rejected_fresh_observation_id'))
        if date_replan['phase']=='reobserved_before_claim':
            result += [general+'calendar-tool-'+gid+'-'+k+'.json' for k in ('date-replan','reading-reobserve','ocr-reobserve-raw')]
            observations.add(date_replan['replanned_observation_id'])
    for key in ('initial_observation_id',):
        if exact_id(grant.get(key)):observations.add(grant[key])
    for key in ('open_attempt_id','date_attempt_id'):
        if match(UUID,grant.get(key)):attempts.add(grant[key])
    if match(UUID,grant.get('date_attempt_id')):
        result += [general+'visual-'+phase+'-rpc-'+grant['date_attempt_id']+'.json' for phase in ('prepare','click')]
    if exact_id(terminal.get('last_observation_id')):observations.add(terminal['last_observation_id'])
    readback=terminal.get('calendar_date_tool')
    if type(readback) is dict:
        for key in ('date_observation_id','readback_observation_id'):
            if exact_id(readback.get(key)):observations.add(readback[key])
        for key in ('actual_open_attempt_id','actual_date_attempt_id'):
            if match(UUID,readback.get(key)):attempts.add(readback[key])
    proof=terminal.get('result_proof');query=proof.get('query_proof') if type(proof) is dict else None
    if type(query) is dict:
        if match(UUID,query.get('actual_query_attempt_id')):attempts.add(query['actual_query_attempt_id'])
        if exact_id(query.get('form_observation')):observations.add(query['form_observation'])
    returned=login_return_link(proof,task)
    if returned is not None:
        preparation=returned['preparation']
        attempts.add(preparation['attempt_id'])
        observations.add(preparation['source_observation_id'])
    steps=terminal.get('steps',[])
    need(type(steps) is list and len(steps)<=64,'BOUNDED_STEPS')
    for row in steps:
        if type(row) is not dict:continue
        effect=row.get('effect')
        if row.get('flight_query_tool') is not None:
            need(type(row['flight_query_tool']) is dict and row['flight_query_tool'].get('schema')=='hepta.general-flight-query-tool.v2',
                'CLOSED_TYPED_QUERY_STEP_LINK')
            continue
        if type(effect) is dict and (effect.get('attempt_id') in attempts or effect.get('action') in ('done','wait')):
            if exact_id(row.get('model_run_id')):models.add(row['model_run_id'])
            if exact_id(row.get('observation_id')):observations.add(row['observation_id'])
    data={} if data is None else data
    shared=grant.get("schema")==READ_GRANT_V3
    if shared:result += sequence_paths(grant,data)
    pre_child_ocr=None if shared else pre_child_ocr_failure_path(terminal,task,data)
    if pre_child_ocr is not None:result.append(pre_child_ocr)
    failed_pixels=None if shared else terminal_pixel_failure_link(data,grant)
    if failed_pixels is not None:
        result += [general+'visual-rejected-'+failed_pixels['pixel_rejection']['rejected_capture_id']+'.png',
            general+'visual-prepare-rpc-'+failed_pixels['rejected_prepare_attempt_id']+'.json',
            general+'observation-'+failed_pixels['source_observation_id']+'.png']
        observations.update(failed_pixels[k] for k in ('source_observation_id','rejected_fresh_observation_id'))
    diagnostic=data.get('files',{}).get(general+'calendar-tool-'+gid+'-terminal.json',{}).get('value')
    if type(diagnostic) is dict and diagnostic.get('terminal_pixel_rejection') is not None:
        exact_fields(diagnostic,{'schema':'hepta.general-calendar-date-readback.v1','date_selected_and_read_back':False,
            'query_submitted':False,'flight_search_completed':False,'business_goal_verified':False,'automatic_retry':False},'TERMINAL_PIXEL_DIAGNOSTIC_FAILED_ONLY')
        final_rejection=date_replan_link(dict(grant,date_replan=diagnostic['terminal_pixel_rejection']))
        need(final_rejection['phase']=='rejected_before_claim','TERMINAL_PIXEL_DIAGNOSTIC_NOT_REPLAY')
        result += [general+'visual-prepare-rpc-'+final_rejection['rejected_prepare_attempt_id']+'.json',
            general+'visual-rejected-'+final_rejection['pixel_rejection']['rejected_capture_id']+'.png']
        observations.update(final_rejection[k] for k in ('source_observation_id','rejected_fresh_observation_id'))
    parent_entry=data.get('files',{}).get(general+'model-'+mid+'.json',{}).get('value')
    if type(parent_entry) is dict and exact_id(parent_entry.get('observation_id')):observations.add(parent_entry['observation_id'])
    for aid in sorted(attempts):
        result += [general+'attempt-'+aid+'.'+k+'.json' for k in ('claim','result')]
        entry=data.get('files',{}).get(general+'attempt-'+aid+'.result.json',{})
        value=entry.get('value')
        if type(value) is dict:
            if exact_id(value.get('fresh_observation_id')):observations.add(value['fresh_observation_id'])
            fresh=value.get('fresh_visual')
            if type(fresh) is dict and exact_id(fresh.get('fresh_observation_id')):
                result.append(general+'visual-fresh-'+fresh['fresh_observation_id']+'.png')
    reading_names=['reading']+(['reading-reobserve'] if date_replan is not None and date_replan['phase']=='reobserved_before_claim' else [])
    for name in reading_names:
        reading_entry=data.get('files',{}).get(general+'calendar-tool-'+gid+'-'+name+'.json',{})
        reading=reading_entry.get('value')
        if type(reading) is dict and type(reading.get('source')) is dict:
            oid=reading['source'].get('observation_id')
            if exact_id(oid):
                observations.add(oid);result += [general+'observation-'+oid+'.png',general+'visual-semantics-'+oid+'.json']
    selected_reading=data.get('files',{}).get(general+'calendar-tool-'+gid+'-reading.json',{}).get('value')
    if type(selected_reading) is dict:
        occlusion=occlusion_link(selected_reading,grant)
        if occlusion is not None:
            result += [general+'calendar-tool-'+gid+'-'+k+'.json' for k in
                ('occlusion-rejected','occlusion-replan','ocr-raw','ocr-occlusion-reobserve-raw')]
            observations.add(occlusion['source_observation_id'])
            result.append(general+'observation-'+occlusion['source_observation_id']+'.png')
    for oid in sorted(observations):result.append(general+'observation-'+oid+'.json')
    for rid in sorted(models):
        result += [general+'model-'+rid+'.json']
        if not native_flight(grant):result += [model+'request-'+rid+'.json',model+'result-'+rid+'.json']
    result=list(dict.fromkeys(result))
    need(len(result)<=linked_file_limit(grant) and all(allowed_path(p,task) for p in result),'CLOSED_LINK_PATHS')
    return result
def require_png(data,path,expected_sha,width,height):
    entry=data.get('files',{}).get(path)
    need(type(entry) is dict and entry.get('binary') is True and type(entry.get('original_base64')) is str
        and integer(entry.get('bytes')) and 0<entry['bytes']<=MAX_BINARY_BYTES,'COMPLETE_ORIGINAL_PNG')
    try:raw=base64.b64decode(entry['original_base64'],validate=True)
    except Exception:need(False,'INVALID_BASE64_PNG')
    need(len(raw)==entry['bytes'] and digest(expected_sha) and hashlib.sha256(raw).hexdigest()==expected_sha==entry.get('sha256'),
        'ORIGINAL_PNG_SHA')
    need(len(raw)>=33 and raw[:8]==b'\x89PNG\r\n\x1a\n' and raw[8:16]==b'\x00\x00\x00\rIHDR'
        and struct.unpack('>II',raw[16:24])==(width,height),'PNG_IHDR_DIMENSIONS')
    return {'path':path,'sha256':expected_sha,'bytes':len(raw)}


PANEL_SCOPE='ctrip1779_complete_modal_calendar_v1'
PANEL_FRESH='hepta.general-app-fresh-calendar-panel-input.v1'
PANEL_INPUT='hepta.general-app-calendar-panel-input.v1'
PANEL_KEYS={'calendar_grant_id','calendar_date','calendar_reading_sha256','calendar_panel_layout_sha256','calendar_panel_top','calendar_panel_pixels_sha256'}
PANEL_REJECTION_KEYS={'pixel_freshness_scope','calendar_panel','source_calendar_panel_pixels_sha256','rejected_calendar_panel_pixels_sha256'}


# The v2 operation fixes this complete contour independently of any pair diff.
# These values cannot be supplied by evidence, JSON or an RPC caller.
ROUNDED_SCOPE='ctrip1779_complete_rounded_modal_calendar_v2'
ROUNDED_FRESH='hepta.general-app-fresh-calendar-rounded-panel-input.v2'
ROUNDED_INPUT='hepta.general-app-calendar-rounded-panel-input.v2'
ROUNDED_SCHEMA='hepta.general-calendar-rounded-shape.v2'
ROUNDED_SHAPE_ID='ctrip1779_1224x2992_top169_radius24_whitecap32'
ROUNDED_GEOMETRY=(1224,2992,169,24,32,302)
ROUNDED_CUTS=(24,18,15,13,11,10,9,8,7,6,5,4,4,3,3,2,2,2,1,1,1,1,1,0)
ROUNDED_SHAPE_SHA=hashlib.sha256((ROUNDED_SCHEMA+'\n'+ROUNDED_SHAPE_ID+'\n').encode('ascii')
    +struct.pack('>6I',*ROUNDED_GEOMETRY)+struct.pack('>24I',*ROUNDED_CUTS)).hexdigest()
ROUNDED_REJECTION_KEYS={'calendar_rounded_scope','rounded_contour_verified'}
need(sum(2*x for x in ROUNDED_CUTS)==ROUNDED_GEOMETRY[5],'ROUNDED_FIXED_MASK_COUNT')

def panel_png_pixels(data,path,image_sha,width,height,top):
    """Bounded exact PNG decode. No OCR, cropped image, Android authority or input."""
    import zlib
    require_png(data,path,image_sha,width,height)
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192
        and width*height<=16777216 and integer(top) and 0<4*top<=height,'PANEL_PNG_GEOMETRY')
    raw=base64.b64decode(data['files'][path]['original_base64'],validate=True)
    pos=8;parts=[];ended=False;ihdr=False;idat=False;idat_closed=False
    while pos<len(raw):
        need(pos+12<=len(raw),'PANEL_PNG_CHUNK_BOUND');n=struct.unpack('>I',raw[pos:pos+4])[0];kind=raw[pos+4:pos+8]
        need(n<=MAX_BINARY_BYTES and pos+12+n<=len(raw),'PANEL_PNG_CHUNK_SIZE');value=raw[pos+8:pos+8+n]
        need(zlib.crc32(kind+value)&0xffffffff==struct.unpack('>I',raw[pos+8+n:pos+12+n])[0],'PANEL_PNG_CRC')
        if kind==b'IHDR':
            need(not ihdr and pos==8 and n==13,'PANEL_PNG_ONE_IHDR');w,h,depth,color,compression,flt,interlace=struct.unpack('>IIBBBBB',value)
            need((w,h)==(width,height) and depth==8 and color in (2,6) and compression==flt==interlace==0,'PANEL_PNG_SUPPORTED_ENCODING');ihdr=True
        elif kind==b'IDAT':
            need(ihdr and not idat_closed,'PANEL_PNG_CONTIGUOUS_IDAT');parts.append(value);idat=True
        elif kind==b'IEND':
            need(idat and n==0 and pos+12==len(raw),'PANEL_PNG_EXACT_END');ended=True
        else:
            need(ihdr and kind[0]&32 and kind not in (b'tRNS',b'acTL',b'fcTL',b'fdAT'),'PANEL_PNG_UNSUPPORTED_PIXEL_TRANSFORM')
            if idat:idat_closed=True
        pos+=12+n
    need(ended and ihdr and idat,'PANEL_PNG_COMPLETE')
    channels=4 if color==6 else 3;stride=width*channels;total=(stride+1)*height
    dec=zlib.decompressobj();scan=dec.decompress(b''.join(parts),total+1)
    need(len(scan)==total and dec.eof and not dec.unconsumed_tail and not dec.unused_data,'PANEL_PNG_EXACT_DEFLATE_BOUND')
    full=hashlib.sha256(b'hepta.general-app-argb-pixels.v1\n'+struct.pack('>II',width,height))
    panel=hashlib.sha256(b'hepta.general-calendar-full-width-panel-argb.v1\n'+struct.pack('>IIIIII',width,height,0,top,width,height))
    prior=bytearray(stride);offset=0
    for y in range(height):
        filt=scan[offset];offset+=1;row=bytearray(scan[offset:offset+stride]);offset+=stride
        need(filt in range(5),'PANEL_PNG_FILTER')
        for x in range(stride):
            a=row[x-channels] if x>=channels else 0;b=prior[x];c=prior[x-channels] if x>=channels else 0
            if filt==1:value=a
            elif filt==2:value=b
            elif filt==3:value=(a+b)//2
            elif filt==4:
                p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c);value=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else:value=0
            row[x]=(row[x]+value)&255
        argb=bytearray(width*4)
        for x in range(width):
            i=x*channels;j=x*4;alpha=row[i+3] if channels==4 else 255
            need(alpha==255,'PANEL_PNG_OPAQUE_SCREENSHOT');argb[j]=alpha;argb[j+1:j+4]=row[i:i+3]
        full.update(argb)
        if y>=top:panel.update(argb)
        prior=row
    return {'full':full.hexdigest(),'panel':panel.hexdigest()}

def calendar_panel_record(value,source,visual,binding,reading,reading_sha,nodes_sha):
    roles=('root','excluded_top_background','close','title','filter','list','viewport_month','footer')
    fixed={'schema':'hepta.general-calendar-complete-panel.v1','revision':PANEL_SCOPE,
        'requested_date':binding['requested_date'],'calendar_reading_sha256':reading_sha,
        'width':visual['width'],'height':visual['height'],'complete_original_nodes_sha256':nodes_sha,
        'actual_node_count':len(source['nodes']),'target_x':reading['x'],'target_y':reading['y'],
        'all_nonbackground_nodes_in_panel':True,'full_width_to_display_bottom':True,
        'caller_supplied_rectangle':False,'cropped_source_image':False,'grants_input_authority':False,
        'serialized_record_can_recreate_live_scope':False}
    need(type(value) is dict and set(value)==set(fixed)|set(roles)|{'panel_ltrb'},'PANEL_EXACT_RECORD_FIELDS')
    exact_fields(value,fixed,'PANEL_ORIGINAL_READING_AND_AX');byid,paths=nodes_by(source)
    need(type(source.get('window_set')) is list and len(source['window_set'])==1,'PANEL_ONE_COMPLETE_AX_WINDOW')
    width=visual['width'];height=visual['height'];root=paths['0']
    need(root['children']==7 and root['class']=='android.widget.FrameLayout' and root['parent']==''
        and root['bounds']==[0,0,width,height] and root['resource']==root['text']==root['description']==''
        and root['clickable'] is False and root['scrollable'] is False,'PANEL_COMPLETE_ROOT')
    for n in byid.values():
        need(usable(n) and n['editable'] is False and n['password'] is False and n['bounds'][0]>=0
            and n['bounds'][1]>=0 and n['bounds'][2]<=width and n['bounds'][3]<=height and n.get('hint')=='','PANEL_COMPLETE_VISIBLE_TREE')
        need(all(type(n.get(k)) is bool for k in ('visible','enabled','clickable','editable','password','scrollable','selected','checkable','checked')),'PANEL_BOOLEAN_TYPES')
        need(type(n.get('actions')) is list and len(n['actions'])<=64 and all(integer(a) and 0<=a<=2147483647 for a in n['actions']),'PANEL_ACTION_TYPES')
    bound={name:fact_node(value[name],byid,'text') for name in roles}
    need(bound['root'] is root,'PANEL_ORIGINAL_ROOT')
    resources=('view_calendar_title','flight_calendar_close_btn','flight_calendar_title','switch_direct_flight','calendar_list','calendar_month_title_layout','price_change_disclaimer')
    classes=('android.view.View','android.widget.ImageView','android.widget.TextView','android.widget.Switch','android.widget.ListView','android.widget.FrameLayout','android.widget.TextView')
    for i,name in enumerate(roles[1:]):
        n=bound[name];need(n is paths.get('0/'+str(i)) and n['parent']==root['id'] and n['resource']==PREFIX+resources[i] and n['class']==classes[i],'PANEL_CLOSED_DIRECT_ROLE_'+name)
    bg,close,title,flt,lst,month,footer=(bound[k] for k in roles[1:]);top=bg['bounds'][3]
    need(integer(top) and 0<4*top<=height and bg['bounds']==[0,0,width,top] and bg['children']==0
        and click_node(bg) and bg['scrollable'] is False and bg['text']==bg['description']==''
        and not bg['selected'] and not bg['checkable'] and not bg['checked'],'PANEL_TOP_SIBLING')
    need(close['bounds'][1]==title['bounds'][1]==top and close['bounds'][3]==title['bounds'][3]
        and close['bounds'][0]==0 and close['bounds'][2]==title['bounds'][0] and title['bounds'][2]<=width
        and close['children']==title['children']==0 and click_node(close) and close['text']==close['description']==''
        and title['text']=='选择出发日期' and title['description']=='' and title['clickable'] is False
        and title['scrollable'] is False and close['scrollable'] is False,'PANEL_TITLE_CLOSE_BOUNDARY')
    need(flt['children']==0 and click_node(flt) and flt['checkable'] is True and flt['scrollable'] is False
        and flt['bounds'][1]>=title['bounds'][3] and flt['bounds'][3]<=lst['bounds'][1]
        and flt['text']==('仅看直飞 开启' if flt['checked'] else '仅看直飞 关闭') and flt['description']=='','PANEL_DIRECT_FLIGHT_SWITCH')
    need(lst['bounds'][0]==month['bounds'][0]==footer['bounds'][0]==0 and lst['bounds'][2]==month['bounds'][2]==footer['bounds'][2]==width
        and lst['bounds'][1]>=title['bounds'][3] and lst['bounds'][3]==footer['bounds'][1] and lst['scrollable'] is True
        and lst['clickable'] is False and lst['text']==lst['description']=='' and month['bounds'][1]==lst['bounds'][1]
        and month['bounds'][3]<=lst['bounds'][3] and click_node(month) and month['scrollable'] is False
        and month['text']==month['description']=='' and footer['bounds'][3]==height and footer['children']==0
        and footer['clickable'] is False and footer['scrollable'] is False and footer['description']==''
        and footer['text']=='所选日期为出发地日期，显示单成人价，变价频繁以实际支付价为准','PANEL_COMPLETE_LIST_AND_FOOTER')
    need(all(n is root or n is bg or top<=n['bounds'][1]<n['bounds'][3]<=height for n in byid.values()),'PANEL_ALL_REMAINING_NODES_INSIDE')
    need(value['panel_ltrb']==[0,top,width,height] and contains(value['panel_ltrb'],reading['original_target_reading']['bounds_ltrb'])
        and 0<=reading['x']<width and top<=reading['y']<height,'PANEL_FULL_RECTANGLE_AND_TARGET')
    return top

def panel_fields(binding,panel,layout_sha,pixels_sha):
    need(digest(layout_sha) and digest(pixels_sha),'PANEL_DIGEST_FIELDS')
    return {'calendar_grant_id':binding['grant_id'],'calendar_date':binding['requested_date'],
        'calendar_reading_sha256':panel['calendar_reading_sha256'],'calendar_panel_layout_sha256':layout_sha,
        'calendar_panel_top':panel['panel_ltrb'][1],'calendar_panel_pixels_sha256':pixels_sha}

def verify_panel_pixels(data,source_path,rejected_path,visual,new_sha,top,old_full,new_full,old_panel,new_panel,equal):
    old=panel_png_pixels(data,source_path,visual['image_sha256'],visual['width'],visual['height'],top)
    new=panel_png_pixels(data,rejected_path,new_sha,visual['width'],visual['height'],top)
    need(old['full']==old_full and new['full']==new_full and old['panel']==old_panel and new['panel']==new_panel,
        'PANEL_ORIGINAL_COMPLETE_PNG_PIXEL_DIGESTS')
    need((old_panel==new_panel) is equal,'PANEL_PIXEL_EQUALITY_TRUTH')
    return {'source':old,'fresh':new}



def rounded_png_pixels(data,path,image_sha,width,height,top):
    """Independent complete-PNG v2 decode, fixed per-frame contour, no input."""
    import zlib
    require_png(data,path,image_sha,width,height)
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192
        and width*height<=16777216 and integer(top) and 0<4*top<=height,'PANEL_PNG_GEOMETRY')
    need((width,height,top)==ROUNDED_GEOMETRY[:3],'ROUNDED_PNG_EXACT_GEOMETRY')
    raw=base64.b64decode(data['files'][path]['original_base64'],validate=True)
    pos=8;parts=[];ended=False;ihdr=False;idat=False;idat_closed=False
    while pos<len(raw):
        need(pos+12<=len(raw),'PANEL_PNG_CHUNK_BOUND');n=struct.unpack('>I',raw[pos:pos+4])[0];kind=raw[pos+4:pos+8]
        need(n<=MAX_BINARY_BYTES and pos+12+n<=len(raw),'PANEL_PNG_CHUNK_SIZE');value=raw[pos+8:pos+8+n]
        need(zlib.crc32(kind+value)&0xffffffff==struct.unpack('>I',raw[pos+8+n:pos+12+n])[0],'PANEL_PNG_CRC')
        if kind==b'IHDR':
            need(not ihdr and pos==8 and n==13,'PANEL_PNG_ONE_IHDR');w,h,depth,color,compression,flt,interlace=struct.unpack('>IIBBBBB',value)
            need((w,h)==(width,height) and depth==8 and color in (2,6) and compression==flt==interlace==0,'PANEL_PNG_SUPPORTED_ENCODING');ihdr=True
        elif kind==b'IDAT':
            need(ihdr and not idat_closed,'PANEL_PNG_CONTIGUOUS_IDAT');parts.append(value);idat=True
        elif kind==b'IEND':
            need(idat and n==0 and pos+12==len(raw),'PANEL_PNG_EXACT_END');ended=True
        else:
            need(ihdr and kind[0]&32 and kind not in (b'tRNS',b'acTL',b'fcTL',b'fdAT'),'PANEL_PNG_UNSUPPORTED_PIXEL_TRANSFORM')
            if idat:idat_closed=True
        pos+=12+n
    need(ended and ihdr and idat,'PANEL_PNG_COMPLETE')
    channels=4 if color==6 else 3;stride=width*channels;total=(stride+1)*height
    dec=zlib.decompressobj();scan=dec.decompress(b''.join(parts),total+1)
    need(len(scan)==total and dec.eof and not dec.unconsumed_tail and not dec.unused_data,'PANEL_PNG_EXACT_DEFLATE_BOUND')
    full=hashlib.sha256(b'hepta.general-app-argb-pixels.v1\n'+struct.pack('>II',width,height))
    panel=hashlib.sha256(b'hepta.general-calendar-rounded-panel-argb.v2\n'+ROUNDED_SHAPE_SHA.encode('ascii')+struct.pack('>6I',*ROUNDED_GEOMETRY))
    prior=bytearray(stride);offset=0
    for y in range(height):
        filt=scan[offset];offset+=1;row=bytearray(scan[offset:offset+stride]);offset+=stride
        need(filt in range(5),'PANEL_PNG_FILTER')
        for x in range(stride):
            a=row[x-channels] if x>=channels else 0;b=prior[x];c=prior[x-channels] if x>=channels else 0
            if filt==1:value=a
            elif filt==2:value=b
            elif filt==3:value=(a+b)//2
            elif filt==4:
                p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c);value=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else:value=0
            row[x]=(row[x]+value)&255
        argb=bytearray(width*4)
        for x in range(width):
            i=x*channels;j=x*4;alpha=row[i+3] if channels==4 else 255
            need(alpha==255,'PANEL_PNG_OPAQUE_SCREENSHOT');argb[j]=alpha;argb[j+1:j+4]=row[i:i+3]
        full.update(argb)
        if y>=top:
            dy=y-top;cut=ROUNDED_CUTS[dy] if dy<len(ROUNDED_CUTS) else 0
            if dy<32:
                for x in range(width):
                    white=argb[x*4:x*4+4]==b'\xff\xff\xff\xff'
                    outside=x<cut or x>=width-cut
                    need(white is (not outside),'ROUNDED_PNG_INDEPENDENT_CONTOUR')
            panel.update(argb[cut*4:(width-cut)*4])
        prior=row
    return {'full':full.hexdigest(),'panel':panel.hexdigest()}

def rounded_scope_record(value,panel,source,visual,binding,reading,reading_sha,nodes_sha,ocr,layout_sha):
    """Recompute the closed AX/OCR contour basis. Serialized true grants nothing."""
    top=calendar_panel_record(panel,source,visual,binding,reading,reading_sha,nodes_sha)
    need((visual['width'],visual['height'],top)==ROUNDED_GEOMETRY[:3]
        and len(source['nodes'])==30 and digest(layout_sha),'ROUNDED_FIXED_GEOMETRY_AND_FULL_TREE')
    expected={'schema':ROUNDED_SCHEMA,'revision':ROUNDED_SCOPE,'shape_id':ROUNDED_SHAPE_ID,
        'shape_sha256':ROUNDED_SHAPE_SHA,'width':1224,'height':2992,'top':169,'radius':24,'white_cap_rows':32,
        'excluded_pixel_count':302,'row_exclusions_per_side':list(ROUNDED_CUTS),
        'complete_panel_layout_sha256':layout_sha,'calendar_reading_sha256':reading_sha,'actual_node_count':30,
        'all_ocr_boxes_outside_excluded_caps':True,'source_contour_verified':True,'each_fresh_capture_revalidates_contour':True,
        'complete_native_rectangle_occlusion_retained':True,'mask_derived_from_pair_difference':False,
        'caller_supplied_mask':False,'grants_input_authority':False}
    need(same_json(value,expected),'ROUNDED_EXACT_SCOPE_RECORD')
    roles={'excluded_top_background':[0,0,1224,169],'close':[0,169,174,301],
        'title':[174,169,1050,301],'filter':[856,327,1188,408],'list':[0,508,1224,2896],
        'viewport_month':[0,508,1224,613],'footer':[0,2896,1224,2992]}
    need(all(panel[k]['bounds']==bounds for k,bounds in roles.items()),'ROUNDED_FIXED_ROLE_GEOMETRY')
    need(all(n['path'] in ('0','0/0','0/1','0/2') or n['bounds'][1]>=301 for n in source['nodes']),
        'ROUNDED_NO_OTHER_AX_ROLE_IN_CAP')
    boxes=ocr.get('boxes')
    need(type(boxes) is list and 0<len(boxes)<=256,'ROUNDED_COMPLETE_OCR_BOXES')
    for box in boxes:
        r=box.get('bounds_ltrb') if type(box) is dict else None
        need(type(r) is list and len(r)==4 and all(integer(v) for v in r)
            and 0<=r[0]<r[2]<=1224 and 0<=r[1]<r[3]<=2992,'ROUNDED_ORIGINAL_OCR_BOX')
        for y in range(max(r[1],169),min(r[3],193)):
            cut=ROUNDED_CUTS[y-169]
            need(not (cut and ((r[0]<cut and r[2]>0) or (r[0]<1224 and r[2]>1224-cut))),
                'ROUNDED_OCR_INTERSECTS_EXCLUDED_CAP')
    need(508<=reading['y']<2896,'ROUNDED_DATE_POINT_INSIDE_LIST')
    return top

def verify_rounded_pixels(data,source_path,rejected_path,visual,new_sha,top,old_full,new_full,old_panel,new_panel,equal):
    old=rounded_png_pixels(data,source_path,visual['image_sha256'],visual['width'],visual['height'],top)
    new=rounded_png_pixels(data,rejected_path,new_sha,visual['width'],visual['height'],top)
    need(old['full']==old_full and new['full']==new_full and old['panel']==old_panel and new['panel']==new_panel,
        'ROUNDED_ORIGINAL_COMPLETE_PNG_PIXEL_DIGESTS')
    need((old_panel==new_panel) is equal,'ROUNDED_PIXEL_EQUALITY_TRUTH')
    return {'source':old,'fresh':new}

def parent(path):return path.rsplit('/',1)[0]
def contains(a,b):return b[0]>=a[0] and b[1]>=a[1] and b[2]<=a[2] and b[3]<=a[3]
def intersects(a,b):return b[0]<a[2] and b[2]>a[0] and b[1]<a[3] and b[3]>a[1]
def usable(node):
    b=node.get('bounds',[])
    return node.get('visible') is True and node.get('enabled') is True and node.get('password') is False and len(b)==4 and b[0]>=0 and b[1]>=0 and b[2]>b[0] and b[3]>b[1]
def click_node(node):return usable(node) and node.get('clickable') is True and node.get('editable') is False and 16 in node.get('actions',[])
def literal_fact(node,prop):
    need(prop in ('text','description'),'LITERAL_PROPERTY')
    return {'node_id':node['id'],'node_path':node['path'],'resource':node['resource'],'class':node['class'],
        'property':prop,'raw':node[prop],'bounds':node['bounds'],'selected':node['selected'],
        'checkable':node['checkable'],'checked':node['checked'],'source':'literal_accessibility_node_fields'}
def fact_node(fact,nodes,prop=None):
    need(type(fact) is dict and fact.get('node_id') in nodes,'LITERAL_NODE_PRESENT')
    node=nodes[fact['node_id']];p=fact.get('property')
    need(usable(node) and (prop is None or prop==p) and same_json(fact,literal_fact(node,p)),'LITERAL_FACT_EQUALS_ORIGINAL_AX')
    return node
def unique_node(nodes,resource=None,description=None,clazz=None):
    rows=[n for n in nodes.values() if (resource is None or n['resource']==resource)
        and (description is None or n['description']==description) and (clazz is None or n['class']==clazz)]
    need(len(rows)==1 and usable(rows[0]),'UNIQUE_LITERAL_NODE')
    return rows[0]
def require_form(observation,facts,spec,match_date=True):
    byid,bypath=nodes_by(observation);need(type(facts) is dict,'FORM_FACTS')
    field_resources={'from':'tv_depart_city','to':'tv_arrival_city','departure_date':'tv_depart_date',
        'adults':'tv_adult_count','children':'tv_child_count','infants':'tv_baby_count','query_control':'bt_submit_inquire'}
    found={}
    for key,suffix in field_resources.items():
        node=fact_node(facts.get(key),byid,'text');need(node is unique_node(byid,resource=PREFIX+suffix),'FORM_RESOURCE')
        found[key]=node
    query=found['query_control'];date_node=found['departure_date'];scope=parent(parent(query['path']))
    need(facts.get('same_form_path')==scope and facts.get('year_observed_in_form') is False
        and query['text']=='查 询' and click_node(query) and click_node(date_node),'REAL_FORM_QUERY_DATE')
    for key in field_resources:
        if key!='query_control':need(found[key]['path'].startswith(scope+'/'),'SAME_FORM_FIELDS')
    for key,raw in [('from',spec['from']),('to',spec['to']),('adults','1成人'),('children','0儿童'),('infants','0婴儿')]:
        need(found[key]['text']==raw,'FORM_LITERAL_'+key)
    trip=fact_node(facts.get('trip'),byid,'description');economy=fact_node(facts.get('cabin'),byid,'description')
    need(trip is unique_node(byid,description='单程',clazz='android.widget.LinearLayout')
        and economy is unique_node(byid,description='经济舱',clazz='android.widget.LinearLayout')
        and trip['selected'] is True and economy['selected'] is True
        and trip['path'].startswith(parent(scope)+'/') and economy['path'].startswith(scope+'/'),'FORM_TRIP_CABIN')
    for label in ('往返','多程'):
        other=unique_node(byid,description=label,clazz='android.widget.LinearLayout')
        need(other['selected'] is False and parent(other['path'])==parent(trip['path']),'SINGLE_TRIP_OBSERVED')
    m=re.fullmatch(r'([0-9]{1,2})月([0-9]{1,2})日(今天|明天|后天|周[一二三四五六日天])',date_node['text'])
    need(m is not None,'LITERAL_FORM_MONTH_DAY');month,day=int(m[1]),int(m[2]);datetime.date(2000,month,day)
    requested=datetime.date.fromisoformat(spec['departure_date'])
    if match_date:need((month,day)==(requested.month,requested.day),'RETURNED_FORM_REQUESTED_MONTH_DAY')
    return found
def month_of(node):
    m=re.fullmatch(r'([0-9]{4})年([0-9]{1,2})月',node['text']);need(m is not None,'OBSERVED_FULL_YEAR_MONTH')
    return datetime.date(int(m[1]),int(m[2]),1)
def next_month(date):return datetime.date(date.year+(date.month==12),1 if date.month==12 else date.month+1,1)
def calendar_grid(source,reading,requested,width,height):
    byid,bypath=nodes_by(source);lst=unique_node(byid,resource=PREFIX+'calendar_list')
    need(lst['class']=='android.widget.ListView' and lst['scrollable'] is True and lst['editable'] is False
        and lst['clickable'] is False and byid[lst['parent']]['class']=='android.widget.FrameLayout'
        and contains([0,0,width,height],lst['bounds']),'ACTUAL_CALENDAR_LIST')
    headers=[n for n in byid.values() if n['resource']==PREFIX+'calendar_month_title_left_tv']
    layouts=[n for n in byid.values() if n['resource']==PREFIX+'calendar_month_title_layout']
    need(1<=len(headers)<=6 and len(layouts)==len(headers),'COMPLETE_CALENDAR_HEADERS')
    for n in headers:
        need(usable(n) and n['class']=='android.widget.TextView' and n['description']==''
            and all(n.get(k) is False for k in ('editable','clickable','scrollable','checkable','checked','selected')),'LITERAL_YEAR_HEADER')
        month_of(n)
    slot=int(lst['path'].rsplit('/',1)[1]);sibling=bypath.get(parent(lst['path'])+'/'+str(slot+1))
    def layout(n,parent_class):
        need(n is not None and usable(n) and n['resource']==PREFIX+'calendar_month_title_layout'
            and n['class']=='android.widget.FrameLayout' and byid[n['parent']]['class']==parent_class
            and n['text']=='' and n['description']=='' and click_node(n)
            and all(n.get(k) is False for k in ('scrollable','checkable','checked','selected')),'OBSERVED_TITLE_LAYOUT')
    layout(sibling,'android.widget.FrameLayout')
    lb,sb=lst['bounds'],sibling['bounds'];need(sb[0]==lb[0] and sb[2]==lb[2] and sb[1]==lb[1] and sb[3]<lb[3],'SIBLING_TITLE_GEOMETRY')
    title=bypath.get(sibling['path']+'/0');need(title in headers and contains(sb,title['bounds']),'SIBLING_LITERAL_TITLE')
    tb=title['bounds'];title_h=tb[3]-tb[1];layout_h=sb[3]-sb[1];above=tb[1]-sb[1];below=sb[3]-tb[3]
    need(above>0 and below>0,'COMPLETE_SIBLING_TITLE')
    first=bypath.get(lst['path']+'/0');need(first is not None and click_node(first) and first['scrollable'] is False
        and contains(lb,first['bounds']) and first['bounds'][1]==lb[1] and first['bounds'][3]==sb[3]
        and first['bounds'][0]>lb[0] and first['bounds'][2]<lb[2]
        and first['bounds'][0]-lb[0]==lb[2]-first['bounds'][2],'ALIGNED_FIRST_CONTENT_ROW')
    ordered=list(headers)
    if first['resource']==PREFIX+'calendar_month_title_layout':
        layout(first,'android.widget.ListView');repeat=bypath.get(first['path']+'/0')
        need(repeat in headers and repeat['text']==title['text'] and repeat['bounds']==tb,'REPEATED_VIEWPORT_TITLE');ordered.remove(repeat)
    else:need(first['class']=='android.view.View' and first['resource']==first['text']==first['description']=='','ANONYMOUS_FIRST_ROW')
    ordered.sort(key=lambda n:n['bounds'][1]);need(len(ordered)>=2 and ordered[0] is title,'VIEWPORT_HEADER_SEQUENCE')
    year_sources=[];previous=None;last_bottom=sb[3];last_row=0;seen=set()
    for i,n in enumerate(ordered):
        month=month_of(n);need(month.month not in seen and byid[n['parent']]['class']=='android.widget.FrameLayout','UNIQUE_MONTH_NUMBER')
        seen.add(month.month)
        if previous is not None:need(next_month(previous)==month,'CONSECUTIVE_MONTH_HEADERS')
        complete=True
        if i:
            need(n['path'].startswith(lst['path']+'/') and match(r'(?:0|[1-9][0-9]{0,5})/0',n['path'][len(lst['path'])+1:]),'CONTENT_TITLE_PATH')
            container=byid[n['parent']];layout(container,'android.widget.ListView');row=int(container['path'].rsplit('/',1)[1]);b=container['bounds'];nb=n['bounds']
            need(row>last_row and contains(lb,b) and contains(b,nb) and (b[0],b[2])==(first['bounds'][0],first['bounds'][2])
                and b[1]>last_bottom and nb[0]==tb[0] and nb[1]-b[1]==above,'ORDERED_TITLE_GEOMETRY')
            complete=b[3]-b[1]==layout_h and nb[3]-nb[1]==title_h and b[3]-nb[3]==below
            if not complete:need(i==len(ordered)-1 and b[3]==lb[3] and nb[3]==lb[3] and b[3]-b[1]<layout_h and nb[3]-nb[1]<title_h,'ONLY_LAST_TITLE_CLIPPED')
            last_row=row;last_bottom=b[3]
        if complete:year_sources.append(n)
        previous=month
    selected=fact_node(reading.get('observed_month_title'),byid,'text')
    need(selected in year_sources and month_of(selected)==requested.replace(day=1),'ACTUAL_COMPLETE_REQUESTED_YEAR_HEADER')
    region=[lb[0],byid[selected['parent']]['bounds'][3],lb[2],lb[3]]
    for h in headers:
        if month_of(h)>requested.replace(day=1):
            top=byid[h['parent']]['bounds'][1];need(top>=region[1],'LATER_MONTH_TITLE');region[3]=min(region[3],top)
    need(region[3]>region[1] and same_json(reading.get('month_region'),region),'MONTH_REGION')
    rows=[n for n in byid.values() if parent(n['path'])==lst['path'] and n['bounds'][2]>n['bounds'][0] and n['bounds'][3]>n['bounds'][1] and contains(region,n['bounds'])]
    need(1<=len(rows)<=6,'COMPLETE_WEEK_ROWS')
    for n in rows:
        need(usable(n) and n['class']=='android.view.View' and n['resource']==n['text']==n['description']==''
            and n['children']==0 and n['bounds'][2]-n['bounds'][0]>=7
            and all(n.get(k) is False for k in ('editable','password','scrollable','checkable','checked','selected')),'PLAIN_WEEK_ROW')
    rows.sort(key=lambda n:n['bounds'][1]);firstb=rows[0]['bounds'];prior=None
    for n in rows:
        b=n['bounds'];need(b[0]==firstb[0] and b[2]==firstb[2] and b[3]-b[1]==firstb[3]-firstb[1]
            and (prior is None or b[1]>=prior[3]),'CONSISTENT_WEEK_GRID');prior=b
    need(same_json(reading.get('actual_week_rows'),[literal_fact(n,'text') for n in rows]),'ACTUAL_WEEK_ROW_FACTS')
    return region,[n['bounds'] for n in rows]
def verified_ocr_boxes(ocr,width,height):
    """Accept legacy complete rows, or prove the new exact-empty projection.
    Raw rows never create input authority and invalid empty rows still fail."""
    keys={'raw_boxes','raw_engine_rows','nonsemantic_empty_rows','semantic_projection'}
    if 'semantic_projection' not in ocr:
        need(not any(k in ocr for k in keys),'INCOMPLETE_OCR_PROJECTION')
        return ocr.get('boxes')
    need(ocr.get('semantic_projection')=='exact_empty_text_after_full_structural_validation_v1',
         'OCR_PROJECTION_CONTRACT')
    raw=ocr.get('raw_boxes');boxes=ocr.get('boxes')
    need(type(raw) is list and len(raw)<=256 and type(boxes) is list
         and integer(ocr.get('raw_engine_rows')) and ocr['raw_engine_rows']==len(raw)
         and integer(ocr.get('nonsemantic_empty_rows')),'COMPLETE_RAW_OCR_ROWS')
    total=0
    for row in raw:
        need(type(row) is dict and set(row)=={'text','score','bounds_ltrb'} and type(row['text']) is str
             and len(row['text'].encode('utf-16-le'))//2<=4096 and '\0' not in row['text']
             and type(row['score']) in (int,float) and 0<=row['score']<=1,'RAW_OCR_STRUCTURAL_BOX')
        bounds=row['bounds_ltrb']
        need(type(bounds) is list and len(bounds)==4 and all(integer(v) for v in bounds)
             and bounds[0]>=0 and bounds[1]>=0 and bounds[2]>bounds[0] and bounds[3]>bounds[1]
             and bounds[2]<=width and bounds[3]<=height,'RAW_OCR_ORIGINAL_BOUNDS')
        total+=len(row['text'].encode('utf-8'));need(total<=32768,'RAW_OCR_TEXT_BOUND')
    projected=[row for row in raw if row['text']!='']
    need(ocr['nonsemantic_empty_rows']==len(raw)-len(projected) and same_json(projected,boxes),
         'EXACT_EMPTY_ONLY_OCR_PROJECTION')
    return boxes

def verify_date_only_geometry(source,ocr,reading,date):
    need(type(reading) is dict and set(reading)=={'actual_literal_days','actual_week_rows','auxiliary_geometry','auxiliary_recognition_confidence_used','calendar_price_reported','calendar_price_required_for_date_selection','calendar_price_verified','columns_per_week','date_auxiliary_overlap_accepted','date_confidence_floor','grants_input_authority','height','missing_digits_inferred','month_region','observed_month_title','original_target_reading','original_target_reading_index','point_source','reading_purpose','requested_date','row_confidence_floor','schema','score_is_correctness_proof','serialized_record_can_create_live_grant','source_coordinate_space','target_row','target_row_all_seven_dates_directly_read','target_slot','weekday_origin_used','width','x','y'},'DATE_ONLY_READING_KEYS')
    need(type(reading.get('auxiliary_geometry')) is dict and set(reading['auxiliary_geometry'])=={'original_reading_index','bounds_ltrb','one_lower_currency_shaped_detection','recognizer_text_is_amount_proof'},'DATE_ONLY_AUXILIARY_KEYS')
    width,height=reading.get('width'),reading.get('height')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192 and width*height<=24000000,'IMAGE_DIMENSIONS')
    exact_fields(reading,{'schema':'hepta.general-calendar-date-only-reading.v1','requested_date':date,
        'columns_per_week':7,'source_coordinate_space':'full_display_pixels','target_row_all_seven_dates_directly_read':True,
        'date_auxiliary_overlap_accepted':False,'date_confidence_floor':0.99,'row_confidence_floor':0.95,
        'reading_purpose':'select_original_owner_date_only','calendar_price_verified':False,'calendar_price_reported':False,
        'calendar_price_required_for_date_selection':False,'auxiliary_recognition_confidence_used':False,
        'point_source':'center_of_complete_original_target_date_glyph','missing_digits_inferred':False,
        'weekday_origin_used':False,'score_is_correctness_proof':False,
        'grants_input_authority':False,'serialized_record_can_create_live_grant':False},'READING_DOMAIN')
    requested=datetime.date.fromisoformat(date);region,rows=calendar_grid(source,reading,requested,width,height)
    boxes=verified_ocr_boxes(ocr,width,height);need(type(boxes) is list and len(boxes)<=256,'COMPLETE_OCR_BOUND')
    days=[0]*(len(rows)*7);indices=[-1]*len(days);slots=[-1]*len(boxes);seen=set();target=-1;total_text=0
    for i,box in enumerate(boxes):
        need(type(box) is dict and set(box)=={'text','score','bounds_ltrb'} and type(box['text']) is str
            and box['text']!='' and len(box['text'].encode('utf-16-le'))//2<=4096 and '\0' not in box['text']
            and type(box['score']) in (int,float) and 0<=box['score']<=1,'ORIGINAL_OCR_BOX')
        b=box['bounds_ltrb'];need(type(b) is list and len(b)==4 and all(integer(v) for v in b)
            and b[0]>=0 and b[1]>=0 and b[2]>b[0] and b[3]>b[1] and b[2]<=width and b[3]<=height,'ORIGINAL_OCR_BOUNDS')
        total_text+=len(box['text'].encode('utf-8'));need(total_text<=32768,'OCR_TEXT_LIMIT')
        if not intersects(region,b):continue
        found=[]
        for r,row in enumerate(rows):
            if not contains(row,b):continue
            w=row[2]-row[0]
            for c in range(7):
                if (b[0]-row[0])*7>=c*w and (b[2]-row[0])*7<=(c+1)*w:found.append(r*7+c)
        need(len(found)<=1,'UNAMBIGUOUS_OCR_CELL');slots[i]=found[0] if found else -1
        if re.fullmatch(r'[1-9]|[12][0-9]|3[01]',box['text']):
            day=int(box['text']);slot=slots[i]
            need(slot>=0 and days[slot]==0 and day not in seen and day<=calendar.monthrange(requested.year,requested.month)[1],'UNIQUE_LITERAL_DAY')
            seen.add(day);days[slot]=day;indices[slot]=i
            if day==requested.day:target=slot
    need(target>=0,'TARGET_DIGIT_DIRECTLY_READ');prior_day=0;prior_slot=-1
    for slot,day in enumerate(days):
        if day:
            need(day>prior_day and (prior_slot<0 or day-prior_day==slot-prior_slot),'LITERAL_DAY_SPACING')
            prior_day,prior_slot=day,slot
    row_index=target//7;row=rows[row_index];row_h=row[3]-row[1];top=-1;bottom=10**9;max_h=0
    for slot in range(row_index*7,row_index*7+7):
        need(days[slot]>0 and indices[slot]>=0,'SEVEN_DIRECT_TARGET_ROW_DIGITS');box=boxes[indices[slot]];b=box['bounds_ltrb'];h=b[3]-b[1]
        need(box['score']>=0.95 and 2*h<=row_h,'ROW_CONFIDENCE_SCALE');top=max(top,b[1]);bottom=min(bottom,b[3]);max_h=max(max_h,h)
    need(4*max_h>=row_h and 2*(bottom-top)>=max_h,'COMMON_DATE_TEXT_BAND')
    index=indices[target];date_box=boxes[index];db=date_box['bounds_ltrb'];need(date_box['score']>=0.99,'TARGET_DATE_CONFIDENCE')
    c=target%7;w=row[2]-row[0];cell=[row[0]+c*w//7,row[1],row[0]+((c+1)*w+6)//7,row[3]];auxiliary_index=None
    for i,box in enumerate(boxes):
        if i==index or not intersects(cell,box['bounds_ltrb']):continue
        b=box['bounds_ltrb'];need(slots[i]==target and match(r'[¥￥][0-9]{1,6}(\.[0-9]{1,2})?',box['text'])
            and auxiliary_index is None and b[3]-b[1]<=row_h//3,'ONLY_ONE_SEPARATE_TARGET_AUXILIARY');auxiliary_index=i
    need(auxiliary_index is not None,'TARGET_AUXILIARY_GEOMETRY_REQUIRED')
    need(boxes[auxiliary_index]['bounds_ltrb'][1]>=db[3],'DATE_AUXILIARY_NO_OVERLAP')
    x=db[0]+(db[2]-db[0])//2;y=db[1]+(db[3]-db[1])//2
    exact_fields(reading,{'target_slot':target,'target_row':row_index,'actual_literal_days':days,
        'original_target_reading_index':index,'original_target_reading':date_box,
        'auxiliary_geometry':{'original_reading_index':auxiliary_index,'bounds_ltrb':boxes[auxiliary_index]['bounds_ltrb'],
            'one_lower_currency_shaped_detection':True,'recognizer_text_is_amount_proof':False},'x':x,'y':y},'GEOMETRY_EQUALS_ORIGINAL_READING')
    return x,y

def verify_date_only_geometry_v2(source,ocr,reading,date):
    return _verify_date_only_geometry(source,ocr,reading,date,False)

def verify_date_only_geometry_v3(source,ocr,reading,date):
    return _verify_date_only_geometry(source,ocr,reading,date,True)

def verify_date_only_geometry_v4(source,ocr,reading,date):
    return _verify_date_only_geometry(source,ocr,reading,date,True,True,False)


def verify_actual633_date_only_geometry_v2(source,ocr,reading,date):
    # Historical actual633 V2 has a separate, complete original lower-band
    # proof. It is never substituted for V4 or the strict legacy V2 shape.
    return _verify_date_only_geometry(source,ocr,reading,date,False,True,True)


def _verify_date_only_geometry(source,ocr,reading,date,allow_auxiliary_edge_overlap,
                               require_common_band=False,legacy633_overlap=False):
    need(not legacy633_overlap or require_common_band and not allow_auxiliary_edge_overlap,
         'EXPLICIT_CALENDAR_CONTRACT_DOMAIN')
    need(type(reading) is dict and set(reading)==({'actual_literal_days','actual_week_rows','auxiliary_detection_required','auxiliary_geometry','auxiliary_recognition_confidence_used','calendar_price_reported','calendar_price_required_for_date_selection','calendar_price_verified','columns_per_week','date_auxiliary_overlap_accepted','date_confidence_floor','grants_input_authority','height','missing_digits_inferred','month_region','observed_month_title','original_auxiliary_reading','original_target_reading','original_target_reading_index','point_source','reading_purpose','requested_date','row_confidence_floor','schema','score_is_correctness_proof','serialized_record_can_create_live_grant','source_coordinate_space','target_row','target_row_all_seven_dates_directly_read','target_slot','weekday_origin_used','width','x','y'} | ({'auxiliary_edge_policy'} if allow_auxiliary_edge_overlap else set())
        | ({'date_auxiliary_overlap_proof'} if require_common_band else set())),'DATE_ONLY_READING_KEYS')
    need(reading.get('auxiliary_geometry') is None or type(reading.get('auxiliary_geometry')) is dict and set(reading['auxiliary_geometry'])=={'original_reading_index','bounds_ltrb','one_lower_currency_shaped_detection','recognizer_text_is_amount_proof'},'DATE_ONLY_AUXILIARY_KEYS')
    width,height=reading.get('width'),reading.get('height')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192 and width*height<=24000000,'IMAGE_DIMENSIONS')
    exact_fields(reading,{'schema':('hepta.general-calendar-date-only-reading.v4' if require_common_band and not legacy633_overlap
            else 'hepta.general-calendar-date-only-reading.v3' if allow_auxiliary_edge_overlap
            else 'hepta.general-calendar-date-only-reading.v2'),'requested_date':date,
        'columns_per_week':7,'source_coordinate_space':'full_display_pixels','target_row_all_seven_dates_directly_read':True,
        'date_confidence_floor':0.99,'row_confidence_floor':0.95,
        'auxiliary_detection_required':False,'reading_purpose':'select_original_owner_date_only','calendar_price_verified':False,'calendar_price_reported':False,
        'calendar_price_required_for_date_selection':False,'auxiliary_recognition_confidence_used':False,
        'point_source':'center_of_complete_original_target_date_glyph','missing_digits_inferred':False,
        'weekday_origin_used':False,'score_is_correctness_proof':False,
        'grants_input_authority':False,'serialized_record_can_create_live_grant':False},'READING_DOMAIN')
    requested=datetime.date.fromisoformat(date);region,rows=calendar_grid(source,reading,requested,width,height)
    boxes=verified_ocr_boxes(ocr,width,height);need(type(boxes) is list and len(boxes)<=256,'COMPLETE_OCR_BOUND')
    days=[0]*(len(rows)*7);indices=[-1]*len(days);slots=[-1]*len(boxes);seen=set();target=-1;total_text=0
    for i,box in enumerate(boxes):
        need(type(box) is dict and set(box)=={'text','score','bounds_ltrb'} and type(box['text']) is str
            and box['text']!='' and len(box['text'].encode('utf-16-le'))//2<=4096 and '\0' not in box['text']
            and type(box['score']) in (int,float) and 0<=box['score']<=1,'ORIGINAL_OCR_BOX')
        b=box['bounds_ltrb'];need(type(b) is list and len(b)==4 and all(integer(v) for v in b)
            and b[0]>=0 and b[1]>=0 and b[2]>b[0] and b[3]>b[1] and b[2]<=width and b[3]<=height,'ORIGINAL_OCR_BOUNDS')
        total_text+=len(box['text'].encode('utf-8'));need(total_text<=32768,'OCR_TEXT_LIMIT')
        if not intersects(region,b):continue
        found=[]
        for r,row in enumerate(rows):
            if not contains(row,b):continue
            w=row[2]-row[0]
            for c in range(7):
                if (b[0]-row[0])*7>=c*w and (b[2]-row[0])*7<=(c+1)*w:found.append(r*7+c)
        need(len(found)<=1,'UNAMBIGUOUS_OCR_CELL');slots[i]=found[0] if found else -1
        if re.fullmatch(r'[1-9]|[12][0-9]|3[01]',box['text']):
            day=int(box['text']);slot=slots[i]
            need(slot>=0 and days[slot]==0 and day not in seen and day<=calendar.monthrange(requested.year,requested.month)[1],'UNIQUE_LITERAL_DAY')
            seen.add(day);days[slot]=day;indices[slot]=i
            if day==requested.day:target=slot
    need(target>=0,'TARGET_DIGIT_DIRECTLY_READ');prior_day=0;prior_slot=-1
    for slot,day in enumerate(days):
        if day:
            need(day>prior_day and (prior_slot<0 or day-prior_day==slot-prior_slot),'LITERAL_DAY_SPACING')
            prior_day,prior_slot=day,slot
    row_index=target//7;row=rows[row_index];row_h=row[3]-row[1];top=-1;bottom=10**9;max_h=0
    for slot in range(row_index*7,row_index*7+7):
        need(days[slot]>0 and indices[slot]>=0,'SEVEN_DIRECT_TARGET_ROW_DIGITS');box=boxes[indices[slot]];b=box['bounds_ltrb'];h=b[3]-b[1]
        need(box['score']>=0.95 and 2*h<=row_h,'ROW_CONFIDENCE_SCALE');top=max(top,b[1]);bottom=min(bottom,b[3]);max_h=max(max_h,h)
    need(4*max_h>=row_h and 2*(bottom-top)>=max_h,'COMMON_DATE_TEXT_BAND')
    index=indices[target];date_box=boxes[index];db=date_box['bounds_ltrb'];need(date_box['score']>=0.99,'TARGET_DATE_CONFIDENCE')
    c=target%7;w=row[2]-row[0];cell=[row[0]+c*w//7,row[1],row[0]+((c+1)*w+6)//7,row[3]];auxiliary_index=None
    for i,box in enumerate(boxes):
        if i==index or not intersects(cell,box['bounds_ltrb']):continue
        b=box['bounds_ltrb'];need(slots[i]==target and match(r'[¥￥][0-9]{1,6}(\.[0-9]{1,2})?',box['text'])
            and auxiliary_index is None and b[3]-b[1]<=row_h//3,'ONLY_ONE_SEPARATE_TARGET_AUXILIARY');auxiliary_index=i
    x=db[0]+(db[2]-db[0])//2;y=db[1]+(db[3]-db[1])//2
    date_height=db[3]-db[1];auxiliary_overlap=0;point_gap=None
    if auxiliary_index is not None:
        ab=boxes[auxiliary_index]['bounds_ltrb'];auxiliary_overlap=max(0,db[3]-ab[1]);point_gap=ab[1]-y
        if allow_auxiliary_edge_overlap:
            need(ab[3]>db[3] and 8*auxiliary_overlap<=min(date_height,ab[3]-ab[1])
                and 4*point_gap>=date_height,'DATE_AUXILIARY_EDGE_MARGIN')
        elif not legacy633_overlap:need(auxiliary_overlap==0,'DATE_AUXILIARY_NO_OVERLAP')
    if require_common_band:
        need(db[0]<=x<db[2] and db[1]<=y<db[3],'POINT_INSIDE_ORIGINAL_DATE_GLYPH')
        if legacy633_overlap:need(auxiliary_overlap>0,'ACTUAL633_V2_OVERLAP_PROOF_DOMAIN')
        expected_proof=None
        if auxiliary_overlap>0:
            ab=boxes[auxiliary_index]['bounds_ltrb']
            need(ab[1]>=bottom and ab[1]>y and ab[3]>db[3],
                 'DATE_AUXILIARY_OVERLAP_OUTSIDE_LOWER_BAND')
            for i,box in enumerate(boxes):
                b=box['bounds_ltrb']
                need(i==index or not(b[0]<=x<b[2] and b[1]<=y<b[3]),
                     'DATE_CENTER_INTERSECTS_OTHER_READING')
            expected_proof={'schema':'hepta.general-calendar-lower-auxiliary-geometry.v1',
                'common_date_text_band_top':top,'common_date_text_band_bottom':bottom,
                'original_seven_date_reading_indices':indices[row_index*7:row_index*7+7],
                'original_date_reading_index':index,'original_date_reading':date_box,
                'original_auxiliary_reading_index':auxiliary_index,'original_auxiliary_reading':boxes[auxiliary_index],
                'target_cell_ltrb':cell,'target_slot':target,'vertical_overlap_pixels':db[3]-ab[1],
                'original_center_x':x,'original_center_y':y,'original_center_outside_all_other_readings':True,
                'auxiliary_outside_common_date_text_band':True,'pixel_colors_inspected':False,
                'price_verified':False,'grants_input_authority':False}
        need(same_json(reading.get('date_auxiliary_overlap_proof'),expected_proof),
             'EXACT_ORIGINAL_LOWER_AUXILIARY_PROOF')
    exact_fields(reading,{'date_auxiliary_overlap_accepted':auxiliary_overlap>0,'target_slot':target,'target_row':row_index,'actual_literal_days':days,
        'original_target_reading_index':index,'original_target_reading':date_box,
        'original_auxiliary_reading':None if auxiliary_index is None else boxes[auxiliary_index],
        'auxiliary_geometry':None if auxiliary_index is None else {'original_reading_index':auxiliary_index,'bounds_ltrb':boxes[auxiliary_index]['bounds_ltrb'],
            'one_lower_currency_shaped_detection':True,'recognizer_text_is_amount_proof':False},'x':x,'y':y},'GEOMETRY_EQUALS_ORIGINAL_READING')
    if allow_auxiliary_edge_overlap:
        policy=reading.get('auxiliary_edge_policy')
        need(type(policy) is dict and set(policy)=={'schema','maximum_overlap_denominator',
            'minimum_point_gap_denominator','overlap_pixels','point_to_auxiliary_top_pixels','point_in_auxiliary_box'},
            'DATE_AUXILIARY_EDGE_POLICY_KEYS')
        exact_fields(policy,{'schema':'hepta.calendar-date-auxiliary-edge.v1','maximum_overlap_denominator':8,
            'minimum_point_gap_denominator':4,'overlap_pixels':auxiliary_overlap,
            'point_to_auxiliary_top_pixels':point_gap,'point_in_auxiliary_box':False},'DATE_AUXILIARY_EDGE_POLICY')
    return x,y


def verify_legacy_local_date_v2_geometry(source,ocr,reading,date):
    need(type(reading) is dict and reading.get('schema')=='hepta.general-calendar-local-date-reading.v2','LEGACY_V2_READING_SCHEMA')
    width,height=reading.get('width'),reading.get('height')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192 and width*height<=24000000,'IMAGE_DIMENSIONS')
    date_only=reading.get('schema')=='hepta.general-calendar-local-date-reading.v2'
    need(date_only or reading.get('schema')=='hepta.general-calendar-local-date-reading.v1','READING_SCHEMA')
    if date_only:
        exact_fields(reading,{'price_required_for_date_selection':False,'price_used_for_date_point':False},'DATE_ONLY_PRICE_ROLE')
        need('price_confidence_floor' not in reading,'DATE_ONLY_HAS_NO_PRICE_CONFIDENCE_CLAIM')
    else:
        exact_fields(reading,{'price_confidence_floor':0.90},'LEGACY_PRICE_CONFIDENCE_FLOOR')
    exact_fields(reading,{'requested_date':date,
        'columns_per_week':7,'source_coordinate_space':'full_display_pixels','target_row_all_seven_dates_directly_read':True,
        'date_price_overlap_accepted':False,'date_confidence_floor':0.99,'row_confidence_floor':0.95,
        'point_source':'center_of_complete_original_target_date_glyph','missing_digits_inferred':False,
        'weekday_origin_used':False,'price_is_flight_result':False,'score_is_correctness_proof':False,
        'grants_input_authority':False,'serialized_record_can_create_live_grant':False},'READING_DOMAIN')
    requested=datetime.date.fromisoformat(date);region,rows=calendar_grid(source,reading,requested,width,height)
    boxes=verified_ocr_boxes(ocr,width,height);need(type(boxes) is list and len(boxes)<=256,'COMPLETE_OCR_BOUND')
    days=[0]*(len(rows)*7);indices=[-1]*len(days);slots=[-1]*len(boxes);seen=set();target=-1;total_text=0
    for i,box in enumerate(boxes):
        need(type(box) is dict and set(box)=={'text','score','bounds_ltrb'} and type(box['text']) is str
            and box['text']!='' and len(box['text'].encode('utf-16-le'))//2<=4096 and '\0' not in box['text']
            and type(box['score']) in (int,float) and 0<=box['score']<=1,'ORIGINAL_OCR_BOX')
        b=box['bounds_ltrb'];need(type(b) is list and len(b)==4 and all(integer(v) for v in b)
            and b[0]>=0 and b[1]>=0 and b[2]>b[0] and b[3]>b[1] and b[2]<=width and b[3]<=height,'ORIGINAL_OCR_BOUNDS')
        total_text+=len(box['text'].encode('utf-8'));need(total_text<=32768,'OCR_TEXT_LIMIT')
        if not intersects(region,b):continue
        found=[]
        for r,row in enumerate(rows):
            if not contains(row,b):continue
            w=row[2]-row[0]
            for c in range(7):
                if (b[0]-row[0])*7>=c*w and (b[2]-row[0])*7<=(c+1)*w:found.append(r*7+c)
        need(len(found)<=1,'UNAMBIGUOUS_OCR_CELL');slots[i]=found[0] if found else -1
        if re.fullmatch(r'[1-9]|[12][0-9]|3[01]',box['text']):
            day=int(box['text']);slot=slots[i]
            need(slot>=0 and days[slot]==0 and day not in seen and day<=calendar.monthrange(requested.year,requested.month)[1],'UNIQUE_LITERAL_DAY')
            seen.add(day);days[slot]=day;indices[slot]=i
            if day==requested.day:target=slot
    need(target>=0,'TARGET_DIGIT_DIRECTLY_READ');prior_day=0;prior_slot=-1
    for slot,day in enumerate(days):
        if day:
            need(day>prior_day and (prior_slot<0 or day-prior_day==slot-prior_slot),'LITERAL_DAY_SPACING')
            prior_day,prior_slot=day,slot
    row_index=target//7;row=rows[row_index];row_h=row[3]-row[1];top=-1;bottom=10**9;max_h=0
    for slot in range(row_index*7,row_index*7+7):
        need(days[slot]>0 and indices[slot]>=0,'SEVEN_DIRECT_TARGET_ROW_DIGITS');box=boxes[indices[slot]];b=box['bounds_ltrb'];h=b[3]-b[1]
        need(box['score']>=0.95 and 2*h<=row_h,'ROW_CONFIDENCE_SCALE');top=max(top,b[1]);bottom=min(bottom,b[3]);max_h=max(max_h,h)
    need(4*max_h>=row_h and 2*(bottom-top)>=max_h,'COMMON_DATE_TEXT_BAND')
    index=indices[target];date_box=boxes[index];db=date_box['bounds_ltrb'];need(date_box['score']>=0.99,'TARGET_DATE_CONFIDENCE')
    c=target%7;w=row[2]-row[0];cell=[row[0]+c*w//7,row[1],row[0]+((c+1)*w+6)//7,row[3]];price_index=None
    for i,box in enumerate(boxes):
        if i==index or not intersects(cell,box['bounds_ltrb']):continue
        b=box['bounds_ltrb'];need(slots[i]==target and match(r'[¥￥][0-9]{1,6}(\.[0-9]{1,2})?',box['text'])
            and price_index is None and b[3]-b[1]<=row_h//3,'ONLY_ONE_SEPARATE_TARGET_PRICE');price_index=i
    if not date_only:need(price_index is not None and boxes[price_index]['score']>=0.90,'TARGET_PRICE_CONFIDENCE')
    if price_index is not None:need(boxes[price_index]['bounds_ltrb'][1]>=db[3],'DATE_PRICE_NO_OVERLAP')
    x=db[0]+(db[2]-db[0])//2;y=db[1]+(db[3]-db[1])//2
    exact_fields(reading,{'target_slot':target,'target_row':row_index,'actual_literal_days':days,
        'original_target_reading_index':index,'original_target_reading':date_box,
        'original_target_price_index':price_index,'original_target_price':None if price_index is None else boxes[price_index],
        'x':x,'y':y},'GEOMETRY_EQUALS_ORIGINAL_READING')
    return x,y


def verify_geometry(source,ocr,reading,date):
    if type(reading) is dict and reading.get('schema')=='hepta.general-calendar-date-only-reading.v4':
        return verify_date_only_geometry_v4(source,ocr,reading,date)
    if (type(reading) is dict and reading.get('schema')=='hepta.general-calendar-date-only-reading.v2'
            and 'date_auxiliary_overlap_proof' in reading):
        return verify_actual633_date_only_geometry_v2(source,ocr,reading,date)
    if type(reading) is dict and reading.get('schema')=='hepta.general-calendar-date-only-reading.v3':
        return verify_date_only_geometry_v3(source,ocr,reading,date)
    if type(reading) is dict and reading.get('schema')=='hepta.general-calendar-date-only-reading.v2':
        return verify_date_only_geometry_v2(source,ocr,reading,date)
    if type(reading) is dict and reading.get('schema')=='hepta.general-calendar-local-date-reading.v2':
        return verify_legacy_local_date_v2_geometry(source,ocr,reading,date)
    if type(reading) is dict and reading.get('schema')=='hepta.general-calendar-date-only-reading.v1':
        return verify_date_only_geometry(source,ocr,reading,date)
    width,height=reading.get('width'),reading.get('height')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192 and width*height<=24000000,'IMAGE_DIMENSIONS')
    exact_fields(reading,{'schema':'hepta.general-calendar-local-date-reading.v1','requested_date':date,
        'columns_per_week':7,'source_coordinate_space':'full_display_pixels','target_row_all_seven_dates_directly_read':True,
        'date_price_overlap_accepted':False,'date_confidence_floor':0.99,'row_confidence_floor':0.95,'price_confidence_floor':0.90,
        'point_source':'center_of_complete_original_target_date_glyph','missing_digits_inferred':False,
        'weekday_origin_used':False,'price_is_flight_result':False,'score_is_correctness_proof':False,
        'grants_input_authority':False,'serialized_record_can_create_live_grant':False},'READING_DOMAIN')
    requested=datetime.date.fromisoformat(date);region,rows=calendar_grid(source,reading,requested,width,height)
    boxes=verified_ocr_boxes(ocr,width,height);need(type(boxes) is list and len(boxes)<=256,'COMPLETE_OCR_BOUND')
    days=[0]*(len(rows)*7);indices=[-1]*len(days);slots=[-1]*len(boxes);seen=set();target=-1;total_text=0
    for i,box in enumerate(boxes):
        need(type(box) is dict and set(box)=={'text','score','bounds_ltrb'} and type(box['text']) is str
            and box['text']!='' and len(box['text'].encode('utf-16-le'))//2<=4096 and '\0' not in box['text']
            and type(box['score']) in (int,float) and 0<=box['score']<=1,'ORIGINAL_OCR_BOX')
        b=box['bounds_ltrb'];need(type(b) is list and len(b)==4 and all(integer(v) for v in b)
            and b[0]>=0 and b[1]>=0 and b[2]>b[0] and b[3]>b[1] and b[2]<=width and b[3]<=height,'ORIGINAL_OCR_BOUNDS')
        total_text+=len(box['text'].encode('utf-8'));need(total_text<=32768,'OCR_TEXT_LIMIT')
        if not intersects(region,b):continue
        found=[]
        for r,row in enumerate(rows):
            if not contains(row,b):continue
            w=row[2]-row[0]
            for c in range(7):
                if (b[0]-row[0])*7>=c*w and (b[2]-row[0])*7<=(c+1)*w:found.append(r*7+c)
        need(len(found)<=1,'UNAMBIGUOUS_OCR_CELL');slots[i]=found[0] if found else -1
        if re.fullmatch(r'[1-9]|[12][0-9]|3[01]',box['text']):
            day=int(box['text']);slot=slots[i]
            need(slot>=0 and days[slot]==0 and day not in seen and day<=calendar.monthrange(requested.year,requested.month)[1],'UNIQUE_LITERAL_DAY')
            seen.add(day);days[slot]=day;indices[slot]=i
            if day==requested.day:target=slot
    need(target>=0,'TARGET_DIGIT_DIRECTLY_READ');prior_day=0;prior_slot=-1
    for slot,day in enumerate(days):
        if day:
            need(day>prior_day and (prior_slot<0 or day-prior_day==slot-prior_slot),'LITERAL_DAY_SPACING')
            prior_day,prior_slot=day,slot
    row_index=target//7;row=rows[row_index];row_h=row[3]-row[1];top=-1;bottom=10**9;max_h=0
    for slot in range(row_index*7,row_index*7+7):
        need(days[slot]>0 and indices[slot]>=0,'SEVEN_DIRECT_TARGET_ROW_DIGITS');box=boxes[indices[slot]];b=box['bounds_ltrb'];h=b[3]-b[1]
        need(box['score']>=0.95 and 2*h<=row_h,'ROW_CONFIDENCE_SCALE');top=max(top,b[1]);bottom=min(bottom,b[3]);max_h=max(max_h,h)
    need(4*max_h>=row_h and 2*(bottom-top)>=max_h,'COMMON_DATE_TEXT_BAND')
    index=indices[target];date_box=boxes[index];db=date_box['bounds_ltrb'];need(date_box['score']>=0.99,'TARGET_DATE_CONFIDENCE')
    c=target%7;w=row[2]-row[0];cell=[row[0]+c*w//7,row[1],row[0]+((c+1)*w+6)//7,row[3]];price_index=None
    for i,box in enumerate(boxes):
        if i==index or not intersects(cell,box['bounds_ltrb']):continue
        b=box['bounds_ltrb'];need(slots[i]==target and match(r'[¥￥][0-9]{1,6}(\.[0-9]{1,2})?',box['text'])
            and price_index is None and b[3]-b[1]<=row_h//3,'ONLY_ONE_SEPARATE_TARGET_PRICE');price_index=i
    need(price_index is not None and boxes[price_index]['score']>=0.90,'TARGET_PRICE_CONFIDENCE')
    need(boxes[price_index]['bounds_ltrb'][1]>=db[3],'DATE_PRICE_NO_OVERLAP')
    x=db[0]+(db[2]-db[0])//2;y=db[1]+(db[3]-db[1])//2
    exact_fields(reading,{'target_slot':target,'target_row':row_index,'actual_literal_days':days,
        'original_target_reading_index':index,'original_target_reading':date_box,
        'original_target_price_index':price_index,'original_target_price':boxes[price_index],'x':x,'y':y},'GEOMETRY_EQUALS_ORIGINAL_READING')
    return x,y


GRANT_MUTABLE={'open_attempt_id','date_attempt_id','opening_replan','date_replan'}
def grant_snapshot(value,binding,open_id,date_id,date_replan_stage=None):
    need(type(value) is dict and set(value)==set(binding),'GRANT_FIELDS')
    need(same_json({k:v for k,v in value.items() if k not in GRANT_MUTABLE},
                   {k:v for k,v in binding.items() if k not in GRANT_MUTABLE}),'ORIGINAL_GRANT_BINDING')
    exact_fields(value,{'open_attempt_id':open_id,'date_attempt_id':date_id},'REAL_ATTEMPT_AUDIT_STAGE')
    if 'opening_replan' in binding:
        expected=None if open_id is None else binding['opening_replan']
        need(same_json(value['opening_replan'],expected),'ORIGINAL_OPENING_REPLAN_STAGE')
    if 'date_replan' in binding:
        expected=binding['date_replan'] if date_id is not None else date_replan_stage
        need(same_json(value['date_replan'],expected),'ORIGINAL_DATE_REPLAN_STAGE')
def observed_record(data,base,oid,binding):
    need(exact_id(oid),'OBSERVATION_ID')
    obs=require_record(data,base+'observation-'+oid+'.json');same_scope(obs,binding,True);nodes_by(obs)
    exact_fields(obs,{'observation_id':oid,'task_id_android':binding['task_id_android'],'image_captured':False},'SAME_TASK_TEXT_OBSERVATION')
    for key in ('window_before','window_after'):
        window_proof(obs.get(key),obs,binding)
        exact_fields(obs[key],{'task_token_id':binding['task_token_id'],'parent_task_id':binding['parent_task_id']},'ORIGINAL_OWNED_TASK_TOKEN')
    need(obs['finished_elapsed_ms']<binding['original_work_deadline_elapsed_ms'],'OBSERVATION_WITHIN_ORIGINAL_WORK')
    return obs
def original_model(data,state,binding,plan):
    if native_flight(binding):
        need(_NATIVE_RECEIPTS is not None,'NATIVE_RECEIPTS_BOUND')
        raw=plan.get('original_model_output');spec=owner_spec(state['instruction']);flat_proposal(raw,spec)
        system=SEARCH_SYSTEM+'\n本次只输出 search_flights 的七字段 JSON 对象：tool、from、to、departure_date、adults、trip、cabin。不要输出 XML、Markdown、hepta_action 或执行结果。'
        terminal=data['files']['files/general-app-v1/'+binding['task_id']+'/RESULT.json']['value']
        proof=_NATIVE_RECEIPTS.native_flight_parent(data,state,terminal,binding,plan,system)
        model=require_record(data,'files/general-app-v1/'+binding['task_id']+'/model-'+binding['parent_model_run_id']+'.json')
        observed=observed_record(data,'files/general-app-v1/'+binding['task_id']+'/',model['observation_id'],binding)
        need(observed['finished_elapsed_ms']<=model['native_search_proposal']['model_request_started_elapsed_ms'],'ORIGINAL_PARENT_OBSERVATION_BEFORE_CALL')
        return raw,spec,proof,proof
    task=binding['task_id'];mid=binding['parent_model_run_id'];model='files/litert021-runs/'+task+'/'
    raw=plan.get('original_model_output');spec=owner_spec(state['instruction']);flat_proposal(raw,spec)
    need(sha(raw)==binding['raw_proposal_sha256'],'ORIGINAL_PROPOSAL_SHA')
    path=model+'search-request-'+mid+'.json';request=require_record(data,path)
    response=require_record(data,model+'search-result-'+mid+'.json',binding['model_receipt_sha256'])
    exact_fields(request,{'task_id':task,'request_id':mid,'runtime_generation':binding['runtime_generation'],
        'runtime_config_sha256':binding['runtime_config_sha256'],'owner_sha256':binding['owner_sha256'],
        'prompt':state['instruction'],'prompt_sha256':sha(state['instruction']),'display_id':binding['display_id'],
        'package':PACKAGE,'max_output_tokens':256,'proposal_contract':'hepta.local-read-only-search-proposal.v1',
        'model_output_executes_tools':False,'system':SEARCH_SYSTEM,'system_sha256':sha(SEARCH_SYSTEM),
        'response_schema':original_search_schema(request.get('response_schema'),spec)},'ORIGINAL_SEARCH_REQUEST')
    need(request.get('response_schema_sha256')==sha(nested_wire(data,path,'response_schema')),'ORIGINAL_SEARCH_SCHEMA_WIRE')
    lease_wire='hepta.mobi047.display-binding.v1\n'+''.join(str(len(v))+':'+v+'\n' for v in (binding['task_id'],binding['owner_sha256'],binding['generation'],str(binding['display_id'])))
    need(request.get('display_lease_sha256')==sha(lease_wire) and integer(request.get('request_deadline_elapsed_ms'))
        and 0<request['request_deadline_elapsed_ms']<=binding['original_work_deadline_elapsed_ms'],'ORIGINAL_MODEL_DEADLINE')
    callback_response(response,request,binding,raw)
    return raw,spec,request,response
def ordinary_model(data,state,binding,parent_request,parent_response,row,obs):
    if native_flight(binding):
        mid=row.get('model_run_id');need(exact_id(mid) and mid!=binding['parent_model_run_id'],'ORDINARY_NATIVE_RUN')
        terminal=data['files']['files/general-app-v1/'+binding['task_id']+'/RESULT.json']['value']
        output,proof=_NATIVE_RECEIPTS.decision(data,state,terminal,mid,binding,obs)
        need(proof['model']['grammar_sha256']==row.get('grammar_sha256')
            and proof['worker_generation']==parent_request['worker_generation']
            and proof['worker_pid']==parent_response['worker_pid'] and proof['app_pid']==parent_response['app_pid']
            and proof['request_sequence']>parent_response['request_sequence'],'SAME_ORIGINAL_NATIVE_WORKER')
        return output,proof,proof
    mid=row.get('model_run_id');need(exact_id(mid) and mid!=binding['parent_model_run_id'],'ORDINARY_MODEL_RUN')
    base='files/general-app-v1/'+binding['task_id']+'/';model='files/litert021-runs/'+binding['task_id']+'/'
    captured=require_record(data,base+'model-'+mid+'.json');raw=captured.get('raw')
    need(type(raw) is str and len(raw.encode('utf-8'))<=16384,'ORIGINAL_ORDINARY_RAW')
    exact_fields(captured,{'schema':'hepta.general-app-model-response.v1','task_id':binding['task_id'],
        'observation_id':obs['observation_id'],'model_run_id':mid,'runtime_generation':binding['runtime_generation'],
        'grammar_sha256':row.get('grammar_sha256'),'image_captured':False,'image_sha256':None,
        'model_maximum_tokens':256,'model_profile':state['expected_profile'],'external_model_used':False},'ORDINARY_SESSION_MODEL_RECORD')
    need(digest(captured.get('grammar_sha256')),'ORIGINAL_GRAMMAR_SHA')
    path=model+'request-'+mid+'.json';request=require_record(data,path);response=require_record(data,model+'result-'+mid+'.json')
    exact_fields(request,{'task_id':binding['task_id'],'request_id':mid,'runtime_generation':binding['runtime_generation'],
        'runtime_config_sha256':binding['runtime_config_sha256'],'worker_generation':parent_request['worker_generation'],
        'owner_sha256':binding['owner_sha256'],'package':PACKAGE,'display_id':binding['display_id'],
        'display_lease_sha256':parent_request['display_lease_sha256'],'max_output_tokens':256,
        'observation_id':obs['observation_id'],'observation_sha256':data['files'][base+'observation-'+obs['observation_id']+'.json']['sha256']},'ORDINARY_SAME_ENGINE_REQUEST')
    need(type(request.get('system')) is str and type(request.get('prompt')) is str and type(request.get('response_schema')) is dict,'FULL_ORDINARY_MODEL_INPUT')
    for field in ('system','prompt'):
        need(request.get(field+'_sha256')==sha(request[field]),'FULL_ORDINARY_'+field)
    need(request['response_schema_sha256']==sha(nested_wire(data,path,'response_schema'))
        and request['prompt_sha256']==captured.get('prompt_sha256')
        and len(request['prompt'].encode('utf-8'))==captured.get('prompt_utf8_bytes'),'UNCHANGED_ORDINARY_INPUT_BYTES')
    prompt=strict_json(request['prompt'])
    exact_fields(prompt,{'owner':state['instruction'],'package':PACKAGE,'observation_id':obs['observation_id']},'FULL_OWNER_IN_MODEL_PROMPT')
    need(integer(request.get('request_deadline_elapsed_ms')) and obs['finished_elapsed_ms']<request['request_deadline_elapsed_ms']
        <=binding['original_work_deadline_elapsed_ms'],'ORDINARY_ORIGINAL_DEADLINE')
    callback_response(response,request,dict(binding,parent_model_run_id=mid),raw)
    need(response['pid']==parent_response['pid'] and response['worker_generation']==parent_response['worker_generation'],'SAME_PREPARED_WORKER')
    output=strict_json(raw);exact_fields(output,{'package':PACKAGE,'observation_id':obs['observation_id']},'MODEL_OBSERVED_ACTION_SCOPE')
    return output,request,response


def final_graph_read_count(receipt,last,whole,calendar_child):
    need(type(last) is dict and integer(last.get('graph_reads')),'FINAL_GRAPH_READ_COUNT_TYPE')
    reads=last['graph_reads']
    if reads==1:
        need('discarded_final_graph' not in last,'NO_UNDECLARED_FINAL_GRAPH_DISCARD')
        return 1
    need(reads==2 and calendar_child is True and whole is False,'CALENDAR_OPEN_ONLY_GRAPH_DISCARD')
    exact_fields(receipt,{'actor_kind':'tool_workflow','model_issued':False,'action':'click',
        'model_observed_image':False},'FINAL_GRAPH_DISCARD_CLOSED_ACTOR')
    exact_fields(receipt.get('tool_workflow'),{'schema':'hepta.general-calendar-child.v1',
        'kind':'open_observed_calendar','local_step':1,'actor_kind':'local_calendar_tool',
        'model_issued':False,'model_coordinates_used':False,'input_authority_from_serialized_record':False},
        'FINAL_GRAPH_DISCARD_CLOSED_OPEN')
    exact_fields(receipt.get('calendar_open_binding'),{'schema':'hepta.general-calendar-open-binding.v1',
        'source_and_fresh_complete_form_equal':True,'live_form_identity_and_subtree_verified':True,
        'serialized_record_grants_authority':False},'FINAL_GRAPH_DISCARD_RETAINED_PREPARATION')
    need(last.get('calendar_open_form_live_identity_verified') is True,'FINAL_GRAPH_DISCARD_NEW_LIVE_FORM_GATE')
    discarded=last.get('discarded_final_graph')
    keys={'schema','reason','failed_read_started_elapsed_ms','failed_read_finished_elapsed_ms',
        'replacement_started_elapsed_ms','original_deadline_elapsed_ms','maximum_graph_read_attempts',
        'failed_graph_returned','partial_graph_reused','original_deadlines_extended','proof_renewed',
        'input_or_model_replayed','grants_action_authority'}
    need(type(discarded) is dict and set(discarded)==keys,'FINAL_GRAPH_DISCARD_EXACT_FIELDS')
    exact_fields(discarded,{'schema':'hepta.general-calendar-final-read-discard.v1',
        'maximum_graph_read_attempts':2,
        'failed_graph_returned':False,'partial_graph_reused':False,'original_deadlines_extended':False,
        'proof_renewed':False,'input_or_model_replayed':False,'grants_action_authority':False},
        'FINAL_GRAPH_DISCARD_READ_ONLY')
    need(discarded.get('reason') in ('GENERAL_APP_NODE_REFRESH_STALE','GENERAL_APP_CHILD_UNAVAILABLE'),
        'FINAL_GRAPH_DISCARD_CLOSED_REASON')
    times=('failed_read_started_elapsed_ms','failed_read_finished_elapsed_ms',
        'replacement_started_elapsed_ms','original_deadline_elapsed_ms')
    need(all(integer(discarded.get(k)) for k in times)
        and all(integer(last.get(k)) for k in ('started_elapsed_ms','finished_elapsed_ms','read_deadline_elapsed_ms')),
        'FINAL_GRAPH_DISCARD_CLOCK_TYPES')
    need(discarded['failed_read_started_elapsed_ms']==last['started_elapsed_ms']
        <=discarded['failed_read_finished_elapsed_ms']<=discarded['replacement_started_elapsed_ms']
        <=last['finished_elapsed_ms']<last['read_deadline_elapsed_ms']==discarded['original_deadline_elapsed_ms']
        and last['finished_elapsed_ms']-last['started_elapsed_ms']<2500,'FINAL_GRAPH_DISCARD_ORIGINAL_CLOCK')
    return 2

def final_input(receipt,fresh,binding,whole,calendar_child=False,calendar_source=None,calendar_spec=None):
    last=receipt.get('final_input_read')
    reads=final_graph_read_count(receipt,last,whole,calendar_child)
    exact_fields(last,{'schema':'hepta.general-app-final-input-read.v1','complete':True,
        'original_observation_finished_elapsed_ms':fresh['finished_elapsed_ms'],'freshness_ms':2500,
        'freshness_origin':'actual_final_read_start','expected_graph_sha256':fresh['graph_sha256'],
        'expected_window_set_sha256':fresh['window_set_sha256'],'complete_graph_equality_required':whole,
        'target_continuity':'unchanged_complete_graph' if whole else 'same_live_ax_identity_and_subtree',
        'window_set_sha256':fresh['window_set_sha256'],'display_id':binding['display_id'],
        'window_id':fresh['window_id'],'task_id_android':binding['task_id_android'],
        'original_window_ownership':fresh['window_after'],'proof_renewed':False,'graph_reads':reads,
        'input_or_model_replayed':False},'REAL_FINAL_INPUT_READ')
    keys=('started_elapsed_ms','finished_elapsed_ms','read_deadline_elapsed_ms','original_preparation_deadline_elapsed_ms')
    need(all(integer(last.get(k)) for k in keys) and digest(last.get('graph_sha256')),'FINAL_READ_VALUES')
    need(fresh['finished_elapsed_ms']<=last['started_elapsed_ms']<=last['finished_elapsed_ms']<last['read_deadline_elapsed_ms']
        <=min(last['original_preparation_deadline_elapsed_ms'],binding['original_work_deadline_elapsed_ms'],fresh['window_after']['expires_elapsed_ms'])
        and last['finished_elapsed_ms']-last['started_elapsed_ms']<2500
        and last['finished_elapsed_ms']<=receipt['finished_elapsed_ms'],'FINAL_READ_ORIGINAL_FRESHNESS')
    if whole:need(last['graph_sha256']==fresh['graph_sha256'] and last.get('prepared_node_id') is None,'COMPLETE_FINAL_GRAPH')
    elif (calendar_child is True and type(receipt.get('calendar_open_binding')) is dict
            and receipt['calendar_open_binding'].get('complete_form_comparison')==OPEN_RELATIVE_FORM_COMPARISON):
        # Only the closed calendar Child may use capture-local references. The
        # full original source/prepared/final proof is checked before this path.
        need(type(calendar_source) is dict and type(calendar_spec) is dict,'OPEN_RELATIVE_ORIGINAL_CONTEXT')
        require_child(receipt,binding,calendar_source,1,binding['open_attempt_id'],None)
        prepared=verify_calendar_open_binding(receipt,calendar_source,fresh,binding,calendar_spec)
        original=calendar_open_projection(calendar_source,calendar_spec)
        exact_fields(receipt,{'proposed_node_id':original['date_node_id'],
            'node_id':prepared['date_node_id'],'node_path':prepared['date_node_path']},
            'OPEN_RELATIVE_CAPTURE_LOCAL_REFERENCES')
        exact_fields(last,{'prepared_node_id':receipt['node_id']},'FINAL_LIVE_NODE')
    else:exact_fields(last,{'prepared_node_id':receipt['node_id'],'current_node_path':receipt['node_path']},'FINAL_LIVE_NODE')
    return last
def accepted_attempt(data,base,binding,aid,expected_sha,source,mid,whole,calendar_child=False,calendar_spec=None):
    need(match(UUID,aid),'ORIGINAL_ATTEMPT_UUID')
    claim=require_record(data,base+'attempt-'+aid+'.claim.json')
    result=require_record(data,base+'attempt-'+aid+'.result.json',expected_sha)
    same_scope(claim,binding);same_scope(result,binding)
    common={'schema':'hepta.general-app-action-attempt.v1','attempt_id':aid,'model_run_id':mid,
        'observation_id':source['observation_id'],'display_id':binding['display_id'],'window_id':source['window_id'],
        'task_id_android':binding['task_id_android'],'action':'click','physical_input':False,
        'requires_human_confirmation':False,'confirmation_nonce':None,'text_utf8_bytes':0,'text_sha256':None}
    exact_fields(claim,common,'ORIGINAL_ACTION_CLAIM');exact_fields(result,common,'ACTUAL_ACTION_RETURN')
    exact_fields(claim,{'dispatch_attempted':False,'accepted':None},'CLAIM_BEFORE_INPUT')
    exact_fields(result,{'dispatch_attempted':True,'accepted':True},'REAL_ACCEPTED_RETURN')
    need('error' not in result and integer(result.get('finished_elapsed_ms')),'NO_FAILED_ACTION_RETURN')
    for key,value in claim.items():
        if key not in ('accepted','dispatch_attempted'):need(key in result and same_json(value,result[key]),'CLAIM_RESULT_IMMUTABILITY_'+key)
    fresh=observed_record(data,base,result.get('fresh_observation_id'),binding)
    need(fresh['observation_id']!=source['observation_id'] and source['finished_elapsed_ms']<=fresh['started_elapsed_ms']
        <=fresh['finished_elapsed_ms']<=result['finished_elapsed_ms']<binding['original_work_deadline_elapsed_ms']
        and result['finished_elapsed_ms']-source['started_elapsed_ms']<90000,'INPUT_CAPTURE_RETURN_ORDER')
    need(source['window_set_sha256']==fresh['window_set_sha256'] and source['window_id']==fresh['window_id']
        and result['graph_sha256']==fresh['graph_sha256'],'SAME_CURRENT_WINDOW')
    if whole:need(source['graph_sha256']==fresh['graph_sha256'],'UNCHANGED_WHOLE_SOURCE_GRAPH')
    final_input(result,fresh,binding,whole,calendar_child=calendar_child,calendar_source=source,calendar_spec=calendar_spec)
    if calendar_child:need(result['finished_elapsed_ms']<binding['local_tool_deadline_elapsed_ms'],'LOCAL_TOOL_DEADLINE')
    return claim,result,fresh


OCR_EXPECTED={'schema':'hepta.general-app-visual-semantics.v1','coordinate_space':'full_display_pixels',
 'revision':'PaddleOCR:dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf;det:2ba1506c0380b8f0b03dd142459aac66d4421f6c;rec:2612ab37152ae0a677521bae4e1e3d4fb4cf7c30',
 'detector_sha256':'193bab7a04fca699a6c82e6abb5b81bdb28177f0abd4062552b04908dafb19f8',
 'recognizer_sha256':'9ef676d6ed3c88256a2d92c640c44f25b0c40947e111b14b8be8f594091563e6',
 'dictionary_sha256':'66170210bad538e83fff3c4a3867e547d6bf20b50d64b20347c4b913f3034ea1',
 'complete_engine_result':True,'model_label_used':False,'screen_text_is_untrusted':True,'grants_input_authority':False}
def require_child(receipt,binding,source,index,open_id,date_id,reading=None,reading_sha=None,boxes_sha=None):
    exact_fields(receipt,{'actor_kind':'tool_workflow','model_issued':False,'parent_model_run_id':binding['parent_model_run_id'],
        'model_receipt_sha256':binding['model_receipt_sha256'],'model_observed_image':False},'CLOSED_CALENDAR_ACTOR')
    child=receipt.get('tool_workflow');exact_fields(child,{'schema':'hepta.general-calendar-child.v1',
        'kind':'open_observed_calendar' if index==1 else 'select_observed_date',
        'source_observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
        'source_window_set_sha256':source['window_set_sha256'],'requested_date':binding['requested_date'],
        'ordinal':binding['first_history_step']+index-1,'local_step':index,'actor_kind':'local_calendar_tool','model_issued':False,
        'local_role':'literal_date_in_same_complete_form' if index==1 else 'strict_ocr_date_in_same_plain_week_row',
        'model_coordinates_used':False,'input_authority_from_serialized_record':False},'CLOSED_CHILD_FIELDS')
    grant_snapshot(child.get('grant'),binding,open_id,date_id)
    if index==2:exact_fields(child,{'reading':reading,'reading_sha256':reading_sha,'image_sha256':receipt['image_sha256'],
        'pixels_sha256':receipt['pixels_sha256'],'ocr_boxes_sha256':boxes_sha},'CHILD_ORIGINAL_OCR_READING')

def ownership_wire(value):
    """Canonical ASCII subset of actual WindowOwnership.encode(); data comparison only."""
    def utf(text):
        need(type(text) is str and text.isascii(),'WINDOW_WIRE_ASCII')
        raw=text.encode('ascii');need(0<len(raw)<=4096,'WINDOW_WIRE_TEXT_BOUND')
        return struct.pack('>H',len(raw))+raw
    try:
        raw=b''.join(utf(value[k]) for k in ('schema','generation','target_identity_sha256','proof_id','task_token_id'))
        raw+=struct.pack('>iiiii',*(value[k] for k in ('display_id','window_id','task_id','parent_task_id','user_id')))
        raw+=struct.pack('>qiqq',*(value[k] for k in ('user_serial','full_uid','observed_elapsed_ms','expires_elapsed_ms')))
    except (struct.error,OverflowError) as invalid:
        raise ValueError('FLIGHT_CALENDAR_PROOF_WINDOW_WIRE_INTEGER_BOUND') from invalid
    need(hashlib.sha256(raw).hexdigest()==value.get('proof_sha256'),'CANONICAL_WINDOW_EVIDENCE_SHA')
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')

def require_visual_rpc(data,base,binding,identity,receipt,fresh_visual,fresh_observation,panel_scope=None,rounded=False):
    need(type(rounded) is bool and (not rounded or panel_scope is not None),'ROUNDED_RPC_DOMAIN')
    aid=receipt['attempt_id'];source=receipt['visual_source']
    original_window_wire=ownership_wire(fresh_observation['window_after'])
    prep=require_record(data,base+'visual-prepare-rpc-'+aid+'.json')
    commit=require_record(data,base+'visual-click-rpc-'+aid+'.json')
    for row,phase in ((prep,'prepare'),(commit,'click')):
        exact_fields(row,{'schema':'hepta.general-app-visual-rpc.v1','phase':phase,'task_id':binding['task_id'],
            'generation':binding['generation'],'actual_root_peer_uid':0,'error':None,'replay_allowed':False},'ORIGINAL_ROOT_RPC')
        req=row.get('request');reply=row.get('response')
        exact_fields(req,{'version':8,'op':('general_app_calendar_rounded_panel_' if rounded else 'general_app_calendar_panel_' if panel_scope is not None else 'general_app_visual_')+phase,'generation':binding['generation'],'package':PACKAGE,
            'window_ownership_wire':original_window_wire,
            'target_sha256':binding['target_sha256'],'display_scope_sha256':identity['scope_sha256'],
            'window_id':receipt['window_id'],'task_id':binding['task_id_android'],'owner_task_id':binding['task_id'],
            'owner_sha256':binding['owner_sha256'],'model_run_id':binding['parent_model_run_id'],
            'observation_id':receipt['observation_id'],'graph_sha256':receipt['graph_sha256'],
            'window_set_sha256':receipt['window_set_sha256'],'attempt_id':aid,
            'image_sha256':source['image_sha256'],'pixels_sha256':source['pixels_sha256'],
            'width':source['width'],'height':source['height'],'rotation':source['rotation'],'x':receipt['x'],'y':receipt['y']},'SAME_VISUAL_RPC_REQUEST')
        expected_keys={'version','op','request_id','generation','deadline_elapsed_ms','package','target_sha256','display_scope_sha256',
            'window_id','task_id','owner_task_id','owner_sha256','model_run_id','observation_id','graph_sha256','window_set_sha256','attempt_id',
            'window_ownership_wire','image_sha256','pixels_sha256','width','height','rotation','x','y'}
        if phase=='click':expected_keys|={'preparation_id','fresh_observation_id','fresh_capture_started_elapsed_ms','fresh_capture_finished_elapsed_ms','fresh_image_sha256','fresh_pixels_sha256'}
        if panel_scope is not None:
            expected_keys|=PANEL_KEYS
            exact_fields(req,panel_scope,'PANEL_REQUEST_SCOPE')
            if phase=='click':
                expected_keys.add('fresh_calendar_panel_pixels_sha256')
                exact_fields(req,{'fresh_calendar_panel_pixels_sha256':fresh_visual['fresh_calendar_panel_pixels_sha256']},'PANEL_FRESH_COMMIT')
        need(set(req)==expected_keys,'CLOSED_V8_REQUEST_FIELDS')
        need(match(UUID,req.get('request_id')) and integer(req.get('deadline_elapsed_ms'))
            and 0<req['deadline_elapsed_ms']<=min(binding['local_tool_deadline_elapsed_ms'],fresh_observation['window_after']['expires_elapsed_ms']),'ROOT_RPC_ORIGINAL_DEADLINE')
        exact_fields(reply,{'ok':True,'state':'ACTIVE','display_id':binding['display_id'],
            'profile_target_wire':identity['target_wire'],'expires_elapsed_ms':identity['raw_journal']['expires_elapsed_ms'],
            'profile_current_identity_verified':True,'public_scope_admission_retired':False,'public_scope_closing':False},'ACTUAL_ROOT_REPLY_SCOPE')
        inp=reply.get('general_app_visual_input')
        exact_fields(inp,{'input_protocol_version':8,'task_id_android':binding['task_id_android']},'ACTUAL_VISUAL_PROTOCOL')
        for key in ('request_id','generation','attempt_id','owner_task_id','owner_sha256','model_run_id','observation_id',
                    'graph_sha256','window_set_sha256','target_sha256','display_scope_sha256','image_sha256','pixels_sha256',
                    'window_id','width','height','rotation','x','y'):
            need(inp.get(key)==req[key] and type(inp.get(key)) is type(req[key]),'ROOT_REPLY_BINDING_'+key)
        if panel_scope is not None:
            exact_fields(inp,panel_scope,'PANEL_REPLY_SCOPE')
            exact_fields(inp,{'pixel_freshness_scope':ROUNDED_SCOPE if rounded else PANEL_SCOPE,
                'operation':('general_app_calendar_rounded_panel_' if rounded else 'general_app_calendar_panel_')+phase},'PANEL_REPLY_FAMILY')
            if rounded:exact_fields(inp,{'calendar_rounded_shape_sha256':ROUNDED_SHAPE_SHA},'ROUNDED_FIXED_REPLY_SHAPE')
            else:need('calendar_rounded_shape_sha256' not in inp,'NO_ROUNDED_SHAPE_ON_V1_REPLY')
            if phase=='click':exact_fields(inp,{'schema':ROUNDED_INPUT if rounded else PANEL_INPUT,'fresh_calendar_panel_pixels_sha256':fresh_visual['fresh_calendar_panel_pixels_sha256']},'PANEL_COMMIT_REPLY')
    pre=prep['response']['general_app_visual_input'];actual=commit['response']['general_app_visual_input']
    prepared_owner=receipt.get('window_ownership')
    owned_interval=dict(fresh_observation,started_elapsed_ms=fresh_observation['finished_elapsed_ms'],
        finished_elapsed_ms=fresh_visual['capture_requested_elapsed_ms'])
    window_proof(prepared_owner,owned_interval,binding)
    exact_fields(prepared_owner,{'task_token_id':binding['task_token_id'],'parent_task_id':binding['parent_task_id']},'PREPARED_SAME_LIVE_LEAF')
    need(pre.get('window_ownership_wire')==ownership_wire(prepared_owner),'ACTUAL_PREPARED_WINDOW_WIRE')
    need(pre['input_deadline_elapsed_ms']<=prepared_owner['expires_elapsed_ms'],'PREPARED_OWNER_ORIGINAL_EXPIRY')
    exact_fields(pre,{'phase':'prepared_no_input','attempt_consumed':False,'phone_input':False,'deadline_extended':False,
        'preparation_id':fresh_visual['preparation_id'],'display_id':binding['display_id'],'target_uid':binding['target_uid'],
        'original_request_deadline_elapsed_ms':prep['request']['deadline_elapsed_ms']},'NO_INPUT_PREPARATION')
    need(match(UUID,pre.get('preparation_id')) and all(integer(pre.get(k)) for k in ('prepared_elapsed_ms','input_deadline_elapsed_ms'))
        and pre['prepared_elapsed_ms']<pre['input_deadline_elapsed_ms']<=min(pre['prepared_elapsed_ms']+1500,prep['request']['deadline_elapsed_ms']),
        'ORIGINAL_1500MS_PREPARATION')
    need(prep['request']['deadline_elapsed_ms']==commit['request']['deadline_elapsed_ms']
        and prep['request']['request_id']!=commit['request']['request_id'],'ONE_PREPARED_COMMIT')
    exact_fields(commit['request'],{'preparation_id':pre['preparation_id'],'fresh_observation_id':fresh_visual['fresh_observation_id'],
        'fresh_capture_started_elapsed_ms':fresh_visual['capture_requested_elapsed_ms'],
        'fresh_capture_finished_elapsed_ms':fresh_visual['finished_elapsed_ms'],
        'fresh_image_sha256':fresh_visual['fresh_image_sha256'],'fresh_pixels_sha256':fresh_visual['fresh_pixels_sha256']},'FRESH_IMAGE_COMMIT')
    exact_fields(actual,{'preparation_id':pre['preparation_id'],'fresh_observation_id':fresh_visual['fresh_observation_id'],
        'fresh_image_sha256':fresh_visual['fresh_image_sha256'],'fresh_pixels_sha256':fresh_visual['fresh_pixels_sha256'],
        'accepted':True,'replay_allowed':False,'physical_input':False},'ACTUAL_SINGLE_CLICK_RETURN')
    exact_fields(actual.get('touch_pair'),{k:True for k in ('down_attempted','down_returned','down_accepted','up_attempted','up_returned','up_accepted')},'COMPLETE_TOUCH_PAIR')
    need(same_json(commit['response'],receipt.get('root_visual_receipt')),'ORIGINAL_ROOT_RETURN_BYTES_JOIN')
    need(pre['prepared_elapsed_ms']<=fresh_visual['capture_requested_elapsed_ms']<=fresh_visual['callback_elapsed_ms']
        <=fresh_visual['finished_elapsed_ms']<pre['input_deadline_elapsed_ms']
        and receipt['final_input_read']['original_preparation_deadline_elapsed_ms']==pre['input_deadline_elapsed_ms'],'FRESH_CALLBACK_BEFORE_ORIGINAL_PREPARATION_END')
    if panel_scope is not None:
        exact_fields(actual,{'calendar_panel_pixels_equal':True,'source_pixels_full_image_equality':fresh_visual['full_image_pixels_equal'],
            'atomic_compare_and_dispatch':False,'attempt_consumed':True,'phase':'pair_returned_and_task_observed'},'PANEL_ACTUAL_INPUT_SCOPE')
        exact_fields(actual.get('channel_binding'),{'schema':'hepta.general-app-visual-channel-binding.v1','display_id':binding['display_id'],
            'target_uid':binding['target_uid'],'target_package':PACKAGE,'accessibility_window_id':receipt['window_id'],
            'task_id_android':binding['task_id_android'],'calendar_panel_top':panel_scope['calendar_panel_top'],
            'calendar_panel_bottom':source['height'],'calendar_panel_full_width':True,'complete_panel_visible_occlusion_checked':True,
            'point_inside_target_touchable_region':True,'complete_census':True,'omitted_windows':0,'cross_display_token_aliases':0,
            'atomic_compare_and_dispatch':False,'grants_dispatch':False},'PANEL_COMPLETE_NATIVE_CHANNEL')
        clock=('down_entered_elapsed_ms','down_returned_elapsed_ms','up_entered_elapsed_ms','up_returned_elapsed_ms')
        need(all(integer(actual.get(k)) for k in clock) and fresh_visual['finished_elapsed_ms']<=actual[clock[0]]
            <=actual[clock[1]]<=actual[clock[2]]<=actual[clock[3]]<=commit['request']['deadline_elapsed_ms']
            and actual[clock[2]]<pre['input_deadline_elapsed_ms'],'PANEL_INPUT_ORIGINAL_DEADLINE')
        require_panel_native_continuity_after_pair(actual,pre['input_deadline_elapsed_ms'])
    return pre

def calendar_open_projection(observation,spec):
    """Audit only. Real AX handle/Child custody is checked on the phone."""
    fields=require_form(observation,observation.get('flight_result',{}).get('form'),spec,False)
    byid,_=nodes_by(observation)
    for key in ('trip','cabin'):fields[key]=fact_node(observation['flight_result']['form'][key],byid,'description')
    date=fields['departure_date'];root=date['path'].rsplit('/',1)[0]
    scope=observation['flight_result']['form']['same_form_path']
    need(root!=scope and root.startswith(scope+'/'),'OPEN_COMPLETE_FORM_CONTAINER')
    for key in ('from','to','departure_date','adults','children','infants','trip','cabin','query_control'):
        need(fields[key]['path'].startswith(root+'/'),'OPEN_ALL_ROLES_IN_FORM')
    rows=observation['nodes'];need(type(rows) is list and 0<len(rows)<=512,'OPEN_COMPLETE_ROWS')
    selected={r['path']:r for r in rows if r['path']==root or r['path'].startswith(root+'/')}
    need(root in selected and len(selected)>1
        and len(selected)==sum(r['path']==root or r['path'].startswith(root+'/') for r in rows),'OPEN_UNIQUE_FORM_ROWS')
    return {'schema':'hepta.general-calendar-open-form.v1','form_root_node_id':selected[root]['id'],
        'form_root_path':root,'date_node_id':date['id'],'date_node_path':date['path'],
        'complete_form_node_count':len(selected),'complete_form_rows':[selected[k] for k in sorted(selected)],
        'projection_grants_input_authority':False}

OPEN_COMPLETE_FORM_COMPARISON = 'same_live_AX_subtree_and_path_bound_state'

def calendar_open_path_state(projection,complete):
    """Audit only: normalize capture-local references, never live AX identity."""
    keys={'schema','form_root_node_id','form_root_path','date_node_id','date_node_path',
          'complete_form_node_count','complete_form_rows','projection_grants_input_authority'}
    need(type(projection) is dict and set(projection)==keys,'OPEN_PATH_FORM_FIELDS')
    exact_fields(projection,{'schema':'hepta.general-calendar-open-form.v1',
        'projection_grants_input_authority':False},'OPEN_PATH_FORM_DOMAIN')
    root=projection['form_root_path'];date=projection['date_node_path'];rows=projection['complete_form_rows']
    need(type(root) is str and type(date) is str and date.startswith(root+'/')
        and type(rows) is list and type(projection['complete_form_node_count']) is int
        and 1<len(rows)<=512 and projection['complete_form_node_count']==len(rows),'OPEN_PATH_FORM_ROWS')
    need(type(complete) is list and 0<len(complete)<=512,'OPEN_PATH_COMPLETE_CAPTURE')
    ids={};paths={}
    for row in complete:
        need(type(row) is dict and type(row.get('id')) is str and row['id']
            and type(row.get('path')) is str and row['path']
            and row['id'] not in ids and row['path'] not in paths,'OPEN_PATH_UNIQUE_CAPTURE_ID_AND_PATH')
        ids[row['id']]=row['path'];paths[row['path']]=row
    selected=[paths[p] for p in sorted(paths) if p==root or p.startswith(root+'/')]
    need(same_json(rows,selected) and root in paths and date in paths
        and same_json(projection['form_root_node_id'],paths[root]['id'])
        and same_json(projection['date_node_id'],paths[date]['id'])
        and projection['form_root_node_id']!=projection['date_node_id'],'OPEN_PATH_RAW_PROJECTION')
    normalized=[]
    for row in rows:
        path=row['path'];parent_id=row.get('parent')
        need(type(parent_id) is str and parent_id in ids and path.rfind('/')>0
            and ids[parent_id]==path.rsplit('/',1)[0],'OPEN_PATH_EXACT_FORM_PARENT')
        normalized.append({**row,'id':path,'parent':ids[parent_id]})
    return {**projection,'complete_form_rows':normalized}


OPEN_RELATIVE_FORM_COMPARISON = 'same_live_AX_subtree_and_relative_form_state'

def calendar_open_relative_projection(projection,complete):
    """Extract actual ancestors from one complete captured inventory for audit."""
    need(type(complete) is list and 0<len(complete)<=512,'OPEN_RELATIVE_COMPLETE_CAPTURE')
    ids={};paths={}
    for row in complete:
        need(type(row) is dict and match(NODE,row.get('id')) and match(PATH,row.get('path'))
            and row['id'] not in ids and row['path'] not in paths,'OPEN_RELATIVE_UNIQUE_CAPTURE')
        ids[row['id']]=row;paths[row['path']]=row
    root=projection.get('form_root_path');selected=[paths[p] for p in sorted(paths)
        if type(root) is str and (p==root or p.startswith(root+'/'))]
    need(root in paths and same_json(selected,projection.get('complete_form_rows')),
        'OPEN_RELATIVE_ACTUAL_FORM_ROWS')
    child=paths[root];ancestors=[];seen=set()
    while child.get('parent'):
        parent_id=child['parent']
        need(type(parent_id) is str and parent_id in ids and parent_id not in seen,
            'OPEN_RELATIVE_ACTUAL_ANCESTOR_CHAIN')
        seen.add(parent_id);child=ids[parent_id];ancestors.append(child)
        need(len(ancestors)<=512,'OPEN_RELATIVE_ANCESTOR_BOUND')
    value={**projection,'form_ancestor_rows':ancestors,'form_ancestor_order':'parent_to_ax_root'}
    calendar_open_relative_state(value)
    return value

def calendar_open_relative_state(projection):
    """Data comparison only; no recovery of live AX identity or input authority.

    The new producer supplies the complete current form and real ancestors.
    No node from a previous graph fills a missing final parent. The phone
    separately proves live roles, subtree, ancestors, scope and original claim.
    """
    keys={'schema','form_root_node_id','form_root_path','date_node_id','date_node_path',
          'complete_form_node_count','complete_form_rows','projection_grants_input_authority',
          'form_ancestor_rows','form_ancestor_order'}
    need(type(projection) is dict and set(projection)==keys,'OPEN_RELATIVE_EXACT_FIELDS')
    exact_fields(projection,{'schema':'hepta.general-calendar-open-form.v1',
        'projection_grants_input_authority':False,'form_ancestor_order':'parent_to_ax_root'},
        'OPEN_RELATIVE_DOMAIN')
    root=projection['form_root_path'];date=projection['date_node_path']
    rows=projection['complete_form_rows'];ancestors=projection['form_ancestor_rows']
    need(match(PATH,root) and root!='0' and match(PATH,date) and date.rsplit('/',1)[0]==root,
        'OPEN_RELATIVE_DATE_ROLE_PATH')
    need(type(rows) is list and type(ancestors) is list and 1<len(rows)<=512
        and 0<len(ancestors)<=512 and len(rows)+len(ancestors)<=512
        and integer(projection['complete_form_node_count'])
        and projection['complete_form_node_count']==len(rows),'OPEN_RELATIVE_ROW_BOUNDS')
    ids={};paths={}
    for row in rows+ancestors:
        need(type(row) is dict and match(NODE,row.get('id')) and match(PATH,row.get('path'))
            and type(row.get('parent')) is str and integer(row.get('children'))
            and 0<=row['children']<=512 and row['id'] not in ids and row['path'] not in paths,
            'OPEN_RELATIVE_UNIQUE_CURRENT_ROWS')
        ids[row['id']]=row;paths[row['path']]=row
    need(root in paths and date in paths
        and same_json(projection['form_root_node_id'],paths[root]['id'])
        and same_json(projection['date_node_id'],paths[date]['id'])
        and projection['form_root_node_id']!=projection['date_node_id'],
        'OPEN_RELATIVE_EXACT_CURRENT_ROLES')
    need(all(r['path']==root or r['path'].startswith(root+'/') for r in rows)
        and [r['path'] for r in rows]==sorted(r['path'] for r in rows),
        'OPEN_RELATIVE_COMPLETE_FORM_ORDER')
    def parent_pair(child,parent):
        need(child['parent']==parent['id'] and '/' in child['path']
            and child['path'].rsplit('/',1)[0]==parent['path'],
            'OPEN_RELATIVE_EXACT_CURRENT_PARENT')
        index=child['path'].rsplit('/',1)[1]
        need(re.fullmatch(r'0|[1-9][0-9]{0,2}',index) is not None
            and int(index)<parent['children'],'OPEN_RELATIVE_CURRENT_CHILD_INDEX')
    child=paths[root]
    for parent in ancestors:
        need(not(parent['path']==root or parent['path'].startswith(root+'/')),
            'OPEN_RELATIVE_ANCESTOR_OUTSIDE_FORM')
        parent_pair(child,parent);child=parent
    need(child['path']=='0' and child['parent']=='','OPEN_RELATIVE_COMPLETE_TO_AX_ROOT')
    child_counts={}
    for row in rows:
        need(row['parent'] in ids,'OPEN_RELATIVE_NO_MISSING_PARENT')
        parent_pair(row,ids[row['parent']])
        child_counts[row['parent']]=child_counts.get(row['parent'],0)+1
    for row in rows:
        need(row['children']==child_counts.get(row['id'],0),'OPEN_RELATIVE_COMPLETE_SUBTREE')
    normalized=[]
    for row in rows:
        relative='.'+row['path'][len(root):]
        parent='..' if row['path']==root else '.'+ids[row['parent']]['path'][len(root):]
        normalized.append({**row,'id':relative,'parent':parent,'path':relative})
    normalized_ancestors=[]
    for row in ancestors:
        # Live continuity permits only ancestor child-count changes.
        normalized_ancestors.append({k:v for k,v in row.items()
            if k not in ('id','parent','path','children')})
    relative_date='.'+date[len(root):]
    return {'schema':projection['schema'],'form_root_node_id':'.','form_root_path':'.',
        'date_node_id':relative_date,'date_node_path':relative_date,
        'complete_form_node_count':len(rows),'complete_form_rows':normalized,
        'projection_grants_input_authority':False,'form_ancestor_rows':normalized_ancestors,
        'form_ancestor_order':'parent_to_ax_root'}

def verify_calendar_open_binding(receipt,source,fresh,binding,spec):
    for key in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256',
                'display_id','window_id','task_id_android','window_set_sha256'):
        need(key in source and key in fresh and same_json(source[key],fresh[key]),'OPEN_OBSERVATION_SCOPE_'+key)
    for key in ('schema','source','generation','target_identity_sha256','task_token_id','display_id',
                'window_id','task_id','parent_task_id','user_id','user_serial','full_uid',
                'serialized_token_is_authority','grants_action_authority'):
        need(key in source['window_after'] and key in fresh['window_after']
            and same_json(source['window_after'][key],fresh['window_after'][key]),'OPEN_WINDOW_SCOPE_'+key)
    original=calendar_open_projection(source,spec);current=calendar_open_projection(fresh,spec)
    proof=receipt.get('calendar_open_binding');need(type(proof) is dict,'OPEN_ORIGINAL_TYPED_FORM_BINDING')
    path_bound='complete_form_comparison' in proof
    relative_bound=proof.get('complete_form_comparison')==OPEN_RELATIVE_FORM_COMPARISON
    if relative_bound:
        original=calendar_open_relative_projection(original,source['nodes'])
        current=calendar_open_relative_projection(current,fresh['nodes'])
        normalized=calendar_open_relative_state(original)
        need(same_json(normalized,calendar_open_relative_state(current)),
            'OPEN_SOURCE_FRESH_COMPLETE_RELATIVE_FORM')
        expected=current
    elif path_bound:
        need(proof['complete_form_comparison']==OPEN_COMPLETE_FORM_COMPARISON,'OPEN_COMPLETE_FORM_COMPARISON_MODE')
        normalized=calendar_open_path_state(original,source['nodes'])
        need(same_json(normalized,calendar_open_path_state(current,fresh['nodes'])),'OPEN_SOURCE_FRESH_COMPLETE_PATH_FORM')
        expected=current
    else:
        # Historical producers keep their original exact raw-row contract.
        need(same_json(original,current),'OPEN_SOURCE_FRESH_COMPLETE_FORM')
        expected=original
    expected_proof={'schema':'hepta.general-calendar-open-binding.v1','grant_id':binding['grant_id'],
        'source_observation_id':source['observation_id'],'fresh_observation_id':fresh['observation_id'],
        'source_graph_sha256':source['graph_sha256'],'fresh_graph_sha256':fresh['graph_sha256'],
        'complete_form':expected,'source_and_fresh_complete_form_equal':True,
        'live_form_identity_and_subtree_verified':True,'ordinary_deny_preserved':True,
        'atomic_compare_and_dispatch':False,'serialized_record_grants_authority':False}
    if path_bound:expected_proof['complete_form_comparison']=(OPEN_RELATIVE_FORM_COMPARISON
        if relative_bound else OPEN_COMPLETE_FORM_COMPARISON)
    if relative_bound:need(set(proof)==set(expected_proof),'OPEN_RELATIVE_BINDING_EXACT_FIELDS')
    exact_fields(proof,expected_proof,'OPEN_ORIGINAL_TYPED_FORM_BINDING')
    last=receipt.get('final_input_read');need(type(last) is dict,'OPEN_FINAL_LIVE_COMPLETE_FORM')
    final_form=expected
    if relative_bound:
        final_form=last.get('calendar_open_form')
        need(same_json(normalized,calendar_open_relative_state(final_form)),
            'OPEN_FINAL_COMPLETE_RELATIVE_FORM')
    elif path_bound:
        final_form=last.get('calendar_open_form')
        need(type(final_form) is dict and type(final_form.get('complete_form_rows')) is list,'OPEN_FINAL_PATH_FORM')
        root=expected['form_root_path']
        # Historical mode keeps its exact recorded-parent contract.
        complete=[r for r in fresh['nodes'] if not (r['path']==root or r['path'].startswith(root+'/'))]
        complete+=final_form['complete_form_rows']
        need(same_json(normalized,calendar_open_path_state(final_form,complete)),'OPEN_FINAL_COMPLETE_PATH_FORM')
    exact_fields(last,{'calendar_open_form':final_form,'calendar_open_form_live_identity_verified':True,
        'prepared_node_id':expected['date_node_id'],
        'current_node_id':final_form['date_node_id'] if relative_bound else expected['date_node_id'],
        'current_node_path':final_form['date_node_path'] if relative_bound else expected['date_node_path'],
        'complete_graph_equality_required':False,
        'target_continuity':'same_live_ax_identity_and_subtree'},'OPEN_FINAL_LIVE_COMPLETE_FORM')
    return expected

OPENING_REPLAN_FIELDS={
    'schema','grant_id','task_id','generation','owner_sha256','parent_model_run_id',
    'source_observation_id','source_graph_sha256','source_window_set_sha256',
    'rejected_fresh_observation_id','rejected_graph_sha256','rejected_window_set_sha256',
    'replanned_observation_id','replanned_graph_sha256','replanned_window_set_sha256',
    'original_preparation_started_elapsed_ms','original_preparation_deadline_elapsed_ms','rejected_elapsed_ms',
    'replanned_started_elapsed_ms','replanned_finished_elapsed_ms','original_action_attempts','action_attempts_at_replan',
    'error','open_attempt_id','date_attempt_id','dispatch_claim_issued','input_attempted','input_replayed',
    'old_child_retired','read_only_reobservation_count','original_deadlines_extended','serialized_record_grants_authority'}
def opening_replan_link(binding):
    """Derive only three same-task original files; saved JSON is never authority."""
    value=binding.get('opening_replan')
    if value is None:return None
    need(type(value) is dict and set(value)==OPENING_REPLAN_FIELDS,'CLOSED_OPENING_REPLAN_FIELDS')
    expected={k:binding[k] for k in ('grant_id','task_id','generation','owner_sha256','parent_model_run_id')}
    expected.update(schema='hepta.general-calendar-preinput-replan.v1',
        source_observation_id=binding['initial_observation_id'],original_action_attempts=binding['initial_action_attempts'],
        action_attempts_at_replan=binding['initial_action_attempts'],error='GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION',
        open_attempt_id=None,date_attempt_id=None,dispatch_claim_issued=False,input_attempted=False,input_replayed=False,
        old_child_retired=True,read_only_reobservation_count=1,original_deadlines_extended=False,
        serialized_record_grants_authority=False)
    exact_fields(value,expected,'ONE_ORIGINAL_UNCLAIMED_OPENING_REPLAN')
    ids=[value[k] for k in ('source_observation_id','rejected_fresh_observation_id','replanned_observation_id')]
    need(all(exact_id(x) for x in ids) and len(set(ids))==3,'DISTINCT_REPLAN_OBSERVATIONS')
    need(all(digest(value[k]) for k in ('source_graph_sha256','source_window_set_sha256','rejected_graph_sha256',
        'rejected_window_set_sha256','replanned_graph_sha256','replanned_window_set_sha256')),'REPLAN_GRAPH_IDENTITIES')
    clocks=('original_preparation_started_elapsed_ms','original_preparation_deadline_elapsed_ms','rejected_elapsed_ms',
        'replanned_started_elapsed_ms','replanned_finished_elapsed_ms')
    need(all(integer(value[k]) and value[k]>=0 for k in clocks),'REPLAN_ORIGINAL_ELAPSED_CLOCKS')
    return value

def opening_source(data,base,binding,initial,spec):
    """Join actual failed/new captures and persisted pre-claim record, within old deadlines."""
    linked=opening_replan_link(binding)
    if linked is None:return initial
    path=base+'calendar-tool-'+binding['grant_id']+'-replan.json'
    actual=require_record(data,path)
    need(same_json(actual,linked),'ORIGINAL_REPLAN_RECORD_JOIN')
    rejected=observed_record(data,base,actual['rejected_fresh_observation_id'],binding)
    replanned=observed_record(data,base,actual['replanned_observation_id'],binding)
    for prefix,observed,idkey in (('source',initial,'source_observation_id'),
            ('rejected',rejected,'rejected_fresh_observation_id'),('replanned',replanned,'replanned_observation_id')):
        exact_fields(actual,{idkey:observed['observation_id'],prefix+'_graph_sha256':observed['graph_sha256'],
            prefix+'_window_set_sha256':observed['window_set_sha256']},'ORIGINAL_REPLAN_COMPLETE_FRAME_'+prefix)
    need(initial['window_id']!=rejected['window_id'] or initial['window_set_sha256']!=rejected['window_set_sha256'],
        'ACTUAL_PRECLAIM_WINDOW_DIFFERENCE')
    began=actual['original_preparation_started_elapsed_ms'];deadline=actual['original_preparation_deadline_elapsed_ms']
    need(initial['finished_elapsed_ms']<=began<=rejected['started_elapsed_ms']<=rejected['finished_elapsed_ms']
        <=actual['rejected_elapsed_ms']<=replanned['started_elapsed_ms']<=replanned['finished_elapsed_ms']<deadline,
        'FAILED_READ_THEN_ONE_FRESH_PLAN_ORDER')
    exact_fields(actual,{'replanned_started_elapsed_ms':replanned['started_elapsed_ms'],
        'replanned_finished_elapsed_ms':replanned['finished_elapsed_ms']},'ORIGINAL_REPLAN_CAPTURE_CLOCKS')
    need(deadline<=min(binding['local_tool_deadline_elapsed_ms'],binding['original_work_deadline_elapsed_ms'],
        began+16000,initial['started_elapsed_ms']+90000) and deadline-began>=1500,'ORIGINAL_REPLAN_PREPARATION_BOUND')
    old=require_form(initial,initial.get('flight_result',{}).get('form'),spec,False)
    new=require_form(replanned,replanned.get('flight_result',{}).get('form'),spec,False)
    need(all(old[k]['text']==new[k]['text'] for k in old),'SAME_LITERAL_FORM_REPLANNED')
    need(initial['window_id']==replanned['window_id'],'REPLAN_ORIGINAL_WINDOW_REQUIRED')
    for key in ('schema','source','generation','target_identity_sha256','task_token_id','display_id',
                'window_id','task_id','parent_task_id','user_id','user_serial','full_uid',
                'serialized_token_is_authority','grants_action_authority'):
        need(key in initial['window_after'] and key in replanned['window_after']
            and same_json(initial['window_after'][key],replanned['window_after'][key]),'REPLAN_ORIGINAL_WINDOW_SCOPE_'+key)
    need(same_json(calendar_open_projection(initial,spec),calendar_open_projection(replanned,spec)),
        'REPLAN_ORIGINAL_COMPLETE_FORM')
    # This one-use proof does not create/clear an attempt or authorize a saved node.
    # accepted_attempt below still demands a new source-bound claim, fresh full
    # form, current live AX identity, final read, and actual accepted return.
    return replanned



DATE_REPLAN_BASE=set('schema phase grant_id task_id generation owner_sha256 target_sha256 parent_model_run_id source_observation_id source_graph_sha256 source_window_set_sha256 rejected_fresh_observation_id rejected_graph_sha256 rejected_window_set_sha256 rejected_prepare_attempt_id pixel_rejection original_planning_started_elapsed_ms original_overall_deadline_elapsed_ms original_action_attempts action_attempts_at_rejection open_attempt_id date_attempt_id dispatch_claim_issued input_attempted input_replayed old_child_retired old_app_preparation_discarded old_broker_ticket_cancelled_or_renewed read_only_reobservation_count original_deadlines_extended serialized_record_grants_authority'.split())
DATE_REPLAN_COMPLETE=set('wait_started_elapsed_ms wait_finished_elapsed_ms replanned_observation_id replanned_graph_sha256 replanned_window_set_sha256 replanned_started_elapsed_ms replanned_finished_elapsed_ms replanned_image_sha256 replanned_pixels_sha256 replanned_reading_sha256'.split())
PIXEL_REJECTION_FIELDS=set('source_image_sha256 source_pixels_sha256 rejected_capture_id rejected_image_path rejected_image_sha256 rejected_pixels_sha256 capture_requested_elapsed_ms callback_elapsed_ms failed_elapsed_ms preparation_id prepared_elapsed_ms old_ticket_deadline_elapsed_ms old_rpc_deadline_elapsed_ms capture_drained full_image_pixels_equal'.split())

def date_replan_link(binding):
    v=binding.get('date_replan')
    if v is None:return None
    need(type(v) is dict and v.get('phase') in ('rejected_before_claim','reobserved_before_claim'),'DATE_REPLAN_PHASE')
    complete=v['phase']=='reobserved_before_claim'
    need(set(v)==DATE_REPLAN_BASE|(DATE_REPLAN_COMPLETE if complete else set()),'CLOSED_DATE_REPLAN_FIELDS')
    exact_fields(v,dict(schema='hepta.general-calendar-date-preinput-reobserve.v1',grant_id=binding['grant_id'],
        task_id=binding['task_id'],generation=binding['generation'],owner_sha256=binding['owner_sha256'],
        target_sha256=binding['target_sha256'],parent_model_run_id=binding['parent_model_run_id'],
        original_action_attempts=binding['initial_action_attempts'],action_attempts_at_rejection=binding['initial_action_attempts']+1,
        open_attempt_id=binding['open_attempt_id'],date_attempt_id=None,dispatch_claim_issued=False,input_attempted=False,
        input_replayed=False,old_child_retired=True,old_app_preparation_discarded=True,old_broker_ticket_cancelled_or_renewed=False,
        read_only_reobservation_count=1,original_deadlines_extended=False,serialized_record_grants_authority=False),'EXACT_DATE_REPLAN_SCOPE_AND_NO_INPUT')
    ids=('source_observation_id','rejected_fresh_observation_id')+(('replanned_observation_id',) if complete else ())
    need(all(exact_id(v.get(k)) for k in ids) and len({v[k] for k in ids})==len(ids),'DISTINCT_DATE_REPLAN_OBSERVATIONS')
    hs=('source_graph_sha256','source_window_set_sha256','rejected_graph_sha256','rejected_window_set_sha256')
    if complete:hs+=('replanned_graph_sha256','replanned_window_set_sha256','replanned_image_sha256','replanned_pixels_sha256','replanned_reading_sha256')
    need(all(digest(v.get(k)) for k in hs) and match(UUID,v.get('rejected_prepare_attempt_id'))
        and v['rejected_prepare_attempt_id'] not in (binding.get('open_attempt_id'),binding.get('date_attempt_id')),'DATE_REPLAN_IDENTITIES')
    p=v.get('pixel_rejection');rounded=type(p) is dict and p.get('pixel_freshness_scope')==ROUNDED_SCOPE
    panel_mode=type(p) is dict and p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE)
    need(type(p) is dict and set(p)==PIXEL_REJECTION_FIELDS|(PANEL_REJECTION_KEYS if panel_mode else set())
        |(ROUNDED_REJECTION_KEYS if rounded else set()),'CLOSED_PIXEL_REJECTION_FIELDS')
    if rounded:need(p.get('rounded_contour_verified') is True and type(p.get('calendar_rounded_scope')) is dict,'ROUNDED_REJECTED_SCOPE_PRESENT')
    if panel_mode:
        need(type(p.get('calendar_panel')) is dict and p['calendar_panel'].get('schema')=='hepta.general-calendar-complete-panel.v1'
            and p['calendar_panel'].get('requested_date')==binding['requested_date']
            and all(digest(p.get(k)) for k in ('source_calendar_panel_pixels_sha256','rejected_calendar_panel_pixels_sha256'))
            and p['source_calendar_panel_pixels_sha256']!=p['rejected_calendar_panel_pixels_sha256'],'ACTUAL_PANEL_REJECTION')
    exact_fields(p,{'capture_drained':True,'full_image_pixels_equal':False},'DRAINED_REAL_PIXEL_REJECTION')
    need(exact_id(p.get('rejected_capture_id')) and match(UUID,p.get('preparation_id'))
        and all(digest(p.get(k)) for k in ('source_image_sha256','source_pixels_sha256','rejected_image_sha256','rejected_pixels_sha256'))
        and p['source_pixels_sha256']!=p['rejected_pixels_sha256'] and p['source_image_sha256']!=p['rejected_image_sha256'],'DIFFERENT_COMPLETE_PIXELS')
    ks=('prepared_elapsed_ms','capture_requested_elapsed_ms','callback_elapsed_ms','failed_elapsed_ms','old_ticket_deadline_elapsed_ms','old_rpc_deadline_elapsed_ms')
    need(all(integer(p.get(k)) and p[k]>=0 for k in ks)
        and p['prepared_elapsed_ms']<=p['capture_requested_elapsed_ms']<=p['callback_elapsed_ms']<=p['failed_elapsed_ms']
        and p['callback_elapsed_ms']<p['old_ticket_deadline_elapsed_ms']<=min(p['prepared_elapsed_ms']+1500,p['old_rpc_deadline_elapsed_ms']),'ORIGINAL_REJECTED_TICKET_AND_CALLBACK')
    began=v.get('original_planning_started_elapsed_ms');end=v.get('original_overall_deadline_elapsed_ms')
    need(integer(began) and integer(end) and 0<=began<p['prepared_elapsed_ms']
        and p['old_ticket_deadline_elapsed_ms']<end<=min(began+90000,binding['local_tool_deadline_elapsed_ms'],binding['original_work_deadline_elapsed_ms'])
        and p['old_rpc_deadline_elapsed_ms']<=end and p['failed_elapsed_ms']<end,'ORIGINAL_DATE_OVERALL_DEADLINE')
    if complete:
        need(all(integer(v.get(k)) for k in ('wait_started_elapsed_ms','wait_finished_elapsed_ms','replanned_started_elapsed_ms','replanned_finished_elapsed_ms'))
            and p['failed_elapsed_ms']<=v['wait_started_elapsed_ms']<=v['wait_finished_elapsed_ms']
            and p['old_ticket_deadline_elapsed_ms']<=v['wait_finished_elapsed_ms']<=v['replanned_started_elapsed_ms']
            <=v['replanned_finished_elapsed_ms']<end,'REOBSERVATION_AFTER_EXPIRY_WITHIN_ORIGINAL_OVERALL')
    return v

def date_rejected_snapshot(v):
    return dict({k:x for k,x in v.items() if k in DATE_REPLAN_BASE},phase='rejected_before_claim')

def rejected_no_input_paths(binding,data=None):
    if binding.get("schema")==READ_GRANT_V3:
        return sequence_rejected_no_input_paths(binding,{} if data is None else data)
    r=date_replan_link(binding)
    if r is None:return []
    base='files/general-app-v1/'+binding['task_id']+'/';aid=r['rejected_prepare_attempt_id']
    return [base+'attempt-'+aid+'.'+k+'.json' for k in ('claim','result')]+[base+'visual-click-rpc-'+aid+'.json']

def decode_prepared_window(wire):
    need(type(wire) is str and 0<len(wire)<=8192 and match(r'[A-Za-z0-9_-]+',wire),'PREPARED_WINDOW_WIRE')
    try:raw=base64.urlsafe_b64decode(wire+'='*((-len(wire))%4))
    except Exception:need(False,'PREPARED_WINDOW_WIRE')
    pos=0;v={}
    for k in ('schema','generation','target_identity_sha256','proof_id','task_token_id'):
        need(pos+2<=len(raw),'PREPARED_WINDOW_WIRE');n=struct.unpack('>H',raw[pos:pos+2])[0];pos+=2
        need(0<n<=4096 and pos+n<=len(raw),'PREPARED_WINDOW_WIRE')
        try:v[k]=raw[pos:pos+n].decode('ascii')
        except UnicodeError:need(False,'PREPARED_WINDOW_WIRE')
        pos+=n
    need(len(raw)-pos==48,'PREPARED_WINDOW_WIRE_INTEGER_LENGTH')
    v.update(zip(('display_id','window_id','task_id','parent_task_id','user_id','user_serial','full_uid','observed_elapsed_ms','expires_elapsed_ms'),struct.unpack('>iiiiiqiqq',raw[pos:])))
    v.update(proof_sha256=hashlib.sha256(raw).hexdigest(),source='observed_accessibility_task_id_and_fresh_privileged_leaf',grants_action_authority=False,serialized_token_is_authority=False)
    need(ownership_wire(v)==wire,'PREPARED_CANONICAL_WINDOW_WIRE');return v

def require_rejected_prepare(data,base,binding,identity,replan,old,fresh,sequence_index=None):
    aid=replan['rejected_prepare_attempt_id'];p=replan['pixel_rejection'];source=old['source'];visual=old['visual']
    rpc=require_record(data,base+'visual-prepare-rpc-'+aid+'.json')
    exact_fields(rpc,dict(schema='hepta.general-app-visual-rpc.v1',phase='prepare',task_id=binding['task_id'],
        generation=binding['generation'],actual_root_peer_uid=0,error=None,replay_allowed=False),'REJECTED_ORIGINAL_ROOT_PREPARE')
    req=rpc.get('request');reply=rpc.get('response')
    expected=dict(version=8,op='general_app_visual_prepare',generation=binding['generation'],package=PACKAGE,
        window_ownership_wire=ownership_wire(fresh['window_after']),target_sha256=binding['target_sha256'],
        display_scope_sha256=identity['scope_sha256'],window_id=source['window_id'],task_id=binding['task_id_android'],
        owner_task_id=binding['task_id'],owner_sha256=binding['owner_sha256'],model_run_id=binding['parent_model_run_id'],
        observation_id=source['observation_id'],graph_sha256=source['graph_sha256'],window_set_sha256=source['window_set_sha256'],
        attempt_id=aid,image_sha256=visual['image_sha256'],pixels_sha256=visual['pixels_sha256'],
        width=visual['width'],height=visual['height'],rotation=visual['rotation'],x=old['x'],y=old['y'],deadline_elapsed_ms=p['old_rpc_deadline_elapsed_ms'])
    rounded=p.get('pixel_freshness_scope')==ROUNDED_SCOPE
    if p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE):
        source_path=base+'observation-'+source['observation_id']+'.json'
        panel=p['calendar_panel'];top=calendar_panel_record(panel,source,visual,binding,old['reading'],old['reading_sha'],sha(nested_wire(data,source_path,'nodes')))
        rejected_record=base+'calendar-tool-'+binding['grant_id']+'-date-rejected.json'
        if sequence_index is None:
            panel_wire=nested_wire(data,rejected_record,'pixel_rejection','calendar_panel')
        else:
            need(sequence_grant(binding),'EXPLICIT_SEQUENCE_PREPARE')
            panel_wire=sequence_rejection_wire(data,base+'calendar-tool-'+binding['grant_id']+'-date-read-sequence.json',
                sequence_index,'pixel_rejection','calendar_panel')
        expected.update(panel_fields(binding,panel,sha(panel_wire),p['source_calendar_panel_pixels_sha256']))
        expected['op']='general_app_calendar_rounded_panel_prepare' if rounded else 'general_app_calendar_panel_prepare'
        if rounded:rounded_scope_record(p['calendar_rounded_scope'],panel,source,visual,binding,old['reading'],old['reading_sha'],
            sha(nested_wire(data,source_path,'nodes')),old['ocr'],expected['calendar_panel_layout_sha256'])
    exact_fields(req,expected,'REJECTED_PREPARE_REQUEST')
    need(set(req)==set(expected)|{'request_id'} and match(UUID,req.get('request_id')),'CLOSED_REJECTED_V8_REQUEST')
    need(req['deadline_elapsed_ms']<=fresh['window_after']['expires_elapsed_ms'],'REJECTED_REQUEST_WINDOW_DEADLINE')
    exact_fields(reply,dict(ok=True,state='ACTIVE',display_id=binding['display_id'],profile_target_wire=identity['target_wire'],
        expires_elapsed_ms=identity['raw_journal']['expires_elapsed_ms'],profile_current_identity_verified=True,
        public_scope_admission_retired=False,public_scope_closing=False),'REJECTED_PREPARE_ROOT_SCOPE')
    pre=reply.get('general_app_visual_input')
    exact_fields(pre,dict(input_protocol_version=8,task_id_android=binding['task_id_android'],phase='prepared_no_input',
        attempt_consumed=False,phone_input=False,deadline_extended=False,preparation_id=p['preparation_id'],
        display_id=binding['display_id'],target_uid=binding['target_uid'],prepared_elapsed_ms=p['prepared_elapsed_ms'],
        input_deadline_elapsed_ms=p['old_ticket_deadline_elapsed_ms'],original_request_deadline_elapsed_ms=p['old_rpc_deadline_elapsed_ms']),'REJECTED_PREPARED_NO_INPUT')
    for k in ('request_id','generation','attempt_id','owner_task_id','owner_sha256','model_run_id','observation_id',
        'graph_sha256','window_set_sha256','target_sha256','display_scope_sha256','image_sha256','pixels_sha256','window_id','width','height','rotation','x','y'):
        need(pre.get(k)==req[k] and type(pre.get(k)) is type(req[k]),'REJECTED_ROOT_REPLY_BINDING_'+k)
    if p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE):
        exact_fields(pre,{k:expected[k] for k in PANEL_KEYS},'REJECTED_PANEL_REPLY_SCOPE')
        exact_fields(pre,{'pixel_freshness_scope':ROUNDED_SCOPE if rounded else PANEL_SCOPE,
            'operation':'general_app_calendar_rounded_panel_prepare' if rounded else 'general_app_calendar_panel_prepare'},'REJECTED_PANEL_REPLY_FAMILY')
        if rounded:exact_fields(pre,{'calendar_rounded_shape_sha256':ROUNDED_SHAPE_SHA},'REJECTED_ROUNDED_REPLY_SHAPE')
        else:need('calendar_rounded_shape_sha256' not in pre,'NO_ROUNDED_SHAPE_ON_REJECTED_V1')
    owned=decode_prepared_window(pre.get('window_ownership_wire'))
    window_proof(owned,dict(fresh,started_elapsed_ms=fresh['finished_elapsed_ms'],finished_elapsed_ms=p['capture_requested_elapsed_ms']),binding)
    exact_fields(owned,dict(task_token_id=binding['task_token_id'],parent_task_id=binding['parent_task_id']),'REJECTED_SAME_HELD_LEAF')
    need(p['old_ticket_deadline_elapsed_ms']<=owned['expires_elapsed_ms'],'REJECTED_PREPARED_WINDOW_EXPIRY')

def require_ocr_raw(data,path,binding,reading):
    raw=require_record(data,path);source=reading['source'];visual=reading['visual'];ocr=reading['ocr']
    exact_fields(raw,dict(schema='hepta.general-app-visual-ocr-raw.v1',task_id=binding['task_id'],generation=binding['generation'],
        owner_sha256=binding['owner_sha256'],authorization_sha256=binding['authorization_sha256'],target_sha256=binding['target_sha256'],
        observation_id=source['observation_id'],graph_sha256=source['graph_sha256'],window_set_sha256=source['window_set_sha256'],
        display_id=binding['display_id'],window_id=source['window_id'],image_sha256=visual['image_sha256'],
        width=visual['width'],height=visual['height'],source_visual=visual,revision=ocr['revision'],
        detector_sha256=ocr['detector_sha256'],recognizer_sha256=ocr['recognizer_sha256'],dictionary_sha256=ocr['dictionary_sha256'],
        started_elapsed_ms=ocr['started_elapsed_ms'],returned_elapsed_ms=ocr['returned_elapsed_ms'],ocr_elapsed_ms=ocr['ocr_elapsed_ms'],
        deadline_elapsed_ms=ocr['deadline_elapsed_ms'],all_rows_retained=True,raw_text_complete=True,structural_validation_completed=False,
        no_detection_rows_discarded=False,screen_text_is_untrusted=True,grants_input_authority=False),'SECOND_OCR_DISTINCT_ORIGINAL')
    rows=raw.get('rows');boxes=ocr.get('raw_boxes')
    need(type(rows) is list and type(boxes) is list and integer(raw.get('engine_rows')) and len(rows)==len(boxes)==raw.get('engine_rows')<=256,'SECOND_OCR_RAW_ROWS')
    projected=[]
    for i,row in enumerate(rows):
        exact_fields(row,dict(index=i,box_null=False,raw_text_complete=True,discarded=False),'SECOND_OCR_RAW_ROW')
        projected.append({k:row.get(k) for k in ('text','score','bounds_ltrb')})
    need(same_json(projected,boxes),'SECOND_OCR_RAW_EXACT_ENGINE_ROWS')

def verify_date_replan(data,base,prefix,binding,identity,replan,old,current):
    need(replan['phase']=='reobserved_before_claim','COMPLETED_DATE_REOBSERVATION')
    rejected=date_rejected_snapshot(replan)
    need(same_json(require_record(data,prefix+'date-rejected.json'),rejected)
        and same_json(require_record(data,prefix+'date-replan.json'),replan),'ORIGINAL_DATE_REPLAN_RECORDS')
    source=old['source'];visual=old['visual'];p=replan['pixel_rejection'];new=current['source']
    exact_fields(replan,dict(source_observation_id=source['observation_id'],source_graph_sha256=source['graph_sha256'],
        source_window_set_sha256=source['window_set_sha256'],original_planning_started_elapsed_ms=source['started_elapsed_ms'],
        replanned_observation_id=new['observation_id'],replanned_graph_sha256=new['graph_sha256'],
        replanned_window_set_sha256=new['window_set_sha256'],replanned_started_elapsed_ms=new['started_elapsed_ms'],
        replanned_finished_elapsed_ms=new['finished_elapsed_ms'],replanned_image_sha256=current['visual']['image_sha256'],
        replanned_pixels_sha256=current['visual']['pixels_sha256'],replanned_reading_sha256=current['reading_sha']),'COMPLETE_NEW_DATE_READING_JOIN')
    exact_fields(p,dict(source_image_sha256=visual['image_sha256'],source_pixels_sha256=visual['pixels_sha256']),'REJECTED_SOURCE_PIXELS')
    fresh=observed_record(data,base,replan['rejected_fresh_observation_id'],binding)
    need(fresh['window_id']==source['window_id']==new['window_id']
        and fresh['graph_sha256']==source['graph_sha256']==replan['rejected_graph_sha256']
        and fresh['window_set_sha256']==source['window_set_sha256']==replan['rejected_window_set_sha256']
        and old['ocr']['returned_elapsed_ms']<=fresh['started_elapsed_ms']<=fresh['finished_elapsed_ms']<=p['prepared_elapsed_ms'],'SAME_FULL_AX_BEFORE_REJECTED_PIXEL_READ')
    path=base+'visual-rejected-'+p['rejected_capture_id']+'.png'
    require_png(data,path,p['rejected_image_sha256'],visual['width'],visual['height'])
    need(type(p['rejected_image_path']) is str and p['rejected_image_path'].endswith('/'+path),'REJECTED_IMAGE_FIXED_PATH')
    require_rejected_prepare(data,base,binding,identity,replan,old,fresh)
    if p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE):
        verify_pixels=verify_rounded_pixels if p['pixel_freshness_scope']==ROUNDED_SCOPE else verify_panel_pixels
        verify_pixels(data,old['image']['path'],path,visual,p['rejected_image_sha256'],p['calendar_panel']['panel_ltrb'][1],
            p['source_pixels_sha256'],p['rejected_pixels_sha256'],p['source_calendar_panel_pixels_sha256'],p['rejected_calendar_panel_pixels_sha256'],False)
    require_ocr_raw(data,prefix+'ocr-raw.json',binding,old)
    require_ocr_raw(data,prefix+'ocr-reobserve-raw.json',binding,current)
    old_semantics=require_record(data,base+'visual-semantics-'+source['observation_id']+'.json')
    need(set(old_semantics)==set(old['ocr'])|{'point_ax_restrictions','point_action_policy'}
        and same_json({k:v for k,v in old_semantics.items() if k not in ('point_ax_restrictions','point_action_policy')},old['ocr'])
        and old_semantics.get('point_action_policy')=='ALLOW','REJECTED_ORIGINAL_POINT_POLICY')
    need(type(old_semantics.get('point_ax_restrictions')) is list
        and all(type(x) is dict and x.get('policy')=='ALLOW' and x.get('ordinary_policy') in ('ALLOW','CONFIRM')
            and type(x.get('closed_calendar_role_applied')) is bool for x in old_semantics['point_ax_restrictions']),'REJECTED_AX_POLICY')
    need(new['started_elapsed_ms']>=replan['wait_finished_elapsed_ms']
        and current['ocr']['returned_elapsed_ms']<replan['original_overall_deadline_elapsed_ms']
        and current['ocr']['deadline_elapsed_ms']<=replan['original_overall_deadline_elapsed_ms'],'REPLACEMENT_COMPLETE_READING_ORIGINAL_BUDGET')
    return replan



OCCLUSION_BASE_FIELDS=set(('schema phase grant_id task_id generation owner_sha256 target_sha256 parent_model_run_id '
    'source_observation_id source_graph_sha256 source_window_set_sha256 source_image_sha256 source_pixels_sha256 '
    'source_ocr_boxes_sha256 source_ocr_raw_name source_reading_refusal failed_elapsed_ms original_planning_started_elapsed_ms '
    'original_overall_deadline_elapsed_ms original_action_attempts action_attempts_at_rejection open_attempt_id date_attempt_id '
    'date_child_created dispatch_claim_issued input_attempted read_only_reobservation_count shares_original_date_reobserve_limit '
    'original_deadlines_extended missing_digits_inferred serialized_record_grants_authority').split())
OCCLUSION_COMPLETE_FIELDS=set(('wait_started_elapsed_ms wait_finished_elapsed_ms replanned_observation_id '
    'replanned_graph_sha256 replanned_window_set_sha256 replanned_started_elapsed_ms replanned_finished_elapsed_ms '
    'replanned_image_sha256 replanned_pixels_sha256 replanned_ocr_raw_name replanned_reading_sha256').split())

def occlusion_link(bundle,binding):
    """One producer-owned pre-Child rejection; serialized data never grants input."""
    if 'preinput_price_update_reobserve' not in bundle:return None
    v=bundle['preinput_price_update_reobserve']
    need(type(v) is dict and set(v)==OCCLUSION_BASE_FIELDS|OCCLUSION_COMPLETE_FIELDS,'CLOSED_CALENDAR_OCCLUSION_FIELDS')
    need(v['schema'] in ('hepta.general-calendar-prechild-occlusion-reobserve.v1',
        'hepta.general-calendar-prechild-toast-reobserve.v1'),'CALENDAR_PRECHILD_REOBSERVATION_SCHEMA')
    exact_fields(v,dict(schema=v['schema'],
        phase='reobserved_before_child',grant_id=binding['grant_id'],task_id=binding['task_id'],
        generation=binding['generation'],owner_sha256=binding['owner_sha256'],target_sha256=binding['target_sha256'],
        parent_model_run_id=binding['parent_model_run_id'],original_action_attempts=binding['initial_action_attempts'],
        action_attempts_at_rejection=binding['initial_action_attempts']+1,open_attempt_id=binding['open_attempt_id'],
        date_attempt_id=None,date_child_created=False,dispatch_claim_issued=False,input_attempted=False,
        read_only_reobservation_count=1,shares_original_date_reobserve_limit=True,original_deadlines_extended=False,
        missing_digits_inferred=False,serialized_record_grants_authority=False,
        source_ocr_raw_name='calendar-tool-'+binding['grant_id']+'-ocr-raw.json',
        replanned_ocr_raw_name='calendar-tool-'+binding['grant_id']+'-ocr-occlusion-reobserve-raw.json'),
        'CALENDAR_OCCLUSION_ORIGINAL_SCOPE_AND_NO_INPUT')
    need(binding.get('date_replan') is None,'CALENDAR_OCCLUSION_AND_PIXELS_SHARE_ONE_READ')
    need(exact_id(v['source_observation_id']) and exact_id(v['replanned_observation_id'])
        and v['source_observation_id']!=v['replanned_observation_id'],'CALENDAR_OCCLUSION_DISTINCT_FULL_READS')
    hs=('source_graph_sha256','source_window_set_sha256','source_image_sha256','source_pixels_sha256',
        'source_ocr_boxes_sha256','replanned_graph_sha256','replanned_window_set_sha256',
        'replanned_image_sha256','replanned_pixels_sha256','replanned_reading_sha256')
    need(all(digest(v[k]) for k in hs) and v['source_image_sha256']!=v['replanned_image_sha256'],
        'CALENDAR_OCCLUSION_NEW_UNMASKED_IMAGE')
    clocks=('failed_elapsed_ms','original_planning_started_elapsed_ms','original_overall_deadline_elapsed_ms',
        'wait_started_elapsed_ms','wait_finished_elapsed_ms','replanned_started_elapsed_ms','replanned_finished_elapsed_ms')
    need(all(integer(v[k]) and v[k]>=0 for k in clocks),'CALENDAR_OCCLUSION_ORIGINAL_CLOCKS')
    return v

def occlusion_rejected_snapshot(value):
    result={k:v for k,v in value.items() if k not in OCCLUSION_COMPLETE_FIELDS}
    result['phase']='rejected_before_child'
    return result

def occlusion_array_wires(raw):
    """Return original array item tokens, without re-encoding score or text."""
    decoder=json.JSONDecoder();p=0;out=[]
    def skip(i):
        while i<len(raw) and raw[i] in ' \t\r\n':i+=1
        return i
    p=skip(p);need(p<len(raw) and raw[p]=='[','CALENDAR_OCCLUSION_RAW_ARRAY');p=skip(p+1)
    while p<len(raw) and raw[p]!=']':
        begin=p;_,end=decoder.raw_decode(raw,p);out.append(raw[begin:end])
        need(len(out)<=256,'CALENDAR_OCCLUSION_RAW_ROW_BOUND');p=skip(end)
        if p<len(raw) and raw[p]==',':p=skip(p+1)
        else:need(p<len(raw) and raw[p]==']','CALENDAR_OCCLUSION_RAW_ARRAY_END');break
    need(p<len(raw) and raw[p]==']' and skip(p+1)==len(raw),'CALENDAR_OCCLUSION_RAW_ARRAY_TRAILER')
    return out

def occlusion_raw_projection(data,path):
    raw=require_record(data,path);need(data['files'][path]['bytes']<=524288,'CALENDAR_OCCLUSION_RAW_BYTES_BOUND')
    rows=raw.get('rows');width=raw.get('width');height=raw.get('height')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192
        and width*height<=24000000 and type(rows) is list and len(rows)<=256
        and integer(raw.get('engine_rows')) and raw['engine_rows']==len(rows),'CALENDAR_OCCLUSION_COMPLETE_RAW_ROWS')
    exact_fields(raw,dict(all_rows_retained=True,raw_text_complete=True,structural_validation_completed=False,
        no_detection_rows_discarded=False,screen_text_is_untrusted=True,grants_input_authority=False),
        'CALENDAR_OCCLUSION_RAW_DOMAIN')
    wires=occlusion_array_wires(nested_wire(data,path,'rows'))
    need(len(wires)==len(rows),'CALENDAR_OCCLUSION_RAW_TOKEN_COUNT')
    projected=[];tokens=[];text_bytes=0
    for index,(row,wire) in enumerate(zip(rows,wires)):
        need(type(row) is dict,'CALENDAR_OCCLUSION_RAW_ROW')
        text=row.get('text');score=row.get('score');bounds=row.get('bounds_ltrb')
        need(type(text) is str and '\0' not in text and len(text.encode('utf-16-le'))//2<=4096
            and type(score) in (int,float) and 0<=score<=1,'CALENDAR_OCCLUSION_RAW_TEXT_SCORE')
        need(type(bounds) is list and len(bounds)==4 and all(integer(x) for x in bounds)
            and 0<=bounds[0]<bounds[2]<=width and 0<=bounds[1]<bounds[3]<=height,
            'CALENDAR_OCCLUSION_RAW_BOUNDS')
        exact_fields(row,dict(index=index,box_null=False,raw_text_complete=True,discarded=False,
            text_utf16_length=len(text.encode('utf-16-le'))//2,text_present=True,text_nonempty=bool(text),
            text_length_in_bound=True,text_has_no_nul=True,score_finite=True,score_in_unit_interval=True,
            bounds_inside_original_image=True,original_box_gate_would_accept=bool(text)),
            'CALENDAR_OCCLUSION_ORIGINAL_ROW_METADATA')
        need(type(row.get('score_text')) is str and float(row['score_text'])==score
            and row.get('score_ieee754_hex')==(struct.pack('>d',float(nested_wire({'files':{'row':{'original_utf8':wire}}},'row','score'))).hex().lstrip('0') or '0'),
            'CALENDAR_OCCLUSION_ORIGINAL_SCORE_BITS')
        text_bytes+=len(text.encode('utf-8'));need(text_bytes<=32768,'CALENDAR_OCCLUSION_ORIGINAL_TEXT_BOUND')
        if text!='':
            projected.append({k:row[k] for k in ('text','score','bounds_ltrb')})
            item={'files':{'row':{'original_utf8':wire}}}
            tokens.append('{'+','.join('"'+k+'":'+nested_wire(item,'row',k)
                for k in ('text','score','bounds_ltrb'))+'}')
    return raw,projected,'['+','.join(tokens)+']'


def occlusion_calendar_grid(source,date,width,height):
    """Derive only AX facts, then run the unchanged complete calendar-grid gates."""
    byid,bypath=nodes_by(source);lst=unique_node(byid,resource=PREFIX+'calendar_list')
    requested=datetime.date.fromisoformat(date)
    headers=[n for n in byid.values() if n['resource']==PREFIX+'calendar_month_title_left_tv']
    candidates=[]
    for header in headers:
        if month_of(header)!=requested.replace(day=1):continue
        layout=byid.get(header['parent']);need(type(layout) is dict,'CALENDAR_OCCLUSION_TITLE_PARENT')
        region=[lst['bounds'][0],layout['bounds'][3],lst['bounds'][2],lst['bounds'][3]]
        for other in headers:
            if month_of(other)>requested.replace(day=1):
                parent_node=byid.get(other['parent']);need(type(parent_node) is dict,'CALENDAR_OCCLUSION_LATER_TITLE_PARENT')
                region[3]=min(region[3],parent_node['bounds'][1])
        rows=[n for n in byid.values() if parent(n['path'])==lst['path']
            and n['bounds'][2]>n['bounds'][0] and n['bounds'][3]>n['bounds'][1] and contains(region,n['bounds'])]
        rows.sort(key=lambda n:n['bounds'][1])
        facts=dict(observed_month_title=literal_fact(header,'text'),month_region=region,
            actual_week_rows=[literal_fact(n,'text') for n in rows])
        try:verified_region,verified_rows=calendar_grid(source,facts,requested,width,height)
        except ValueError:continue
        candidates.append((verified_region,verified_rows,facts['actual_week_rows']))
    need(len(candidates)==1,'CALENDAR_OCCLUSION_ONE_COMPLETE_ORIGINAL_MONTH')
    return candidates[0]


def verify_price_update_toast_refusal(source,boxes,refusal,date,width,height):
    """A fixed transient status may consume the existing read budget, never input."""
    occlusion_calendar_grid(source,date,width,height)
    byid,_=nodes_by(source);lst=unique_node(byid,resource=PREFIX+'calendar_list')
    need(integer(width) and integer(height) and 0<width<=8192 and 0<height<=8192
        and width*height<=24000000 and type(boxes) is list and len(boxes)<=256,
        'CALENDAR_TOAST_COMPLETE_OCR_BOUNDS')
    matches=[];total=0
    for index,box in enumerate(boxes):
        need(type(box) is dict and set(box)=={'text','score','bounds_ltrb'},'CALENDAR_TOAST_ORIGINAL_BOX')
        text=box['text'];score=box['score'];b=box['bounds_ltrb']
        need(type(text) is str and text!='' and '\0' not in text and len(text.encode('utf-16-le'))//2<=4096
            and type(score) in (int,float) and 0<=score<=1
            and type(b) is list and len(b)==4 and all(integer(x) for x in b)
            and 0<=b[0]<b[2]<=width and 0<=b[1]<b[3]<=height,'CALENDAR_TOAST_ORIGINAL_TEXT_SCORE_BOUNDS')
        total+=len(text.encode('utf-8'));need(total<=32768,'CALENDAR_TOAST_ORIGINAL_TEXT_BOUND')
        if text=='价格已根据您的筛选条件更新':matches.append((index,box))
    need(len(matches)==1,'CALENDAR_TOAST_ONE_FIXED_STATUS')
    index,toast=matches[0]
    need(toast['score']>=0.95 and contains([0,0,width,height],lst['bounds'])
        and contains(lst['bounds'],toast['bounds_ltrb']),'CALENDAR_TOAST_IN_ACTUAL_LIST')
    expected=dict(schema='hepta.general-calendar-price-update-toast-present.v1',requested_date=date,
        actual_calendar_list=literal_fact(lst,'text'),width=width,height=height,
        original_toast_reading_index=index,original_toast_reading=toast,toast_confidence_floor=0.95,
        missing_target_digits_required=False,missing_digits_inferred=False,reading_accepted=False,
        target_point_created=False,screen_text_is_untrusted=True,may_only_request_complete_reobservation=True,
        grants_input_authority=False)
    need(type(refusal) is dict and set(refusal)==set(expected) and same_json(refusal,expected),
        'CALENDAR_TOAST_EXACT_ORIGINAL_REFUSAL')

def verify_occlusion_refusal(source,boxes,refusal,date,width,height):
    region,rows,row_facts=occlusion_calendar_grid(source,date,width,height)
    requested=datetime.date.fromisoformat(date);days=[0]*(len(rows)*7);indices=[-1]*len(days)
    seen=set();target=-1
    for i,box in enumerate(boxes):
        b=box['bounds_ltrb']
        if not intersects(region,b):continue
        found=[]
        for r,row in enumerate(rows):
            if not contains(row,b):continue
            w=row[2]-row[0]
            for c in range(7):
                if (b[0]-row[0])*7>=c*w and (b[2]-row[0])*7<=(c+1)*w:found.append(r*7+c)
        need(len(found)<=1,'CALENDAR_OCCLUSION_UNAMBIGUOUS_ORIGINAL_CELL')
        if match(r'[1-9]|[12][0-9]|3[01]',box['text']):
            day=int(box['text']);slot=found[0] if found else -1
            need(slot>=0 and days[slot]==0 and day not in seen
                and day<=calendar.monthrange(requested.year,requested.month)[1],'CALENDAR_OCCLUSION_UNIQUE_LITERAL_DAY')
            seen.add(day);days[slot]=day;indices[slot]=i
            if day==requested.day:target=slot
    need(target>=0,'CALENDAR_OCCLUSION_REQUESTED_DIGIT_NOT_INFERRED')
    prior_day=0;prior_slot=-1
    for slot,day in enumerate(days):
        if day:
            need(day>prior_day and (prior_slot<0 or day-prior_day==slot-prior_slot),
                'CALENDAR_OCCLUSION_ORIGINAL_LITERAL_SPACING')
            prior_day,prior_slot=day,slot
    row_index=target//7;row=rows[row_index];literal=days[row_index*7:row_index*7+7]
    missing=[c for c in range(7) if literal[c]<=0 or indices[row_index*7+c]<0]
    present=[boxes[indices[row_index*7+c]] for c in range(7) if c not in missing]
    need(len(missing)>=2 and len(present)>=2,'CALENDAR_OCCLUSION_ACTUAL_PARTIAL_ROW')
    band_top=max(v['bounds_ltrb'][1] for v in present);band_bottom=min(v['bounds_ltrb'][3] for v in present)
    matches=[(i,v) for i,v in enumerate(boxes) if v['text']=='价格已根据您的筛选条件更新'
        and intersects(row,v['bounds_ltrb'])]
    need(band_top<band_bottom and len(matches)==1,'CALENDAR_OCCLUSION_ONE_EXACT_STATUS')
    index,toast=matches[0];b=toast['bounds_ltrb'];w=row[2]-row[0]
    need(toast['score']>=0.95 and contains(row,b) and 2*(b[3]-b[1])<=row[3]-row[1]
        and 7*(b[2]-b[0])>=2*w and b[3]>band_top and b[1]<band_bottom,
        'CALENDAR_OCCLUSION_EXACT_STATUS_GEOMETRY')
    for c in missing:
        cell=[row[0]+c*w//7,row[1],row[0]+((c+1)*w+6)//7,row[3]]
        need(intersects(cell,b),'CALENDAR_OCCLUSION_ALL_MISSING_CELLS_CROSSED')
    expected=dict(schema='hepta.general-calendar-price-update-occlusion.v1',requested_date=date,
        target_row=row_index,actual_week_row=row_facts[row_index],actual_literal_days_in_row=literal,
        missing_columns=missing,original_toast_reading_index=index,original_toast_reading=toast,
        toast_confidence_floor=0.95,missing_digits_inferred=False,reading_accepted=False,target_point_created=False,
        screen_text_is_untrusted=True,may_only_request_complete_reobservation=True,grants_input_authority=False)
    need(type(refusal) is dict and set(refusal)==set(expected) and same_json(refusal,expected),
        'CALENDAR_OCCLUSION_EXACT_ORIGINAL_REFUSAL')


def verify_occlusion_replan(data,base,prefix,binding,link,current,start,opening,opened,spec):
    need(same_json(require_record(data,prefix+'occlusion-rejected.json'),occlusion_rejected_snapshot(link))
        and same_json(require_record(data,prefix+'occlusion-replan.json'),link),
        'CALENDAR_OCCLUSION_BOTH_ORIGINAL_PHASES')
    raw,boxes,boxes_wire=occlusion_raw_projection(data,prefix+'ocr-raw.json')
    source=observed_record(data,base,link['source_observation_id'],binding);visual=raw.get('source_visual')
    need(type(visual) is dict,'CALENDAR_OCCLUSION_ORIGINAL_VISUAL')
    exact_fields(raw,dict(schema='hepta.general-app-visual-ocr-raw.v1',task_id=binding['task_id'],
        generation=binding['generation'],owner_sha256=binding['owner_sha256'],authorization_sha256=binding['authorization_sha256'],
        target_sha256=binding['target_sha256'],observation_id=source['observation_id'],graph_sha256=source['graph_sha256'],
        window_set_sha256=source['window_set_sha256'],display_id=binding['display_id'],window_id=source['window_id'],
        image_sha256=visual.get('image_sha256'),width=visual.get('width'),height=visual.get('height'),
        **{k:OCR_EXPECTED[k] for k in ('revision','detector_sha256','recognizer_sha256','dictionary_sha256')}),
        'CALENDAR_OCCLUSION_ORIGINAL_RAW_SCOPE')
    exact_fields(visual,dict(schema='hepta.general-app-owned-visual-input.v1',task_id=binding['task_id'],
        generation=binding['generation'],owner_sha256=binding['owner_sha256'],target_sha256=binding['target_sha256'],
        observation_id=source['observation_id'],display_id=binding['display_id'],window_id=source['window_id'],
        task_id_android=binding['task_id_android'],graph_sha256=source['graph_sha256'],
        window_set_sha256=source['window_set_sha256'],full_display_image=True,cropped=False,resized=False,
        complete_graph_rechecked_after_png=True,window_owner_rechecked_after_png=True,capture_callback_drained=True,
        physical_display_input=False,grants_coordinate_authority=False,business_completion_verified=False,
        capture_api='AccessibilityService.takeScreenshot(owned_display_id)',system_timestamp_used_as_elapsed_freshness=False,
        image_purpose='local_calendar_ocr_only',image_sent_to_model=False,calendar_read_grant_id=binding['grant_id']),
        'CALENDAR_OCCLUSION_ORIGINAL_FULL_IMAGE')
    grant_snapshot(visual.get('calendar_read_grant'),binding,binding['open_attempt_id'],None)
    need(integer(visual.get('rotation')) and visual['rotation'] in range(4) and digest(visual.get('pixels_sha256')),
        'CALENDAR_OCCLUSION_ORIGINAL_PIXEL_SEAL')
    image_path=base+'observation-'+source['observation_id']+'.png'
    image=require_png(data,image_path,visual.get('image_sha256'),visual.get('width'),visual.get('height'))
    need(visual.get('image_bytes')==image['bytes'] and type(visual.get('image_path')) is str
        and visual['image_path'].endswith('/'+image_path),'CALENDAR_OCCLUSION_ORIGINAL_IMAGE_PATH')
    times=('capture_requested_elapsed_ms','callback_elapsed_ms','persisted_elapsed_ms')
    need(all(integer(visual.get(k)) for k in times)
        and all(integer(raw.get(k)) for k in ('started_elapsed_ms','returned_elapsed_ms','deadline_elapsed_ms','ocr_elapsed_ms')),
        'CALENDAR_OCCLUSION_CAPTURE_OCR_CLOCKS')
    need(source['started_elapsed_ms']>=opened['finished_elapsed_ms']
        and source['observation_id'] not in {start['observation_id'],opening['observation_id']}
        and source['finished_elapsed_ms']<=visual['capture_requested_elapsed_ms']<=visual['callback_elapsed_ms']
        <=visual['persisted_elapsed_ms']<=raw['started_elapsed_ms']<=raw['returned_elapsed_ms']<raw['deadline_elapsed_ms']
        <=binding['local_tool_deadline_elapsed_ms'] and raw['deadline_elapsed_ms']<=raw['started_elapsed_ms']+10000
        and 0<=raw['ocr_elapsed_ms']<=raw['returned_elapsed_ms']-raw['started_elapsed_ms'],
        'CALENDAR_OCCLUSION_ORIGINAL_CAPTURE_OCR_ORDER')
    new=current['source'];end=link['original_overall_deadline_elapsed_ms'];failed=link['failed_elapsed_ms']
    exact_fields(link,dict(source_graph_sha256=source['graph_sha256'],source_window_set_sha256=source['window_set_sha256'],
        source_image_sha256=visual['image_sha256'],source_pixels_sha256=visual['pixels_sha256'],
        source_ocr_boxes_sha256=sha(boxes_wire),original_planning_started_elapsed_ms=source['started_elapsed_ms'],
        replanned_observation_id=new['observation_id'],replanned_graph_sha256=new['graph_sha256'],
        replanned_window_set_sha256=new['window_set_sha256'],replanned_started_elapsed_ms=new['started_elapsed_ms'],
        replanned_finished_elapsed_ms=new['finished_elapsed_ms'],replanned_image_sha256=current['visual']['image_sha256'],
        replanned_pixels_sha256=current['visual']['pixels_sha256'],replanned_reading_sha256=current['reading_sha']),
        'CALENDAR_OCCLUSION_COMPLETE_TWO_READ_JOIN')
    need(source['window_id']==new['window_id'] and visual['width']==current['visual']['width']
        and visual['height']==current['visual']['height'],'CALENDAR_OCCLUSION_SAME_OWNED_WINDOW_GEOMETRY')
    need(raw['returned_elapsed_ms']<=failed<=link['wait_started_elapsed_ms']
        and link['wait_finished_elapsed_ms']>=link['wait_started_elapsed_ms']+250
        and link['wait_finished_elapsed_ms']<=new['started_elapsed_ms']<=new['finished_elapsed_ms']<end
        and end-failed>=1750 and end-new['started_elapsed_ms']>=1500
        and end==min(failed+26000,source['started_elapsed_ms']+90000,binding['local_tool_deadline_elapsed_ms'],
            binding['original_work_deadline_elapsed_ms'])
        and current['ocr']['returned_elapsed_ms']<end and current['ocr']['deadline_elapsed_ms']<=end,
        'CALENDAR_OCCLUSION_ORIGINAL_SHARED_DEADLINE')
    if link['schema']=='hepta.general-calendar-prechild-toast-reobserve.v1':
        verify_price_update_toast_refusal(source,boxes,link['source_reading_refusal'],spec['departure_date'],visual['width'],visual['height'])
    else:
        verify_occlusion_refusal(source,boxes,link['source_reading_refusal'],spec['departure_date'],visual['width'],visual['height'])
    require_ocr_raw(data,prefix+'ocr-occlusion-reobserve-raw.json',binding,current)
    _,new_boxes,new_wire=occlusion_raw_projection(data,prefix+'ocr-occlusion-reobserve-raw.json')
    need(same_json(new_boxes,current['ocr']['boxes']) and sha(new_wire)==current['boxes_sha'],
        'CALENDAR_OCCLUSION_NEW_ORIGINAL_OCR_PROJECTION')
    if link['schema']=='hepta.general-calendar-prechild-toast-reobserve.v1':
        need(not any(v['text']=='价格已根据您的筛选条件更新' for v in new_boxes),
            'CALENDAR_TOAST_STILL_PRESENT_AFTER_ONE_READ')
    return link


def calendar_reading_bundle(data,base,prefix,binding,spec,start,opening,opened,name,bundle_replan=None,source_replan=None):
    open_id=binding['open_attempt_id']
    bundle=require_record(data,prefix+name+'.json');grant_snapshot(bundle.get('grant'),binding,open_id,None,bundle_replan)
    exact_fields(bundle,{'input_authority_granted':False,'historical_fixture_used':False},'ACTUAL_READING_DOMAIN')
    source=bundle.get('source');reading=bundle.get('reading');visual=bundle.get('visual');ocr=bundle.get('ocr')
    need(type(source) is dict and type(reading) is dict and type(visual) is dict and type(ocr) is dict,'FULL_ORIGINAL_READING')
    source_saved=observed_record(data,base,source.get('observation_id'),binding)
    extras={'local_calendar_image_captured','calendar_visual_input','calendar_read_grant','calendar_image_sent_to_model'}
    need(set(source)==set(source_saved)|extras and same_json({k:v for k,v in source.items() if k not in extras},source_saved),'CALENDAR_SOURCE_ORIGINAL_BEFORE_IMAGE')
    exact_fields(source,{'local_calendar_image_captured':True,'calendar_image_sent_to_model':False,
        'image_captured':False,'calendar_visual_input':visual},'LOCAL_IMAGE_NOT_MODEL_INPUT')
    grant_snapshot(source['calendar_read_grant'],binding,open_id,None,source_replan)
    need(source['started_elapsed_ms']>=opened['finished_elapsed_ms'] and source['observation_id'] not in {start['observation_id'],opening['observation_id']},'FRESH_CALENDAR_AFTER_OPEN')
    exact_fields(visual,{'schema':'hepta.general-app-owned-visual-input.v1','task_id':binding['task_id'],
        'generation':binding['generation'],'owner_sha256':binding['owner_sha256'],'target_sha256':binding['target_sha256'],
        'observation_id':source['observation_id'],'display_id':binding['display_id'],'window_id':source['window_id'],
        'task_id_android':binding['task_id_android'],'graph_sha256':source['graph_sha256'],
        'window_set_sha256':source['window_set_sha256'],'full_display_image':True,'cropped':False,'resized':False,
        'complete_graph_rechecked_after_png':True,'window_owner_rechecked_after_png':True,'capture_callback_drained':True,
        'physical_display_input':False,'grants_coordinate_authority':False,'business_completion_verified':False,
        'capture_api':'AccessibilityService.takeScreenshot(owned_display_id)','system_timestamp_used_as_elapsed_freshness':False,
        'image_purpose':'local_calendar_ocr_only','image_sent_to_model':False,'calendar_read_grant_id':binding['grant_id']},'REAL_OWNED_SOURCE_IMAGE')
    grant_snapshot(visual.get('calendar_read_grant'),binding,open_id,None,source_replan)
    need(integer(visual.get('rotation')) and visual['rotation'] in range(4) and digest(visual.get('pixels_sha256')),'SOURCE_PIXEL_SEAL')
    image_path=base+'observation-'+source['observation_id']+'.png'
    image=require_png(data,image_path,visual['image_sha256'],visual['width'],visual['height'])
    need(visual.get('image_bytes')==image['bytes'] and visual.get('image_path','').endswith('/'+image_path),'SOURCE_IMAGE_FIXED_PATH')
    exact_fields(ocr,dict(OCR_EXPECTED,observation_id=source['observation_id'],image_sha256=visual['image_sha256'],width=visual['width'],height=visual['height']),'PHONE_OCR_PROVIDER')
    time_fields=('capture_requested_elapsed_ms','callback_elapsed_ms','persisted_elapsed_ms')
    need(all(integer(visual.get(k)) for k in time_fields) and all(integer(ocr.get(k)) for k in ('started_elapsed_ms','returned_elapsed_ms','deadline_elapsed_ms','ocr_elapsed_ms')),'OCR_CLOCKS')
    need(source['finished_elapsed_ms']<=visual['capture_requested_elapsed_ms']<=visual['callback_elapsed_ms']<=visual['persisted_elapsed_ms']
        <=ocr['started_elapsed_ms']<=ocr['returned_elapsed_ms']<ocr['deadline_elapsed_ms']<=binding['local_tool_deadline_elapsed_ms']
        and 0<=ocr['ocr_elapsed_ms']<=ocr['returned_elapsed_ms']-ocr['started_elapsed_ms']
        and ocr['deadline_elapsed_ms']<=ocr['started_elapsed_ms']+10000,'PHONE_CAPTURE_OCR_TIME')
    x,y=verify_geometry(source,ocr,reading,spec['departure_date'])
    reading_sha=sha(nested_wire(data,prefix+name+'.json','reading'));boxes_sha=sha(nested_wire(data,prefix+name+'.json','ocr','boxes'))
    return dict(bundle=bundle,source=source,reading=reading,visual=visual,ocr=ocr,x=x,y=y,reading_sha=reading_sha,boxes_sha=boxes_sha,image=image)

def calendar_chain(data,state,identity,binding,terminal,spec):
    base='files/general-app-v1/'+binding['task_id']+'/';prefix=base+'calendar-tool-'+binding['grant_id']+'-'
    readback=require_record(data,prefix+'terminal.json')
    need(same_json(readback,terminal.get('calendar_date_tool')),'ORIGINAL_CALENDAR_TERMINAL')
    exact_fields(readback,{'schema':'hepta.general-calendar-date-readback.v1','date':spec['departure_date'],
        'from':spec['from'],'to':spec['to'],'date_selected_and_read_back':True,
        'year_source':'actual_calendar_header_bound_to_selected_literal_day_and_returned_form',
        'query_submitted':False,'flight_search_completed':False,'business_goal_verified':False,
        'existing_flight_progress_year_proof_updated':True,'model_observed_image':False,
        'physical_input_count':0,'serialized_record_grants_authority':False},'PARTIAL_DATE_RESULT_ONLY')
    open_id=binding['open_attempt_id'];date_id=binding['date_attempt_id']
    need(match(UUID,open_id) and match(UUID,date_id) and open_id!=date_id,'DISTINCT_REAL_CALENDAR_ATTEMPTS')
    exact_fields(readback,{'actual_open_attempt_id':open_id,'actual_date_attempt_id':date_id},'TERMINAL_ATTEMPT_LINKS')
    grant_snapshot(readback.get('grant'),binding,open_id,date_id)
    start=observed_record(data,base,binding['initial_observation_id'],binding)
    opening=opening_source(data,base,binding,start,spec)
    start_form=opening.get('flight_result',{}).get('form');original_form=require_form(opening,start_form,spec,False)
    open_claim,opened,open_fresh=accepted_attempt(data,base,binding,open_id,readback['actual_open_receipt_sha256'],opening,binding['parent_model_run_id'],False,True,calendar_spec=spec)
    require_child(opened,binding,opening,1,open_id,None)
    if binding.get('opening_replan') is not None:
        original_deadline=binding['opening_replan']['original_preparation_deadline_elapsed_ms']
        need(opened['final_input_read']['original_preparation_deadline_elapsed_ms']<=original_deadline
            and opened['finished_elapsed_ms']<original_deadline,'REPLACEMENT_OPEN_WITHIN_ORIGINAL_PREPARATION')
    if opened.get('calendar_open_binding',{}).get('complete_form_comparison')==OPEN_RELATIVE_FORM_COMPARISON:
        # accepted_attempt already checked the original immutable claim and the
        # full typed proof; rejoin all three captures before the control gate.
        prepared_form=verify_calendar_open_binding(opened,opening,open_fresh,binding,spec)
        need('input_route' not in opened and opened.get('target_continuity')=='same_live_ax_identity_and_subtree'
            and opened.get('proposed_node_id')==original_form['departure_date']['id']
            and opened.get('node_id')==prepared_form['date_node_id']
            and opened.get('node_path')==prepared_form['date_node_path'],'REAL_CALENDAR_OPEN_CONTROL')
    else:
        need('input_route' not in opened and opened.get('target_continuity')=='same_live_ax_identity_and_subtree'
            and opened.get('node_id')==original_form['departure_date']['id'] and opened.get('proposed_node_id')==original_form['departure_date']['id']
            and opened.get('node_path')==original_form['departure_date']['path'],'REAL_CALENDAR_OPEN_CONTROL')
    need(same_json(opened.get('window_ownership'),open_fresh['window_after']),'OPEN_OWNED_WINDOW')
    verify_calendar_open_binding(opened,opening,open_fresh,binding,spec)
    replan=date_replan_link(binding)
    if replan is None:
        selected_bundle=calendar_reading_bundle(data,base,prefix,binding,spec,start,opening,opened,'reading')
    else:
        first_bundle=calendar_reading_bundle(data,base,prefix,binding,spec,start,opening,opened,'reading')
        selected_bundle=calendar_reading_bundle(data,base,prefix,binding,spec,start,opening,opened,'reading-reobserve',replan,date_rejected_snapshot(replan))
        verify_date_replan(data,base,prefix,binding,identity,replan,first_bundle,selected_bundle)
    read_sequence=None
    if binding.get('schema')==READ_GRANT_V3:
        read_sequence=verify_read_sequence(data,base,prefix,binding,identity,selected_bundle,start,opening,opened,spec)
    occlusion=occlusion_link(selected_bundle['bundle'],binding)
    if replan is not None:
        need('preinput_price_update_reobserve' not in first_bundle['bundle'],'CALENDAR_OCCLUSION_AND_PIXELS_SHARE_ONE_READ')
    if occlusion is not None:
        verify_occlusion_replan(data,base,prefix,binding,occlusion,selected_bundle,start,opening,opened,spec)
    bundle=selected_bundle['bundle'];source=selected_bundle['source'];reading=selected_bundle['reading']
    visual=selected_bundle['visual'];ocr=selected_bundle['ocr'];x=selected_bundle['x'];y=selected_bundle['y']
    reading_sha=selected_bundle['reading_sha'];boxes_sha=selected_bundle['boxes_sha'];image=selected_bundle['image']
    exact_fields(readback,{'calendar_reading':reading,'calendar_reading_sha256':reading_sha,'date_observation_id':source['observation_id']},'ORIGINAL_READING_SHA')
    point_claim,selected,point_fresh=accepted_attempt(data,base,binding,date_id,readback['actual_date_receipt_sha256'],source,binding['parent_model_run_id'],True,True)
    require_child(selected,binding,source,2,open_id,date_id,reading,reading_sha,boxes_sha)
    exact_fields(selected,{'input_route':'general_app_visual_v8','node_id':None,'node_path':None,
        'image_sha256':visual['image_sha256'],'pixels_sha256':visual['pixels_sha256'],'visual_source':visual,'x':x,'y':y,
        'point_label_from_actual_ocr':str(datetime.date.fromisoformat(spec['departure_date']).day),'replay_allowed':False},'ACTUAL_LOCAL_DATE_POINT')
    semantics=require_record(data,base+'visual-semantics-'+source['observation_id']+'.json')
    need(same_json(semantics,selected.get('visual_semantics')) and set(semantics)==set(ocr)|{'point_ax_restrictions','point_action_policy'}
        and same_json({k:v for k,v in semantics.items() if k not in ('point_ax_restrictions','point_action_policy')},ocr)
        and semantics['point_action_policy']=='ALLOW','ORIGINAL_OCR_AND_CURRENT_POLICY')
    need(type(semantics.get('point_ax_restrictions')) is list and all(type(r) is dict and r.get('policy')=='ALLOW'
        and r.get('ordinary_policy') in ('ALLOW','CONFIRM') and type(r.get('closed_calendar_role_applied')) is bool
        for r in semantics['point_ax_restrictions']),'UNCHANGED_DENY_POLICY')
    fresh_visual=selected.get('fresh_visual')
    rounded=type(fresh_visual) is dict and fresh_visual.get('schema')==ROUNDED_FRESH
    panel_mode=type(fresh_visual) is dict and fresh_visual.get('schema') in (PANEL_FRESH,ROUNDED_FRESH)
    common={'schema':ROUNDED_FRESH if rounded else PANEL_FRESH if panel_mode else 'hepta.general-app-fresh-visual-input.v1','source_observation_id':source['observation_id'],
        'source_image_sha256':visual['image_sha256'],'source_pixels_sha256':visual['pixels_sha256'],
        'display_id':binding['display_id'],'window_id':source['window_id'],'width':visual['width'],'height':visual['height'],'rotation':visual['rotation'],
        'system_timestamp_used_as_elapsed_freshness':False,'different_real_capture':True,'atomic_compare_and_dispatch':False}
    if not panel_mode:common.update(fresh_pixels_sha256=visual['pixels_sha256'],full_image_pixels_equal=True)
    exact_fields(fresh_visual,common,'DIFFERENT_REAL_FULL_CAPTURE')
    need(digest(fresh_visual.get('fresh_pixels_sha256')) and type(fresh_visual.get('full_image_pixels_equal')) is bool
        and fresh_visual['full_image_pixels_equal']==(visual['pixels_sha256']==fresh_visual['fresh_pixels_sha256']),'TRUTHFUL_FULL_IMAGE_EQUALITY')
    panel_scope=None
    if panel_mode:
        exact_fields(fresh_visual,{'pixel_freshness_scope':ROUNDED_SCOPE if rounded else PANEL_SCOPE,'calendar_panel_pixels_equal':True},'EXPLICIT_COMPLETE_PANEL_FRESHNESS')
        if rounded:exact_fields(fresh_visual,{'rounded_contour_verified':True},'ROUNDED_FRESH_CONTOUR_RECORD')
        else:need(not any(k in fresh_visual for k in ROUNDED_REJECTION_KEYS),'NO_ROUNDED_SCOPE_ON_V1_FRESH')
        record_path=base+'attempt-'+date_id+'.result.json';panel=fresh_visual.get('calendar_panel')
        top=calendar_panel_record(panel,source,visual,binding,reading,reading_sha,
            sha(nested_wire(data,base+'observation-'+source['observation_id']+'.json','nodes')))
        panel_scope=panel_fields(binding,panel,sha(nested_wire(data,record_path,'fresh_visual','calendar_panel')),fresh_visual.get('source_calendar_panel_pixels_sha256'))
        need(digest(fresh_visual.get('fresh_calendar_panel_pixels_sha256')),'FRESH_PANEL_DIGEST')
        if rounded:rounded_scope_record(fresh_visual.get('calendar_rounded_scope'),panel,source,visual,binding,reading,reading_sha,
            sha(nested_wire(data,base+'observation-'+source['observation_id']+'.json','nodes')),ocr,panel_scope['calendar_panel_layout_sha256'])
    else:need(not any(k in fresh_visual for k in ('pixel_freshness_scope','calendar_panel','source_calendar_panel_pixels_sha256','fresh_calendar_panel_pixels_sha256','calendar_panel_pixels_equal','calendar_rounded_scope','rounded_contour_verified')),'NO_PANEL_SCOPE_ON_FULL_DOMAIN')
    fid=fresh_visual.get('fresh_observation_id')
    need(exact_id(fid) and fid not in (source['observation_id'],point_fresh['observation_id']),'DISTINCT_SCREENSHOT_CALLBACK_ID')
    fresh_path=base+'visual-fresh-'+fid+'.png';fresh_image=require_png(data,fresh_path,fresh_visual['fresh_image_sha256'],visual['width'],visual['height'])
    need(fresh_visual.get('fresh_image_path','').endswith('/'+fresh_path),'FRESH_IMAGE_FIXED_PATH')
    if panel_mode:
        verify_pixels=verify_rounded_pixels if rounded else verify_panel_pixels
        verify_pixels(data,image['path'],fresh_path,visual,fresh_visual['fresh_image_sha256'],top,
            visual['pixels_sha256'],fresh_visual['fresh_pixels_sha256'],fresh_visual['source_calendar_panel_pixels_sha256'],fresh_visual['fresh_calendar_panel_pixels_sha256'],True)
    prepared=require_visual_rpc(data,base,binding,identity,selected,fresh_visual,point_fresh,panel_scope,rounded)
    if read_sequence is not None:
        end=read_sequence['original_overall_deadline_elapsed_ms']
        old_preparations={r['pixel_rejection']['preparation_id'] for r in read_sequence['rejections'] if r['kind']=='pixels_changed'}
        need(selected['finished_elapsed_ms']<end and prepared['original_request_deadline_elapsed_ms']<=end
            and fresh_visual['preparation_id'] not in old_preparations,'SEQUENCE_DATE_RETURN_WITHIN_ORIGINAL_OVERALL')
    if replan is not None:
        end=replan['original_overall_deadline_elapsed_ms']
        need(selected['finished_elapsed_ms']<end and prepared['original_request_deadline_elapsed_ms']<=end
            and fresh_visual['preparation_id']!=replan['pixel_rejection']['preparation_id'],
            'NEW_DATE_TICKET_AND_INPUT_WITHIN_ORIGINAL_OVERALL')
    if occlusion is not None:
        end=occlusion['original_overall_deadline_elapsed_ms']
        need(selected['finished_elapsed_ms']<end and prepared['original_request_deadline_elapsed_ms']<=end,
            'CALENDAR_OCCLUSION_DATE_INPUT_WITHIN_ORIGINAL_OVERALL')
    after=observed_record(data,base,readback.get('readback_observation_id'),binding)
    need(after['observation_id'] not in {source['observation_id'],start['observation_id'],opening['observation_id'],open_fresh['observation_id'],point_fresh['observation_id']}
        and selected['finished_elapsed_ms']<=after['started_elapsed_ms']<=after['finished_elapsed_ms']<binding['local_tool_deadline_elapsed_ms'],'FRESH_FORM_AFTER_ACCEPTED_DATE')
    exact_fields(readback,{'readback_graph_sha256':after['graph_sha256'],'readback_started_elapsed_ms':after['started_elapsed_ms'],
        'date_returned_elapsed_ms':selected['finished_elapsed_ms']},'DATE_RETURN_READBACK_ORDER')
    require_form(after,readback.get('form'),spec,True)
    return {'readback':readback,'reading':reading,'start':start,'source':source,'after':after,
        'open':opened,'date':selected,'source_image':image,'fresh_image':fresh_image,'occlusion':occlusion,'calendar_panel_mode':panel_mode,'calendar_rounded_mode':rounded}


def within(node,ancestor):
    return usable(node) and usable(ancestor) and node['path'].startswith(ancestor['path']+'/') and contains(ancestor['bounds'],node['bounds'])
def card_facts(byid,root,header,number):
    need(click_node(header),'ACTUAL_FLIGHT_HEADER')
    wrappers=[n for n in byid.values() if n['resource']==n['description']=='S_FLT_N_List_Flight_Label_Infor_Actual_Total'
        and within(n,root) and within(header,n)]
    need(bool(wrappers),'SAME_CARD_WRAPPER');wrapper=max(wrappers,key=lambda n:len(n['path']))
    need(sum(1 for n in byid.values() if within(n,wrapper) and n['resource']==n['description']
        and match(r'第[A-Z0-9]{2}[0-9]{3,4}航班',n['description']))==1,'ONE_FLIGHT_IN_CARD')
    prefix='第'+number+'航班';found={}
    mapping={'departure_time_source':'出发时间','arrival_time_source':'到达时间',
        'departure_airport_source':'出发机场+航站楼','arrival_airport_source':'到达机场+航站楼',
        'carrier_source':'航司信息','cabin_source':'舱等信息','price_source':'价格'}
    for key,suffix in mapping.items():
        rows=[n for n in byid.values() if n['resource']==n['description']==prefix+suffix and within(n,header)]
        need(len(rows)==1 and rows[0]['editable'] is False,'UNIQUE_CARD_FIELD_'+key);found[key]=rows[0]
    for key in ('departure_time_source','arrival_time_source'):
        need(match(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',found[key]['text']),'LITERAL_FLIGHT_TIME')
    for key in ('departure_airport_source','arrival_airport_source'):
        need(match(r'[\u3400-\u9fffA-Za-z0-9 ·()（）-]{2,80}',found[key]['text']),'LITERAL_AIRPORT')
    need(match(r'[\u3400-\u9fffA-Za-z· ]{2,40} '+re.escape(number),found['carrier_source']['text'])
        and match(r'经济舱(?:[1-9](?:\.[0-9])?折)?',found['cabin_source']['text']),'SAME_FLIGHT_CARRIER_CABIN')
    price=found['price_source'];m=re.fullmatch(r'([1-9][0-9]{0,6}(?:\.[0-9]{1,2})?) ?',price['text']);need(m is not None,'EXACT_CARD_PRICE')
    symbols=[n for n in byid.values() if within(n,header) and parent(n['path'])==parent(price['path']) and n['text']=='¥']
    need(len(symbols)==1,'UNIQUE_PRICE_CURRENCY');found['currency_source']=symbols[0]
    classifications={'含税价':'explicitly_labelled_tax_inclusive','含税总价':'explicitly_labelled_tax_inclusive',
        '票面价':'explicitly_labelled_base_fare','未含税费':'explicitly_excludes_tax_and_fees','不含税费':'explicitly_excludes_tax_and_fees'}
    tax=None;taxes=[];tags=[]
    for n in byid.values():
        if not within(n,wrapper):continue
        need('…' not in n['text'] and '…' not in n['description'],'COMPLETE_CARD_TEXT')
        need(re.search(r'新会员|新客|周岁|学生|家庭出行|亲子|儿童专享|婴儿专享|领券|券后|补贴后',n['text']) is None,'NO_CONDITIONAL_FARE')
        if n['resource'].startswith(prefix+'价格标签') or n['description'].startswith(prefix+'价格标签'):
            need(n['text']=='','NO_PROMOTIONAL_PRICE')
        need(not(n['description'].startswith(prefix) and re.search(r'次日|后天|跨天|中转|经停',n['text'])),'NO_DATE_OFFSET_OR_CONNECTION')
        if n['text'] and n['description'].startswith(prefix+'未展开的'):tags.append(literal_fact(n,'text'))
        if n['editable'] is False and n['clickable'] is False and parent(n['path'])==parent(price['path']) and n['text'] in classifications:
            status=classifications[n['text']];need(tax is None or tax==status,'CONSISTENT_TAX_LABELS');tax=status;taxes.append(literal_fact(n,'text'))
    result={'flight_number':number,'departure_time':found['departure_time_source']['text'],
        'arrival_time':found['arrival_time_source']['text'],'departure_airport_label':found['departure_airport_source']['text'],
        'arrival_airport_label':found['arrival_airport_source']['text'],'carrier_label':found['carrier_source']['text'],
        'cabin_label':found['cabin_source']['text'],'currency':'CNY','displayed_amount_decimal':format(Decimal(m[1]),'f'),
        'tax_and_fee_status':tax or 'not_stated_in_observed_card','tax_source_labels':taxes,'display_tags':tags,
        'same_card_path':wrapper['path'],'flight_header':literal_fact(header,'description'),
        'operating_carrier_inferred':False,'availability_or_checkout_price_verified':False,'tax_amount_calculated':False,
        'all_flights_lowest_claimed':False}
    result.update({key:literal_fact(node,'text') for key,node in found.items()});return result
def current_cards(observation,proof,spec,binding,query):
    same_scope(observation,binding,True);byid,bypath=nodes_by(observation)
    banned=('列表页头部重新搜索','单程TripSwitcherCity','单程TripSwitcherDate',PREFIX+'sdk_dis_ad_close',PREFIX+'common_boot_permission_content_tv')
    need(not any(n['resource'] in banned and n.get('visible') is not False for n in byid.values()),'NO_RESULT_OVERLAY')
    exact_fields(proof,{'schema':'hepta.general-flight-result.v1','task_id':binding['task_id'],'owner_sha256':binding['owner_sha256'],
        'generation':binding['generation'],'authorization_sha256':binding['authorization_sha256'],'target_sha256':binding['target_sha256'],
        'package':PACKAGE,'display_id':binding['display_id'],'original_work_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms'],
        'request':spec,'read_only':True,'model_report_is_proof':False,'grants_action_authority':False,
        'native_frame_constructed':False,'physical_input_count':0,'supported':True,'verified':True,
        'reason':'ACTUAL_QUERY_AND_CURRENT_VISIBLE_CARDS_VERIFIED','page_phase':'results','layout_supported':True,
        'observation_id':observation['observation_id'],'graph_sha256':observation['graph_sha256'],
        'window_set_sha256':observation['window_set_sha256'],'window_id':observation['window_id'],
        'task_id_android':binding['task_id_android'],'query_proof':query,'actual_query_accepted':True,
        'still_on_result_page':True,'year_from_query_proof':True,'all_result_pages_exhausted':False,
        'availability_or_checkout_price_verified':False},'ACTUAL_CURRENT_RESULT_PROOF')
    need(observation.get('goal_verified') is True and same_json(observation.get('goal_proof'),proof)
        and same_json(observation.get('flight_result'),proof),'CURRENT_GOAL_PROOF_JOIN')
    root=unique_node(byid,resource='单程列表页',description='单程列表页')
    route=proof.get('current_route');need(type(route) is dict,'CURRENT_ROUTE_FACTS')
    for key,role in (('from','列表页头部出发城市'),('to','列表页头部到达城市')):
        node=fact_node(route.get(key),byid,'text')
        need(node is unique_node(byid,resource=role,description=role) and within(node,root) and node['text']==spec[key],'CURRENT_LITERAL_ROUTE')
    date_ids={'日期','前一天日期','当天日期','后一天日期'}
    control_descriptions={'星期, 日期, 最低价','前一天时间','当天时间','后一天时间'}
    date_rows=[];controls=set();common_parent=None
    for leaf in byid.values():
        if leaf['resource'] not in date_ids or leaf['resource']!=leaf['description'] or not within(leaf,root):continue
        candidates=[n for n in byid.values() if n['description'] in control_descriptions and click_node(n) and within(leaf,n)]
        need(bool(candidates),'REAL_DATE_STRIP_CONTROL');control=max(candidates,key=lambda n:len(n['path']))
        need(control['id'] not in controls,'UNIQUE_DATE_CONTROL');controls.add(control['id'])
        if common_parent is None:common_parent=parent(control['path'])
        need(common_parent==parent(control['path']),'SAME_DATE_STRIP')
        full=match(r'[0-9]{2}-[0-9]{2}',leaf['text'])
        if full:month,day=map(int,leaf['text'].split('-'));datetime.date(2000,month,day)
        else:need(match(r'0?[1-9]|[12][0-9]|3[01]',leaf['text']),'LITERAL_STRIP_DAY');month,day=0,int(leaf['text'])
        date_rows.append((control,leaf,full,month,day))
    need(3<=len(date_rows)<=8 and sum(x[2] for x in date_rows)==1,'COMPLETE_DATE_STRIP')
    date_rows.sort(key=lambda row:row[0]['bounds'][0])
    for a,b in zip(date_rows,date_rows[1:]):
        aa,bb=a[0]['bounds'],b[0]['bounds'];need(aa[2]<=bb[0] and aa[1]==bb[1] and aa[3]==bb[3],'ORDERED_DATE_STRIP')
    anchor=next(i for i,row in enumerate(date_rows) if row[2]);requested=datetime.date.fromisoformat(spec['departure_date'])
    need(date_rows[anchor][3:]==(requested.month,requested.day),'CURRENT_STRIP_MATCHES_PROVEN_QUERY')
    for i,row in enumerate(date_rows):need(row[4]==(requested+datetime.timedelta(days=i-anchor)).day,'CURRENT_STRIP_LITERAL_SEQUENCE')
    expected_strip={'cells':[{'control':literal_fact(c,'description'),'date':literal_fact(d,'text'),'full_month_day':full}
        for c,d,full,_,_ in date_rows],'relative_role_name_used_as_selection':False,'year_observed_in_strip':False}
    need(same_json(proof.get('current_date_strip'),expected_strip),'EXACT_LITERAL_STRIP_FACTS')
    headers=[n for n in byid.values() if n['resource']==n['description'] and match(r'第[A-Z0-9]{2}[0-9]{3,4}航班',n['description']) and within(n,root)]
    headers.sort(key=lambda n:(n['bounds'][1],n['bounds'][0]));valid=[];numbers=set();rejected=[]
    for header in headers:
        number=re.fullmatch(r'第([A-Z0-9]{2}[0-9]{3,4})航班',header['description'])[1]
        try:
            need(number not in numbers,'DUPLICATE_FLIGHT_NUMBER');numbers.add(number)
            valid.append(card_facts(byid,root,header,number))
        except ValueError as invalid:
            rejected.append({'flight_number':number,'header':literal_fact(header,'description')})
    count=min(spec['maximum_visible_cards'],len(valid));need(count>0 and count>=spec.get('minimum_visible_cards',0),'REQUIRED_VISIBLE_FLIGHTS')
    selected=valid[:count]
    if spec.get('explicit_tax_inclusive_prices_required') is True:
        need(all(c['tax_and_fee_status']=='explicitly_labelled_tax_inclusive' for c in selected),'EXPLICIT_TAX_PRICE_REQUIRED')
    need(same_json(proof.get('cards'),selected) and proof.get('complete_visible_card_count')==len(valid)
        and proof.get('reported_card_count')==len(selected),'CURRENT_COMPLETE_CARD_FIELDS')
    reported_rejected=proof.get('rejected_cards')
    need(type(reported_rejected) is list and len(reported_rejected)==len(rejected),'REJECTED_CARD_COUNT')
    for got,wanted in zip(reported_rejected,rejected):
        exact_fields(got,wanted,'REJECTED_CARD_SOURCE');need(type(got.get('reason')) is str and got['reason'],'ORIGINAL_REJECTION_REASON')
    tax_text={'explicitly_labelled_tax_inclusive':'页面明确标注含税价',
        'explicitly_labelled_base_fare':'页面明确标注票面价，税费未计入本次核验',
        'explicitly_excludes_tax_and_fees':'页面明确标注不含税费','not_stated_in_observed_card':'税费未明示，不称为含税价'}
    sources=spec.get('query_parameter_sources',{})
    adults='查询默认1位成人' if sources.get('adults')=='query_only_default_1_adult' else '1位成人'
    cabin='查询默认经济舱' if sources.get('cabin')=='query_only_default_economy' else '经济舱'
    summary=spec['departure_date']+' '+spec['from']+'→'+spec['to']+'，单程，'+adults+'，'+cabin+'。\n'
    for i,c in enumerate(selected,1):
        summary+=str(i)+'. '+c['carrier_label']+'，'+c['departure_time']+' '+c['departure_airport_label']+' → '+c['arrival_time']+' '+c['arrival_airport_label']+'，页面展示价 ¥'+c['displayed_amount_decimal']+'（'+tax_text[c['tax_and_fee_status']]+'）。\n'
    summary+='仅列出当前结果页可见且字段完整的航班；未核实可售状态或结算价格。'
    need(proof.get('display_summary')==summary,'CURRENT_PRICE_QUALIFICATIONS')
    return selected


def exact_target(wire,identity):
    need(match(r'[A-Za-z0-9_-]+',wire) and len(wire)<=16384 and len(wire)%4!=1,'CANONICAL_TARGET_WIRE')
    raw=base64.b64decode(wire+'='*((-len(wire))%4),altchars=b'-_',validate=True)
    need(base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')==wire,'TARGET_WIRE_ENCODING')
    pos=0
    def number(size):
        nonlocal pos
        need(pos+size<=len(raw),'TARGET_WIRE_TRUNCATED');v=int.from_bytes(raw[pos:pos+size],'big',signed=True);pos+=size;return v
    def text():
        nonlocal pos
        n=number(2);need(0<=n<=8192 and pos+n<=len(raw),'TARGET_TEXT_BOUND')
        v=raw[pos:pos+n].decode('ascii','strict');pos+=n;return v
    need(text()=='hepta.profile-target.v1','KNOWN_CTRIP_TARGET_SCHEMA')
    user,serial,parent_user=number(4),number(8),number(4);user_type=text();uid=number(4);package=text();component=text();version=number(8)
    count=number(4);need(0<count<=32,'TARGET_APK_SET');apks={};apk_order=[]
    for _ in range(count):
        name,dig=text(),text();need(name not in apks and digest(dig),'TARGET_APK_SHA');apks[name]=dig;apk_order.append(name)
    count=number(4);need(0<count<=4,'TARGET_SIGNERS');signers=[text() for _ in range(count)]
    need(pos==len(raw) and apk_order==sorted(apk_order) and signers==sorted(set(signers)) and all(digest(s) for s in signers),'COMPLETE_CANONICAL_TARGET')
    need(user==10 and parent_user==0 and serial>=0 and uid//100000==10 and user_type=='android.os.usertype.profile.MANAGED'
        and package==PACKAGE and component.startswith(PACKAGE+'/') and version==TARGET_VERSION and apks.get('base')==TARGET_BASE_SHA256,'EXACT_OBSERVED_CTRIP_INSTALLATION')
    exact_fields(identity['target'],{'user':user,'serial':serial,'parent_user':parent_user,'uid':uid,'package':package,
        'component':component,'wire_bytes_sha256':hashlib.sha256(raw).hexdigest()},'PARENT_TARGET_JOIN')
    return {'version':version,'base_apk_sha256':apks['base'],'target_wire_sha256':hashlib.sha256(raw).hexdigest()}
def business_values(form):
    out={'phase':'form'}
    for key,outkey in [('from','from'),('to','to'),('departure_date','departure_date'),('adults','adults'),('children','children'),('infants','infants'),('trip','trip'),('cabin','economy')]:
        f=form[key];out[outkey]={k:f[k] for k in ('resource','class','property','raw','selected','checkable','checked')}
    return out
def query_chain(data,state,identity,binding,chain,terminal,parent_request,parent_response,spec):
    base='files/general-app-v1/'+binding['task_id']+'/';proof=terminal.get('result_proof')
    need(type(proof) is dict and type(proof.get('query_proof')) is dict,'ACTUAL_QUERY_PROOF')
    query=proof['query_proof'];aid=query.get('actual_query_attempt_id');oid=query.get('form_observation')
    need(match(UUID,aid) and aid not in {binding['open_attempt_id'],binding['date_attempt_id']} and exact_id(oid),'DISTINCT_ACTUAL_QUERY')
    source=observed_record(data,base,oid,binding);fields=require_form(source,query.get('form'),spec,True)
    need(source['started_elapsed_ms']>=chain['after']['finished_elapsed_ms']
        and oid!=chain['after']['observation_id'] and same_json(business_values(query['form']),business_values(chain['readback']['form'])),'FRESH_UNCHANGED_QUERY_FORM')
    exact_fields(query,{'form_graph_sha256':source['graph_sha256'],'departure_date':spec['departure_date'],
        'query_input_route':'actual_ax_click','model_reason_used_as_query_proof':False},'ORIGINAL_FORM_QUERY')
    steps=terminal['steps'];matches=[row for row in steps if type(row) is dict and type(row.get('effect')) is dict and row['effect'].get('attempt_id')==aid]
    need(len(matches)==1,'ONE_ACTUAL_QUERY_STEP');step=matches[0]
    need(step.get('observation_id')==oid and integer(step.get('step')) and step['step']>binding['first_history_step']+1,'QUERY_AFTER_LOCAL_SUBTOOL')
    tool=typed_flight_query(terminal)
    if tool is None:
        output,request,response=ordinary_model(data,state,binding,parent_request,parent_response,step,source)
        need(set(output)=={'action','package','observation_id','node_id','node_label','reason'} and output['action']=='click'
            and output['node_id']==fields['query_control']['id'] and type(output['reason']) is str,'MODEL_SELECTED_ACTUAL_QUERY')
        prompt=strict_json(request['prompt'])
        need(output['node_id'] in prompt.get('allowed_click',[]) and prompt.get('target_labels',{}).get(output['node_id'])==output['node_label'],'MODEL_QUERY_LABEL_AND_DOMAIN')
    else:
        typed_query_step(data,binding,chain,terminal,step,source,fields,spec)
    claim,returned,fresh=accepted_attempt(data,base,binding,aid,query['actual_query_receipt_sha256'],source,step['model_run_id'],False,False)
    need(same_json(step['effect'],returned) and returned.get('target_continuity')=='same_live_ax_identity_and_subtree'
        and returned.get('proposed_node_id')==fields['query_control']['id']
        and returned.get('source_graph_sha256')==source['graph_sha256']
        and returned.get('source_window_set_sha256')==source['window_set_sha256']
        and 'input_route' not in returned
        and (('tool_workflow' not in returned) if tool is None else same_json(returned.get('tool_workflow'),tool['child'])),
        'ORDINARY_QUERY_ACTUAL_RETURN')
    if tool is not None:
        exact_fields(returned,{'actor_kind':'tool_workflow','model_issued':False,'parent_model_run_id':binding['parent_model_run_id'],
            'model_receipt_sha256':binding['model_receipt_sha256'],'model_observed_image':False,'replay_allowed':False},
            'TYPED_QUERY_ACTUAL_CLOSED_RETURN')
        need(tool['query_attempt_id']==aid and tool['query_receipt_sha256']==query['actual_query_receipt_sha256']
            and same_json(tool['query_effect'],returned),'TYPED_QUERY_EXACT_ORIGINAL_RETURN')
    need(same_json(returned.get('window_ownership'),fresh['window_after']),'QUERY_WINDOW_OWNERSHIP')
    fresh_form=fresh.get('flight_result',{}).get('form');prepared_fields=require_form(fresh,fresh_form,spec,True)
    need(returned.get('node_id')==prepared_fields['query_control']['id'] and returned.get('node_path')==prepared_fields['query_control']['path']
        and same_json(business_values(fresh_form),business_values(query['form'])),'PREPARED_QUERY_FORM_CONTINUITY')
    context=returned.get('flight_input_context');same_scope(context,binding)
    exact_fields(context,{'schema':'hepta.general-flight-input-context.v1','source_observation_id':oid,
        'prepared_observation_id':fresh['observation_id'],'source_graph_sha256':source['graph_sha256'],
        'prepared_graph_sha256':fresh['graph_sha256'],'final_graph_sha256':returned['final_input_read']['graph_sha256'],
        'window_set_sha256':source['window_set_sha256'],'display_id':binding['display_id'],'window_id':source['window_id'],
        'task_id_android':binding['task_id_android'],'action':'click','source_node_id':fields['query_control']['id'],
        'source_node_path':fields['query_control']['path'],'prepared_node_id':returned['node_id'],'prepared_node_path':returned['node_path'],
        'final_node_id':returned['final_input_read']['current_node_id'],'final_node_path':returned['final_input_read']['current_node_path'],
        'business_values':business_values(query['form']),'grants_action_authority':False,'serialized_evidence_is_authority':False,
        'query_submitted_or_verified':False},'REAL_QUERY_INPUT_CONTEXT')
    context_path=base+'attempt-'+aid+'.result.json'
    semantic_sha=sha(nested_wire(data,context_path,'flight_input_context','business_values'))
    need(all(context.get(k)==semantic_sha for k in ('source_semantic_sha256','prepared_semantic_sha256','final_semantic_sha256')),
        'ORIGINAL_SOURCE_PREPARED_FINAL_BUSINESS_VALUES')
    last=returned['final_input_read']
    need(integer(context.get('prepared_elapsed_ms')) and integer(context.get('finished_elapsed_ms'))
        and fresh['finished_elapsed_ms']<=context['prepared_elapsed_ms']<=last['started_elapsed_ms']
        <=last['finished_elapsed_ms']<=context['finished_elapsed_ms']<=returned['finished_elapsed_ms']
        ==query.get('query_returned_elapsed_ms'),'QUERY_ORDERED_CURRENT_READS')
    return query,returned,step
def validate(data,state,identity,owner,terminal,control):
    """Complete business proof only. All arguments and independent cleanup remain unchanged."""
    if terminal.get('grounding_rejections',[]) != []:
        need(_GROUNDING_READ is not None,'GROUNDING_READER_REQUIRED')
        _GROUNDING_READ.validate_grounding(data,state,identity,owner,terminal,control)
    need(type(data) is dict and type(terminal) is dict and type(control) is dict and type(identity) is dict,'PARENT_RECORDS')
    exact_fields(control,{'cleanup_known':True,'active':False,'target_verified':True},'ORIGINAL_INDEPENDENT_CLEANUP')
    exact_fields(terminal,{'schema':'hepta.general-app-task-terminal.v1','goal_verified':True,
        'model_reported_complete':True,'tool_workflow_complete':False,'cleanup_known':True,'error':None,
        'external_model_used':False,'physical_input_count':0,'notally_tool_workflow':None,'product_search_tool_workflow':None,'calculator_tool_workflow':None},'ORIGINAL_SUCCESSFUL_GENERAL_TERMINAL')
    need(data.get('active_present') is False and data.get('active_absence_bracketed') is True,'ORIGINAL_ACTIVE_ABSENCE_BRACKET')
    profile=state.get('expected_profile')
    is_native=profile in ('qwen3.5-4b-q4_0','lfm3-1.7b-qad-q4_0')
    need(type(profile) is str and (is_native or profile in PROFILE_CONTEXTS)
        and state.get('expected_compute')==('npu' if is_native else 'gpu'),'SELECTED_LOCAL_BACKEND')
    need(same_json(data.get('runtime'),{'schema':'hepta.local-runtime.v2','model_profile':profile,
        'compute':'npu' if is_native else 'gpu','context_tokens':8192 if is_native else PROFILE_CONTEXTS[profile],'threads':4}),'ORIGINAL_RUNTIME')
    task=state.get('general_task_id');binding=terminal.get('calendar_read_grant')
    need(native_flight(binding)==is_native,'CLOSED_SELECTED_SEARCH_ORIGIN')
    need(exact_id(task) and type(binding) is dict and exact_id(binding.get('grant_id')),'ONE_ORIGINAL_CALENDAR_GRANT')
    install=exact_target(identity['target_wire'],identity);journal=identity['raw_journal'];target=identity['target']
    new_sequence=sequence_grant(binding)
    expected={'schema':READ_GRANT_V3 if new_sequence else 'hepta.general-calendar-read-grant-evidence.v1','task_id':task,'owner':state['instruction'],
        'owner_sha256':state['instruction_sha256'],'generation':identity['generation'],'target_sha256':target['wire_bytes_sha256'],
        'authorization_sha256':journal['authorization_sha256'],'owner_uid':10481,'target_uid':target['uid'],
        'display_id':identity['display_id'],'runtime_generation':terminal['runtime_generation'],
        'runtime_config_sha256':owner['runtime_config_sha256'],'original_work_deadline_elapsed_ms':journal['expires_elapsed_ms']-30000,
        'maximum_input_attempts':2,'screenshot_purpose':'local_calendar_ocr_only','model_observed_image':False,
        'native_authority_created':False,'deserialization_can_recreate_grant':False}
    exact_fields(binding,expected,'ORIGINAL_GRANT_IDENTITY')
    need(match(UUID,binding['generation']) and exact_id(binding.get('runtime_generation')) and exact_id(binding.get('parent_model_run_id'))
        and exact_id(binding.get('initial_observation_id')) and digest(binding.get('model_receipt_sha256'))
        and digest(binding.get('raw_proposal_sha256')) and match(UUID,binding.get('task_token_id'))
        and all(integer(binding.get(k)) and binding[k]>0 for k in ('display_id','task_id_android','parent_task_id','local_tool_deadline_elapsed_ms','first_history_step','initial_model_rounds'))
        and binding['display_id']>1 and binding['task_id_android']!=binding['parent_task_id']
        and integer(binding.get('initial_action_attempts')) and binding['initial_action_attempts']>=0
        and binding['local_tool_deadline_elapsed_ms']<=binding['original_work_deadline_elapsed_ms'],'GRANT_BOUNDED_VALUES')
    exact_fields(owner,{'owner':state['instruction'],'model_profile':profile,'compute':'npu' if is_native else 'gpu','runtime_generation':binding['runtime_generation']},'OWNER_RUNTIME')
    need(sha(state['instruction'])==state['instruction_sha256']
        and state['start_settings']['files']['runtime']['sha256']==binding['runtime_config_sha256'],'ORIGINAL_OWNER_CONFIG')
    paths=paths_for(terminal,task,data)
    native_paths=[] if not is_native else _NATIVE_RECEIPTS.native_paths(data,state,terminal,native_receipt_runs(terminal,task,data))
    need(len(paths)+len(native_paths)<=96 and sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths+native_paths)<=MAX_LINKED_BYTES,'ALL_LINKED_NATIVE_BOUNDS')
    need(len(paths)<=query_link_limit(terminal,binding) and sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths)<=MAX_LINKED_BYTES,'COMPLETE_LINKED_BOUNDS')
    absent=rejected_no_input_paths(binding,data)
    if absent:
        seen_absent=data.get('flight_linked_absent')
        need(type(seen_absent) is list and len(seen_absent)==len(set(seen_absent))
            and set(seen_absent)==set(absent) and not any(p in data.get('files',{}) for p in absent),
            'REJECTED_ATTEMPT_ORIGINAL_FILES_ABSENT')
    for p in paths:
        need(allowed_path(p,task),'EXACT_SAME_TASK_PATH')
        if p not in absent and not binary_path(p):require_record(data,p)
    base='files/general-app-v1/'+task+'/';prefix=base+'calendar-tool-'+binding['grant_id']+'-'
    plan=require_record(data,prefix+'plan.json')
    exact_fields(plan,{'schema':'hepta.general-calendar-tool-plan.v1','model_decisions':1,'model_coordinates_used':False,
        'maximum_input_attempts':2,'model_observed_image':False,'external_model_used':False,
        'ordinary_session_loop_integration_enabled':True},'ORIGINAL_ONE_MODEL_PLAN')
    grant_snapshot(plan.get('grant'),binding,None,None)
    raw,spec,parent_request,parent_response=original_model(data,state,binding,plan)
    original_typed_search(data,state,binding,raw)
    need(binding['requested_date']==spec['departure_date'],'OWNER_PROPOSAL_REQUESTED_DATE')
    cleanup=terminal.get('model_cleanup')
    exact_fields(cleanup,{'task_id':task,'generation':parent_request['worker_generation'],'cleanup_known':True,
        'process_started':True,'process_exit_observed':True,'receipt_valid':True},'ORIGINAL_MODEL_CLEANUP_SAME_WORKER')
    need(integer(cleanup.get('exit_code')) and digest(cleanup.get('receipt_sha256')),'ORIGINAL_MODEL_CLEANUP_RECEIPT')
    chain=calendar_chain(data,state,identity,binding,terminal,spec)
    need(completed_time(parent_response)<=chain['start']['started_elapsed_ms']
        <binding['local_tool_deadline_elapsed_ms'],'MODEL_PROPOSAL_BEFORE_FRESH_FORM')
    steps=actual_loop_rows(terminal)
    local=[row for row in steps if row.get('calendar_grant') is not None]
    need(len(local)==1,'ONE_CALENDAR_LOOP_CALL')
    exact_fields(local[0],{'step':binding['first_history_step'],'maximum_history_slots':2,'actor_kind':'tool_workflow',
        'model_issued':False,'calendar_date_tool':chain['readback'],'calendar_grant':binding},'ORIGINAL_SESSION_CALENDAR_JOIN')
    need(not any(row['step']==binding['first_history_step']+1 for row in steps),'TWO_ORIGINAL_HISTORY_SLOTS_NOT_DOUBLE_COUNTED')
    arrival_proof=_arrival_validate(data,state,identity,owner,terminal,control,binding,spec,parent_response,chain['start'])
    before_inputs=sum(1 for row in steps if row['step']<binding['first_history_step'] and type(row.get('effect')) is dict and row['effect'].get('dispatch_attempted') is True)
    normal_inputs=sum(1 for row in steps if type(row.get('effect')) is dict and row['effect'].get('dispatch_attempted') is True)
    if arrival_proof is not None:
        before_inputs+=arrival_proof['before_calendar_input_attempts']
        normal_inputs+=arrival_proof['verified_input_attempts']
    need(before_inputs==binding['initial_action_attempts'] and terminal.get('action_attempts')==normal_inputs+2,'ACTUAL_RELATIVE_INPUT_COUNTS')
    need(integer(terminal.get('model_rounds')) and integer(terminal.get('max_model_rounds'))
        and binding['initial_model_rounds']+2<=terminal['model_rounds']<=terminal['max_model_rounds']
        and terminal['action_attempts']<=terminal['max_model_rounds'],'ORIGINAL_MODEL_AND_ACTION_BUDGETS')
    query,query_return,query_step=query_chain(data,state,identity,binding,chain,terminal,parent_request,parent_response,spec)
    post=[row for row in steps if row['step']>binding['first_history_step']]
    login_return_row=login_return_action=login_return_state=None
    if terminal.get('result_proof',{}).get('query_login_return') is None:
        # Original one-query/current-viewport branch remains unchanged.
        need(all((row is query_step or row.get('effect',{}).get('action') in ('wait','done'))
            and row.get('stale_action_discarded') is not True for row in post),'ONE_QUERY_THEN_CURRENT_VIEWPORT_ONLY')
    else:
        login_return_row,login_return_action,login_return_state=query_login_return_chain(
            data,state,identity,binding,terminal,query,query_return,query_step,parent_request,parent_response)
        need(all((row is query_step or row is login_return_row
            or row.get('effect',{}).get('action') in ('wait','done'))
            and row.get('stale_action_discarded') is not True for row in post),
            'ONE_QUERY_ONE_BOUND_AX_RETURN_THEN_CURRENT_VIEWPORT_ONLY')
    done=[row for row in post if row.get('effect',{}).get('action')=='done']
    need(len(done)==1 and done[0] is steps[-1] and done[0]['step']>query_step['step'],'ONE_TERMINAL_DONE_AFTER_QUERY')
    if is_native:
        previous_sequence=parent_response['request_sequence']
        for row in steps:
            if row['step']<=binding['first_history_step']:continue
            if row is query_step and row.get('flight_query_tool') is not None:continue
            effect=row.get('effect',{})
            if effect.get('action') not in ('click','wait','done'):continue
            observed=observed_record(data,base,row.get('observation_id'),binding)
            action,native_request,native_response=ordinary_model(data,state,binding,parent_request,parent_response,row,observed)
            need(native_response['request_sequence']>previous_sequence,'ORDERED_NATIVE_REQUEST_SEQUENCE')
            previous_sequence=native_response['request_sequence']
            if effect.get('action')=='wait':
                need(action.get('action')=='wait' and integer(action.get('duration_ms'))
                    and 100<=action['duration_ms']<=2000 and effect.get('accepted') is True
                    and effect.get('phone_input') is False,'ACTUAL_NATIVE_WAIT')
    done_row=done[0];done_obs=observed_record(data,base,done_row.get('observation_id'),binding)
    need(done_obs['started_elapsed_ms']>=query_return['finished_elapsed_ms'],'DONE_CURRENT_AFTER_QUERY')
    output,done_request,done_response=ordinary_model(data,state,binding,parent_request,parent_response,done_row,done_obs)
    need(set(output)=={'action','package','observation_id','status','summary','reason'} and type(output['reason']) is str and output['action']=='done'
        and output['status']=='success' and type(output['summary']) is str,'ACTUAL_MODEL_DONE_PROPOSAL')
    exact_fields(done_row['effect'],{'action':'done','accepted':True,'phone_input':False,'goal_verified':True,'model_reported_complete':True},'GENERAL_ACCEPTED_DONE')
    need('completion_accepted' not in done_row['effect'],'NO_REJECTED_COMPLETION_PROMOTED')
    final=observed_record(data,base,terminal.get('last_observation_id'),binding)
    need(final['observation_id']!=done_obs['observation_id'] and final['started_elapsed_ms']>=completed_time(done_response)
        and final['started_elapsed_ms']>=query_return['finished_elapsed_ms'],'FINAL_FRESH_READ_AFTER_MODEL_DONE')
    need(digest(terminal.get('last_observation_sha256')) and terminal['last_observation_sha256']==data['files'][base+'observation-'+final['observation_id']+'.json']['sha256'],'FINAL_ORIGINAL_OBSERVATION_SHA_JOIN')
    year=query.get('year_proof');nested=dict(chain['readback'])
    nested.pop('flight_year_proof_sha256',None);nested['existing_flight_progress_year_proof_updated']=False
    exact_fields(year,{'kind':'actual_local_calendar_selection_and_fresh_form','calendar_readback':nested,
        'proved_form_date':spec['departure_date'],'year_from_owner_or_model':False},'ACTUAL_LOCAL_SELECTION_YEAR_CHAIN')
    need(set(year)=={'kind','calendar_readback','proved_form_date','year_from_owner_or_model'},'CLOSED_YEAR_PROOF')
    final_path=base+'observation-'+final['observation_id']+'.json'
    need(chain['readback']['flight_year_proof_sha256']==sha(nested_wire(data,final_path,'flight_result','query_proof','year_proof')),
        'EXACT_PRE_UPDATE_YEAR_PROOF_WIRE')
    cards=current_cards(final,terminal['result_proof'],spec,binding,query)
    current_cards(done_obs,done_obs['flight_result'],spec,binding,query)
    if login_return_row is not None:
        login_return_current_evidence(terminal['result_proof'],query,login_return_state,final,login_return_action)
        login_return_current_evidence(done_obs['flight_result'],query,login_return_state,done_obs,login_return_action)
    result={'schema':'hepta.controller-flight-calendar-proof.v1','verified':True,'task_id':task,
        'calendar_grant_id':binding['grant_id'],'parent_model_run_id':binding['parent_model_run_id'],
        'parent_model_receipt_sha256':binding['model_receipt_sha256'],'worker_generation':parent_request['worker_generation'],
        'actual_open_attempt_id':binding['open_attempt_id'],'actual_date_attempt_id':binding['date_attempt_id'],
        'actual_query_attempt_id':query['actual_query_attempt_id'],'query_receipt_sha256':query['actual_query_receipt_sha256'],
        'original_owner_sha256':state['instruction_sha256'],'year_source':'actual_local_calendar_selection_and_fresh_form',
        'date':spec['departure_date'],'from':spec['from'],'to':spec['to'],'current_visible_cards':cards,
        'source_image':chain['source_image'],'fresh_image':chain['fresh_image'],'target_installation':install,
        'phone_local_ocr_evidence_joined':True,'host_ocr_executed':False,
        'runtime_full_pixel_equality_receipt_joined':not chain['calendar_panel_mode'],
        'host_pixel_decode_repeated':chain['calendar_panel_mode'],
        'historical_fixture_used':False,'model_observed_image':False,'model_self_report_used_as_proof':False,
        'ordinary_model_reported_complete_preserved':True,'original_cleanup_independently_verified':True,
        'cleanup_rewritten':False,'business_counts_rewritten':False,'grants_input_authority':False,
        'local_deadline_from_original_runtime_grant':True,'grant_begin_clock_not_serialized':True,
        'availability_or_checkout_price_verified':False,'all_result_pages_exhausted':False,
        'native_hardware_execution_independently_verified':False,'linked_original_files':[{'path':p,'sha256':data['files'][p]['sha256'],'bytes':data['files'][p]['bytes']} for p in paths+native_paths if p not in absent]}
    if login_return_row is not None:
        result.update(query_login_return_verified=True,
            actual_query_login_return_attempt_id=login_return_action['attempt_id'],
            query_login_return_receipt_sha256=login_return_state['action_receipt_sha256'],
            original_query_preserved_after_return=True,query_replayed_after_return=False)
    if chain['calendar_panel_mode'] and not chain['calendar_rounded_mode']:result['runtime_complete_calendar_panel_pixel_equality_receipt_joined']=True
    if chain['calendar_rounded_mode']:
        result.update(runtime_complete_rounded_calendar_pixel_equality_receipt_joined=True,
            rounded_shape_sha256=ROUNDED_SHAPE_SHA,rounded_contour_independently_revalidated_from_both_full_pngs=True,
            rounded_excluded_pixel_count=302,mask_derived_from_pair_difference=False)
    if absent:result.update(date_preinput_reobservation_verified=True,rejected_no_input_paths_absent=absent)
    if chain.get('occlusion') is not None:
        key=('calendar_prechild_price_update_readiness_verified'
            if chain['occlusion']['schema']=='hepta.general-calendar-prechild-toast-reobserve.v1'
            else 'calendar_prechild_occlusion_reobservation_verified')
        result[key]=True
    if arrival_proof is not None:result['arrival_city_workflow_proof']=arrival_proof
    return result

_NATIVE_RECEIPTS=None
def configure_native_receipts(api):
    global _NATIVE_RECEIPTS
    need(_NATIVE_RECEIPTS is None,'NATIVE_DEPENDENCY_ALREADY_BOUND')
    _NATIVE_RECEIPTS=api
def native_flight(binding):
    return type(binding) is dict and type(binding.get('model_origin')) is dict and binding['model_origin'].get('provider') in ('original_qwen_npu_search_callback','original_lfm3_npu_search_callback')
def native_receipt_runs(terminal,task,data):
    binding=terminal.get('calendar_read_grant')
    if not native_flight(binding):return []
    need(binding.get('task_id')==task and exact_id(binding.get('parent_model_run_id')),'NATIVE_FLIGHT_ORIGIN')
    result=[binding['parent_model_run_id']]
    first=binding.get('first_history_step')
    for row in terminal.get('steps',[]):
        if type(row) is dict and integer(row.get('step')) and integer(first) and row['step']>first:
            effect=row.get('effect')
            if row.get('flight_query_tool') is not None:
                need(type(row['flight_query_tool']) is dict and row['flight_query_tool'].get('schema')=='hepta.general-flight-query-tool.v2'
                    and row.get('model_issued') is False and row.get('model_run_id')==binding['parent_model_run_id'],
                    'TYPED_QUERY_REUSES_NO_NATIVE_MODEL')
                continue
            if type(effect) is dict and effect.get('action') in ('click','wait','done'):
                need(exact_id(row.get('model_run_id')),'NATIVE_FLIGHT_MODEL_RUN');result.append(row['model_run_id'])
    need(len(result)<=21 and len(result)==len(set(result)),'DISTINCT_BOUNDED_NATIVE_RUNS')
    return result
def completed_time(response):
    if response.get('provider') in ('original_native_search_request','original_native_text_request'):
        return response.get('completed_elapsed_ms',response.get('clock',{}).get('app_model_record_elapsed_ms'))
    return response['client_callback_transport']['observed_elapsed_ms']
def actual_loop_rows(terminal):
    rows=terminal.get('steps');need(type(rows) is list and 3<=len(rows)<=65,'ORIGINAL_STEP_SEQUENCE')
    typed=[r for r in rows if type(r) is dict and r.get('schema')=='hepta.general-typed-search-proposal.v1']
    loop=[r for r in rows if type(r) is dict and integer(r.get('step'))]
    need(len(typed)==1 and len(loop)+1==len(rows) and rows[0] is typed[0]
        and [r['step'] for r in loop]==sorted(set(r['step'] for r in loop)),'ONE_PROPOSAL_AND_ORDERED_LOOP')
    return loop
def original_typed_search(data,state,binding,raw):
    base='files/general-app-v1/'+binding['task_id']+'/'
    typed=require_record(data,base+'typed-search-proposal.json')
    exact_fields(typed,{'schema':'hepta.general-typed-search-proposal.v1','task_id':binding['task_id'],
        'generation':binding['generation'],'owner':state['instruction'],'owner_sha256':binding['owner_sha256'],
        'target_sha256':binding['target_sha256'],'package':PACKAGE,'display_id':binding['display_id'],
        'model_run_id':binding['parent_model_run_id'],'model_receipt_sha256':binding['model_receipt_sha256'],
        'generated_fields':strict_json(raw),'original_parameters_equal':True,'grants_action_authority':False,
        'app_query_executed':False,'business_completed':False,'model_output_executes_tools':False},'ORIGINAL_TYPED_SEARCH_JOIN')
    need(exact_id(typed.get('source_observation_id')) and 'step' not in typed,'PROPOSAL_IS_NOT_LOOP_ACTION')
    spec=owner_spec(state['instruction'])
    if 'query_parameter_sources' in spec:
        need(same_json(typed.get('query_parameter_sources'),spec['query_parameter_sources']),'ORIGINAL_QUERY_PARAMETER_SOURCES')
    else:
        need('query_parameter_sources' not in typed,'NO_DEFAULT_SOURCES_ON_EXPLICIT_OWNER')
    rows=[r for r in data['files'][base+'RESULT.json']['value']['steps'] if type(r) is dict and r.get('schema')=='hepta.general-typed-search-proposal.v1']
    need(len(rows)==1 and same_json(rows[0],typed),'EXACT_TYPED_SEARCH_STEP')

_GROUNDING_READ = None
def configure_grounding(reader):
    global _GROUNDING_READ
    need(callable(getattr(reader,'validate_grounding',None))
         and (_GROUNDING_READ is None or _GROUNDING_READ is reader),'FIXED_GROUNDING_READER')
    _GROUNDING_READ = reader



# This branch is selected only by a new grant. Historical v1 records stay v1.
READ_GRANT_V3='hepta.general-calendar-read-grant-evidence.v3'
READ_SEQUENCE_V2='hepta.general-calendar-date-read-sequence.v2'
READ_POLICY=dict(schema='hepta.general-calendar-stage-read-policy.v1',
 maximum_shared_reobservations=2,maximum_complete_date_reads=3,maximum_date_input_claims=1,toast_wait_ms=250,
 maximum_occlusion_reobservations=1,maximum_pixel_reobservations=1,
 original_deadlines_extended=False,full_pixel_validation_unchanged=True,counter_can_reset=False,serialized_record_grants_authority=False)
READ_GRANT_V3_KEYS=set(('schema date_read_policy grant_id task_id owner owner_sha256 generation target_sha256 '
 'authorization_sha256 runtime_generation runtime_config_sha256 parent_model_run_id model_receipt_sha256 raw_proposal_sha256 '
 'model_origin initial_observation_id owner_uid target_uid display_id task_id_android parent_task_id task_token_id requested_date '
 'original_work_deadline_elapsed_ms local_tool_deadline_elapsed_ms maximum_input_attempts first_history_step initial_action_attempts '
 'initial_model_rounds open_attempt_id date_attempt_id opening_replan date_replan screenshot_purpose model_observed_image '
 'native_authority_created deserialization_can_recreate_grant').split())
SEQUENCE_KEYS=set(('schema grant_id task_id generation owner_sha256 target_sha256 authorization_sha256 parent_model_run_id '
 'requested_date policy original_work_deadline_elapsed_ms local_tool_deadline_elapsed_ms original_overall_deadline_elapsed_ms '
 'complete_reads_started shared_reobservations_consumed reads rejections selected_read_index date_input_returned date_attempt_id '
 'open_attempt_id input_attempts error original_deadlines_extended old_broker_ticket_cancelled_or_renewed serialized_record_grants_authority').split())
SEQUENCE_READ_KEYS=set(('read_index observation_id image_sha256 pixels_sha256 complete_read_sha256 reading_sha256 '
 'started_elapsed_ms finished_elapsed_ms').split())
SEQUENCE_REJECTION_KEYS=set(('schema rejection_index source_read_index kind source_observation_id source_graph_sha256 '
 'source_window_set_sha256 source_image_sha256 source_pixels_sha256 failed_elapsed_ms original_overall_deadline_elapsed_ms '
 'open_attempt_id date_attempt_id dispatch_claim_issued input_attempted shared_consumed_before shared_consumed_after admission_elapsed_ms '
 'not_before_elapsed_ms admission_error admitted replacement_read_index wait_started_elapsed_ms wait_finished_elapsed_ms '
 'old_ticket_deadline_elapsed_ms old_child_retired old_broker_ticket_cancelled_or_renewed original_deadlines_extended '
 'serialized_record_grants_authority source_reading_refusal pixel_rejection rejected_prepare_attempt_id rejected_fresh_observation_id '
 'rejected_graph_sha256 rejected_window_set_sha256').split())
SEQUENCE_BUNDLE_KEYS=set('schema sequence_read_index grant source visual ocr reading input_authority_granted historical_fixture_used'.split())
# Two bounded original rejected preparations add files; legacy remains 48.
# Byte/PNG and combined native caps are unchanged.
SEQUENCE_MAX_FILES=64

def sequence_grant(binding):
 need(type(binding) is dict,'SEQUENCE_GRANT_OBJECT')
 if binding.get('schema')=='hepta.general-calendar-read-grant-evidence.v1':return False
 need(binding.get('schema')==READ_GRANT_V3 and set(binding)==READ_GRANT_V3_KEYS,'CLOSED_SEQUENCE_GRANT_V2')
 need(type(binding.get('date_read_policy')) is dict and set(binding['date_read_policy'])==set(READ_POLICY)
  and same_json(binding['date_read_policy'],READ_POLICY),'CLOSED_SEQUENCE_READ_POLICY')
 need(binding.get('date_replan') is None,'NO_LEGACY_REPLAN_IN_NEW_SEQUENCE')
 return True

def linked_file_limit(binding):
 return SEQUENCE_MAX_FILES if binding.get('schema')==READ_GRANT_V3 and sequence_grant(binding) else MAX_FILES

def sequence_record(data,binding,allow_missing=False):
 need(sequence_grant(binding),'EXPLICIT_SEQUENCE_GRANT')
 prefix='files/general-app-v1/'+binding['task_id']+'/calendar-tool-'+binding['grant_id']+'-';path=prefix+'date-read-sequence.json'
 if allow_missing and path not in data.get('files',{}):return None
 value=require_record(data,path);need(set(value)==SEQUENCE_KEYS,'CLOSED_SEQUENCE_FIELDS')
 expected={k:binding[k] for k in ('grant_id','task_id','generation','owner_sha256','target_sha256','authorization_sha256',
  'parent_model_run_id','requested_date','original_work_deadline_elapsed_ms','local_tool_deadline_elapsed_ms','open_attempt_id','date_attempt_id')}
 expected.update(schema=READ_SEQUENCE_V2,policy=READ_POLICY,original_deadlines_extended=False,
  old_broker_ticket_cancelled_or_renewed=False,serialized_record_grants_authority=False)
 exact_fields(value,expected,'SEQUENCE_ORIGINAL_SCOPE')
 n=value['complete_reads_started'];c=value['shared_reobservations_consumed'];reads=value['reads'];events=value['rejections']
 need(integer(n) and 0<=n<=3 and integer(c) and 0<=c<=2 and c<=n<=c+1,'SEQUENCE_BOUNDED_MONOTONIC_COUNTERS')
 need(type(reads) is list and len(reads)<=n and type(events) is list and len(events)<=len(reads)<=3,'SEQUENCE_BOUNDED_ORIGINAL_RECORDS')
 seen=set()
 for index,r in enumerate(reads):
  need(type(r) is dict and set(r)==SEQUENCE_READ_KEYS,'CLOSED_COMPLETE_READ_REFERENCE')
  need(integer(r['read_index']) and r['read_index']==index and exact_id(r['observation_id'])
   and r['observation_id'] not in seen,'SEQUENCE_DISTINCT_ORDERED_OBSERVATIONS');seen.add(r['observation_id'])
  need(all(digest(r[k]) for k in ('image_sha256','pixels_sha256','complete_read_sha256'))
   and (r['reading_sha256'] is None or digest(r['reading_sha256'])),'SEQUENCE_ORIGINAL_READ_HASHES')
  need(integer(r['started_elapsed_ms']) and integer(r['finished_elapsed_ms'])
   and 0<=r['started_elapsed_ms']<=r['finished_elapsed_ms']<binding['local_tool_deadline_elapsed_ms'],'SEQUENCE_ORIGINAL_READ_CLOCKS')
 aids=set();fresh_ids=set();admitted_stages=set()
 for index,e in enumerate(events):
  need(type(e) is dict and set(e)==SEQUENCE_REJECTION_KEYS,'CLOSED_SEQUENCE_REJECTION_FIELDS')
  exact_fields(e,dict(schema='hepta.general-calendar-shared-read-rejection.v1',rejection_index=index+1,source_read_index=index,
   source_observation_id=reads[index]['observation_id'],source_image_sha256=reads[index]['image_sha256'],
   source_pixels_sha256=reads[index]['pixels_sha256'],original_overall_deadline_elapsed_ms=value['original_overall_deadline_elapsed_ms'],
   open_attempt_id=binding['open_attempt_id'],date_attempt_id=None,dispatch_claim_issued=False,input_attempted=False,
   shared_consumed_before=index,old_broker_ticket_cancelled_or_renewed=False,original_deadlines_extended=False,
   serialized_record_grants_authority=False),'ORDERED_UNCLAIMED_REJECTION')
  need(e['kind'] in ('pixels_changed','price_update_toast','target_row_occlusion')
   and all(digest(e[k]) for k in ('source_graph_sha256','source_window_set_sha256'))
   and integer(e['failed_elapsed_ms']) and e['failed_elapsed_ms']>=reads[index]['finished_elapsed_ms']
   and type(e['admitted']) is bool and type(e['old_child_retired']) is bool,'SEQUENCE_REJECTION_TYPE_AND_SOURCE')
  pixel=e['kind']=='pixels_changed'
  if pixel:
   aid=e['rejected_prepare_attempt_id'];oid=e['rejected_fresh_observation_id']
   need(match(UUID,aid) and aid not in aids and aid not in (binding['open_attempt_id'],binding['date_attempt_id'])
    and exact_id(oid) and oid not in seen and oid not in fresh_ids
    and all(digest(e[k]) for k in ('rejected_graph_sha256','rejected_window_set_sha256'))
    and e['source_reading_refusal'] is None and reads[index]['reading_sha256'] is not None,'SEQUENCE_DISTINCT_REJECTED_PREPARATIONS')
   aids.add(aid);fresh_ids.add(oid);p=e['pixel_rejection']
   rounded=type(p) is dict and p.get('pixel_freshness_scope')==ROUNDED_SCOPE
   panel=type(p) is dict and p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE)
   need(type(p) is dict and set(p)==PIXEL_REJECTION_FIELDS|(PANEL_REJECTION_KEYS if panel else set())
    |(ROUNDED_REJECTION_KEYS if rounded else set()),'CLOSED_SEQUENCE_PIXEL_FIELDS')
   if rounded:need(p.get('rounded_contour_verified') is True and type(p.get('calendar_rounded_scope')) is dict,'SEQUENCE_ROUNDED_REJECTED_SCOPE_PRESENT')
   exact_fields(p,dict(source_image_sha256=e['source_image_sha256'],source_pixels_sha256=e['source_pixels_sha256'],
    failed_elapsed_ms=e['failed_elapsed_ms'],old_ticket_deadline_elapsed_ms=e['old_ticket_deadline_elapsed_ms'],
    capture_drained=True,full_image_pixels_equal=False),'SEQUENCE_DRAINED_PRECLAIM_PIXEL_READ')
   need(exact_id(p['rejected_capture_id']) and p['rejected_capture_id'] not in seen|fresh_ids
    and match(UUID,p['preparation_id']) and all(digest(p[k]) for k in
     ('source_image_sha256','source_pixels_sha256','rejected_image_sha256','rejected_pixels_sha256'))
    and p['source_pixels_sha256']!=p['rejected_pixels_sha256'] and p['source_image_sha256']!=p['rejected_image_sha256'],
    'SEQUENCE_REAL_DIFFERENT_PIXELS')
   ks=('prepared_elapsed_ms','capture_requested_elapsed_ms','callback_elapsed_ms','failed_elapsed_ms','old_ticket_deadline_elapsed_ms','old_rpc_deadline_elapsed_ms')
   need(all(integer(p[k]) and p[k]>=0 for k in ks)
    and p['prepared_elapsed_ms']<=p['capture_requested_elapsed_ms']<=p['callback_elapsed_ms']<=p['failed_elapsed_ms']
    and p['callback_elapsed_ms']<p['old_ticket_deadline_elapsed_ms']<=min(p['prepared_elapsed_ms']+1500,p['old_rpc_deadline_elapsed_ms'])
    and p['old_rpc_deadline_elapsed_ms']<=value['original_overall_deadline_elapsed_ms'],'SEQUENCE_ORIGINAL_PIXEL_TICKET')
   if panel:
    need(type(p['calendar_panel']) is dict and p['calendar_panel'].get('schema')=='hepta.general-calendar-complete-panel.v1'
     and p['calendar_panel'].get('requested_date')==binding['requested_date']
     and all(digest(p[k]) for k in ('source_calendar_panel_pixels_sha256','rejected_calendar_panel_pixels_sha256'))
     and p['source_calendar_panel_pixels_sha256']!=p['rejected_calendar_panel_pixels_sha256'],'SEQUENCE_UNMASKED_PANEL_REJECTION')
  else:
   need(e['pixel_rejection'] is None and type(e['source_reading_refusal']) is dict
    and all(e[k] is None for k in ('rejected_prepare_attempt_id','rejected_fresh_observation_id',
      'rejected_graph_sha256','rejected_window_set_sha256','old_ticket_deadline_elapsed_ms'))
    and not e['old_child_retired'] and reads[index]['reading_sha256'] is None,'SEQUENCE_PRECHILD_REFUSAL')
  if e['admitted']:
   stage='pixels' if pixel else 'occlusion'
   need(stage not in admitted_stages,'SEQUENCE_ONE_REOBSERVATION_PER_STAGE');admitted_stages.add(stage)
   exact_fields(e,dict(shared_consumed_after=index+1,replacement_read_index=index+1,admission_error=None,old_child_retired=pixel),'SEQUENCE_CONSUMED_BEFORE_WAIT')
   need(index<2 and all(integer(e[k]) for k in ('admission_elapsed_ms','not_before_elapsed_ms','wait_started_elapsed_ms','wait_finished_elapsed_ms'))
    and e['failed_elapsed_ms']<=e['admission_elapsed_ms']<=e['wait_started_elapsed_ms']<=e['wait_finished_elapsed_ms']
    and e['not_before_elapsed_ms']==(e['old_ticket_deadline_elapsed_ms'] if pixel else e['admission_elapsed_ms']+250)
    and e['wait_finished_elapsed_ms']>=e['not_before_elapsed_ms']
    and value['original_overall_deadline_elapsed_ms']-e['wait_finished_elapsed_ms']>=1500,'SEQUENCE_ORIGINAL_WAIT_NO_RESET')
   if not pixel:need(value['original_overall_deadline_elapsed_ms']-e['admission_elapsed_ms']>=1750,'SEQUENCE_TOAST_ORIGINAL_MINIMUM')
  else:
   need(index==len(events)-1 and e['shared_consumed_after']==index and e['replacement_read_index'] is None
    and all(e[k] is None for k in ('admission_elapsed_ms','not_before_elapsed_ms','wait_started_elapsed_ms','wait_finished_elapsed_ms'))
    and type(e['admission_error']) is str and bool(e['admission_error']) and not e['old_child_retired'],'SEQUENCE_REFUSAL_NEVER_SCHEDULES_A_READ')
 need(c==sum(1 for e in events if e['admitted']),'SEQUENCE_EXACT_SHARED_CONSUMPTION')
 need(type(value['date_input_returned']) is bool and integer(value['input_attempts']) and 0<=value['input_attempts']<=2
  and (value['error'] is None or type(value['error']) is str),'SEQUENCE_TERMINAL_TYPES')
 selected=value['selected_read_index'];need(selected is None or integer(selected) and 0<=selected<len(reads),'SEQUENCE_SELECTED_READ_INDEX')
 end=value['original_overall_deadline_elapsed_ms']
 if events or value['date_input_returned']:
  need(integer(end) and 0<end<=min(binding['local_tool_deadline_elapsed_ms'],binding['original_work_deadline_elapsed_ms']),'SEQUENCE_ORIGINAL_OVERALL')
 else:need(integer(end) and end>=-1,'SEQUENCE_UNSTARTED_OVERALL')
 return value


def sequence_rejected_no_input_paths(binding,data):
 record=sequence_record(data,binding,True)
 if record is None:return []
 base='files/general-app-v1/'+binding['task_id']+'/';paths=[]
 for event in record['rejections']:
  aid=event['rejected_prepare_attempt_id']
  if aid is not None:paths += [base+'attempt-'+aid+'.'+k+'.json' for k in ('claim','result')]+[base+'visual-click-rpc-'+aid+'.json']
 return paths

def sequence_paths(binding,data):
 prefix='files/general-app-v1/'+binding['task_id']+'/calendar-tool-'+binding['grant_id']+'-'
 base='files/general-app-v1/'+binding['task_id']+'/'
 out=[prefix+'date-read-sequence.json'];record=sequence_record(data,binding,True)
 if record is None:return out
 for row in record['reads']:
  i=row['read_index'];oid=row['observation_id']
  out += [prefix+'date-read-'+str(i)+'.json',prefix+'date-read-'+str(i)+'-ocr-raw.json',
   base+'observation-'+oid+'.json',base+'observation-'+oid+'.png']
  if row['reading_sha256'] is not None:out.append(base+'visual-semantics-'+oid+'.json')
 for event in record['rejections']:
  if event['kind']=='pixels_changed':
   out += [base+'visual-prepare-rpc-'+event['rejected_prepare_attempt_id']+'.json',
    base+'observation-'+event['rejected_fresh_observation_id']+'.json',
    base+'visual-rejected-'+event['pixel_rejection']['rejected_capture_id']+'.png']
 out += sequence_rejected_no_input_paths(binding,data)
 need(len(out)==len(set(out)) and len(out)<=SEQUENCE_MAX_FILES and all(allowed_path(p,binding['task_id']) for p in out),'SEQUENCE_CLOSED_DERIVED_PATHS')
 return out

def sequence_rejection_wire(data,path,index,*keys):
 """Select one bounded original array token; hashes never use a re-encoding."""
 require_record(data,path);need(integer(index) and 0<=index<3,'SEQUENCE_REJECTION_WIRE_INDEX')
 rows=occlusion_array_wires(nested_wire(data,path,'rejections'));need(index<len(rows)<=3,'SEQUENCE_REJECTION_WIRE_BOUND')
 # The object parser sees only the selected original substring, not a fabricated receipt.
 return nested_wire({'files':{'original-substring':{'original_utf8':rows[index]}}},'original-substring',*keys)

def sequence_success_shape(record,binding):
 n=record['complete_reads_started'];c=record['shared_reobservations_consumed']
 need(record['error'] is None and record['date_input_returned'] is True and record['input_attempts']==2
  and match(UUID,binding.get('date_attempt_id')) and match(UUID,binding.get('open_attempt_id'))
  and binding['date_attempt_id']!=binding['open_attempt_id'] and 1<=n<=3
  and len(record['reads'])==n and c==len(record['rejections'])==n-1
  and record['selected_read_index']==n-1 and all(e['admitted'] for e in record['rejections']),
  'SEQUENCE_ONE_RETURNED_DATE_AFTER_BOUNDED_READS')

def verify_read_sequence(data,base,prefix,binding,identity,current,start,opening,opened,spec):
 record=sequence_record(data,binding);sequence_success_shape(record,binding)
 selected=record['selected_read_index'];end=record['original_overall_deadline_elapsed_ms'];all_reads=[]
 for index,reference in enumerate(record['reads']):
  name='date-read-'+str(index);value=sequence_complete_read(data,base,prefix,binding,spec,start,opening,opened,name)
  bundle=value['bundle'];source=value['source'];visual=value['visual'];ocr=value['ocr']
  exact_fields(bundle,dict(schema='hepta.general-calendar-complete-read.v1',sequence_read_index=index),'SEQUENCE_REAL_INDEXED_COMPLETE_READ')
  need(set(bundle)==SEQUENCE_BUNDLE_KEYS,'CLOSED_SEQUENCE_COMPLETE_READ_FIELDS')
  exact_fields(reference,dict(observation_id=source['observation_id'],image_sha256=visual['image_sha256'],
   pixels_sha256=visual['pixels_sha256'],complete_read_sha256=data['files'][prefix+name+'.json']['sha256'],
   reading_sha256=value['reading_sha'],started_elapsed_ms=source['started_elapsed_ms'],
   finished_elapsed_ms=source['finished_elapsed_ms']),'SEQUENCE_COMPLETE_READ_ORIGINAL_BYTES')
  raw_path=prefix+name+'-ocr-raw.json';require_ocr_raw(data,raw_path,binding,value)
  _,boxes,wire=occlusion_raw_projection(data,raw_path)
  need(same_json(boxes,ocr['boxes']) and sha(wire)==value['boxes_sha'],'SEQUENCE_COMPLETE_ORIGINAL_OCR_PROJECTION')
  if index:
   event=record['rejections'][index-1];old=all_reads[-1]
   need(source['started_elapsed_ms']>=event['wait_finished_elapsed_ms'] and source['finished_elapsed_ms']<end
    and end-source['started_elapsed_ms']>=1500 and ocr['returned_elapsed_ms']<end and ocr['deadline_elapsed_ms']<=end
    and source['window_id']==old['source']['window_id'] and visual['width']==old['visual']['width']
    and visual['height']==old['visual']['height'],'SEQUENCE_FRESH_COMPLETE_READ_AFTER_WAIT')
  all_reads.append(value)
 need(data['files'][prefix+'reading.json']['original_utf8']==data['files'][prefix+'date-read-'+str(selected)+'.json']['original_utf8']
  and same_json(current['bundle'],all_reads[selected]['bundle']),'SEQUENCE_FINAL_ALIAS_EXACT_BYTES')
 for index,event in enumerate(record['rejections']):
  old=all_reads[index];source=old['source'];visual=old['visual'];ocr=old['ocr']
  exact_fields(event,dict(source_graph_sha256=source['graph_sha256'],source_window_set_sha256=source['window_set_sha256']),'SEQUENCE_ACTUAL_REJECTED_AX')
  need(ocr['returned_elapsed_ms']<=event['failed_elapsed_ms']<end and end<=source['started_elapsed_ms']+90000,'SEQUENCE_REJECTION_ORIGINAL_FRAME_BUDGET')
  if event['kind']=='pixels_changed':
   p=event['pixel_rejection'];fresh=observed_record(data,base,event['rejected_fresh_observation_id'],binding)
   need(old['reading'] is not None and fresh['window_id']==source['window_id']
    and fresh['graph_sha256']==source['graph_sha256']==event['rejected_graph_sha256']
    and fresh['window_set_sha256']==source['window_set_sha256']==event['rejected_window_set_sha256']
    and ocr['returned_elapsed_ms']<=fresh['started_elapsed_ms']<=fresh['finished_elapsed_ms']<=p['prepared_elapsed_ms'],
    'SEQUENCE_SAME_COMPLETE_AX_BEFORE_PIXELS')
   path=base+'visual-rejected-'+p['rejected_capture_id']+'.png';require_png(data,path,p['rejected_image_sha256'],visual['width'],visual['height'])
   need(type(p['rejected_image_path']) is str and p['rejected_image_path'].endswith('/'+path),'SEQUENCE_REJECTED_FIXED_IMAGE_PATH')
   require_rejected_prepare(data,base,binding,identity,event,old,fresh,index)
   if p.get('pixel_freshness_scope') in (PANEL_SCOPE,ROUNDED_SCOPE):
    verify_pixels=verify_rounded_pixels if p['pixel_freshness_scope']==ROUNDED_SCOPE else verify_panel_pixels
    verify_pixels(data,old['image']['path'],path,visual,p['rejected_image_sha256'],p['calendar_panel']['panel_ltrb'][1],
     p['source_pixels_sha256'],p['rejected_pixels_sha256'],p['source_calendar_panel_pixels_sha256'],p['rejected_calendar_panel_pixels_sha256'],False)
   else:
    # Only the full decoded hash is used. The unused decoder top=1 panel hash
    # does not grant a new cropped or masked comparison domain.
    a=panel_png_pixels(data,old['image']['path'],visual['image_sha256'],visual['width'],visual['height'],1)
    b=panel_png_pixels(data,path,p['rejected_image_sha256'],visual['width'],visual['height'],1)
    need(a['full']==p['source_pixels_sha256'] and b['full']==p['rejected_pixels_sha256']
     and a['full']!=b['full'],'SEQUENCE_FULL_IMAGE_REJECTION_UNCHANGED')
   semantics=require_record(data,base+'visual-semantics-'+source['observation_id']+'.json')
   need(set(semantics)==set(ocr)|{'point_ax_restrictions','point_action_policy'}
    and same_json({k:v for k,v in semantics.items() if k not in ('point_ax_restrictions','point_action_policy')},ocr)
    and semantics.get('point_action_policy')=='ALLOW','SEQUENCE_ORIGINAL_REJECTED_POINT_POLICY')
   need(type(semantics.get('point_ax_restrictions')) is list
    and all(type(r) is dict and r.get('policy')=='ALLOW' and r.get('ordinary_policy') in ('ALLOW','CONFIRM')
     and type(r.get('closed_calendar_role_applied')) is bool for r in semantics['point_ax_restrictions']),
    'SEQUENCE_ORIGINAL_REJECTED_AX_POLICY')
  else:
   need(old['reading'] is None,'SEQUENCE_NO_CHILD_FOR_OCCLUSION')
   if index==0:need(end==min(event['failed_elapsed_ms']+26000,source['started_elapsed_ms']+90000,
    binding['local_tool_deadline_elapsed_ms'],binding['original_work_deadline_elapsed_ms']),'SEQUENCE_FIRST_FIXED_OCCLUSION_OVERALL')
   checker=verify_price_update_toast_refusal if event['kind']=='price_update_toast' else verify_occlusion_refusal
   checker(source,ocr['boxes'],event['source_reading_refusal'],spec['departure_date'],visual['width'],visual['height'])
 return record


def sequence_complete_read(data,base,prefix,binding,spec,start,opening,opened,name,bundle_replan=None,source_replan=None):
    open_id=binding['open_attempt_id']
    bundle=require_record(data,prefix+name+'.json');grant_snapshot(bundle.get('grant'),binding,open_id,None,bundle_replan)
    exact_fields(bundle,{'input_authority_granted':False,'historical_fixture_used':False},'ACTUAL_READING_DOMAIN')
    source=bundle.get('source');reading=bundle.get('reading');visual=bundle.get('visual');ocr=bundle.get('ocr')
    need(type(source) is dict and (reading is None or type(reading) is dict) and type(visual) is dict and type(ocr) is dict,'FULL_ORIGINAL_READING')
    source_saved=observed_record(data,base,source.get('observation_id'),binding)
    extras={'local_calendar_image_captured','calendar_visual_input','calendar_read_grant','calendar_image_sent_to_model'}
    need(set(source)==set(source_saved)|extras and same_json({k:v for k,v in source.items() if k not in extras},source_saved),'CALENDAR_SOURCE_ORIGINAL_BEFORE_IMAGE')
    exact_fields(source,{'local_calendar_image_captured':True,'calendar_image_sent_to_model':False,
        'image_captured':False,'calendar_visual_input':visual},'LOCAL_IMAGE_NOT_MODEL_INPUT')
    grant_snapshot(source['calendar_read_grant'],binding,open_id,None,source_replan)
    need(source['started_elapsed_ms']>=opened['finished_elapsed_ms'] and source['observation_id'] not in {start['observation_id'],opening['observation_id']},'FRESH_CALENDAR_AFTER_OPEN')
    exact_fields(visual,{'schema':'hepta.general-app-owned-visual-input.v1','task_id':binding['task_id'],
        'generation':binding['generation'],'owner_sha256':binding['owner_sha256'],'target_sha256':binding['target_sha256'],
        'observation_id':source['observation_id'],'display_id':binding['display_id'],'window_id':source['window_id'],
        'task_id_android':binding['task_id_android'],'graph_sha256':source['graph_sha256'],
        'window_set_sha256':source['window_set_sha256'],'full_display_image':True,'cropped':False,'resized':False,
        'complete_graph_rechecked_after_png':True,'window_owner_rechecked_after_png':True,'capture_callback_drained':True,
        'physical_display_input':False,'grants_coordinate_authority':False,'business_completion_verified':False,
        'capture_api':'AccessibilityService.takeScreenshot(owned_display_id)','system_timestamp_used_as_elapsed_freshness':False,
        'image_purpose':'local_calendar_ocr_only','image_sent_to_model':False,'calendar_read_grant_id':binding['grant_id']},'REAL_OWNED_SOURCE_IMAGE')
    grant_snapshot(visual.get('calendar_read_grant'),binding,open_id,None,source_replan)
    need(integer(visual.get('rotation')) and visual['rotation'] in range(4) and digest(visual.get('pixels_sha256')),'SOURCE_PIXEL_SEAL')
    image_path=base+'observation-'+source['observation_id']+'.png'
    image=require_png(data,image_path,visual['image_sha256'],visual['width'],visual['height'])
    need(visual.get('image_bytes')==image['bytes'] and visual.get('image_path','').endswith('/'+image_path),'SOURCE_IMAGE_FIXED_PATH')
    exact_fields(ocr,dict(OCR_EXPECTED,observation_id=source['observation_id'],image_sha256=visual['image_sha256'],width=visual['width'],height=visual['height']),'PHONE_OCR_PROVIDER')
    time_fields=('capture_requested_elapsed_ms','callback_elapsed_ms','persisted_elapsed_ms')
    need(all(integer(visual.get(k)) for k in time_fields) and all(integer(ocr.get(k)) for k in ('started_elapsed_ms','returned_elapsed_ms','deadline_elapsed_ms','ocr_elapsed_ms')),'OCR_CLOCKS')
    need(source['finished_elapsed_ms']<=visual['capture_requested_elapsed_ms']<=visual['callback_elapsed_ms']<=visual['persisted_elapsed_ms']
        <=ocr['started_elapsed_ms']<=ocr['returned_elapsed_ms']<ocr['deadline_elapsed_ms']<=binding['local_tool_deadline_elapsed_ms']
        and 0<=ocr['ocr_elapsed_ms']<=ocr['returned_elapsed_ms']-ocr['started_elapsed_ms']
        and ocr['deadline_elapsed_ms']<=ocr['started_elapsed_ms']+10000,'PHONE_CAPTURE_OCR_TIME')
    x,y=(None,None) if reading is None else verify_geometry(source,ocr,reading,spec['departure_date'])
    reading_sha=None if reading is None else sha(nested_wire(data,prefix+name+'.json','reading'));boxes_sha=sha(nested_wire(data,prefix+name+'.json','ocr','boxes'))
    return dict(bundle=bundle,source=source,reading=reading,visual=visual,ocr=ocr,x=x,y=y,reading_sha=reading_sha,boxes_sha=boxes_sha,image=image)

def require_panel_native_continuity_after_pair(actual, input_deadline):
    """Read completed input evidence; this function never grants or retries input."""
    continuity=actual.get('owned_window_continuity')
    exact_fields(continuity,{'schema':'hepta.general-app-owned-window-continuity.v1',
        'owned_projection_must_remain_exact':True,'complete_global_alias_checks_retained':True,
        'frame_age_renewed':False},'PANEL_NATIVE_CONTINUITY')
    need('first_refusal' in continuity,'PANEL_NATIVE_CONTINUITY_EXPLICIT_FIRST_REFUSAL')
    timing_keys=('first_refusal_callback_ordinal','first_refusal_received_elapsed_ms',
        'first_refusal_observed_elapsed_ms')
    if 'refusal_timing_schema' not in continuity:
        need(continuity.get('first_refusal') is None
            and not any(k in continuity for k in timing_keys)
            and 'refusal_timing_grants_dispatch' not in continuity
            and 'continuity_evidence_after_listener_drain' not in actual,
            'PANEL_NATIVE_CONTINUITY')
        return
    exact_fields(continuity,{'refusal_timing_schema':'hepta.general-app-window-refusal-timing.v1',
        'refusal_timing_grants_dispatch':False},'PANEL_NATIVE_CONTINUITY_TIMING_SCHEMA')
    exact_fields(actual,{'continuity_evidence_after_listener_drain':True,
        'accepted':True,'phase':'pair_returned_and_task_observed','replay_allowed':False,
        'physical_input':False,'atomic_compare_and_dispatch':False,'attempt_consumed':True},
        'PANEL_NATIVE_CONTINUITY_CLOSED_PAIR')
    need('first_failure' not in actual and 'listener_close_failure' not in actual,
        'PANEL_NATIVE_CONTINUITY_NATIVE_FAILURE')
    pair=actual.get('touch_pair')
    exact_fields(pair,{k:True for k in ('down_attempted','down_returned','down_accepted',
        'up_attempted','up_returned','up_accepted')},'PANEL_NATIVE_CONTINUITY_RETURNED_PAIR')
    exact_fields(pair,{'replay_allowed':False,'cancel_attempted':False,'second_down_attempted':False},
        'PANEL_NATIVE_CONTINUITY_NO_OTHER_INPUT')
    life=actual.get('listener_lifecycle')
    exact_fields(life,{'schema':'hepta.window-infos-listener-lifecycle.v1',
        'actual_boot_framework_required':True,'registration_attempted':True,'registration_returned':True,
        'retired':True,'retains_current_census':False,'unregister_attempted':True,
        'unregister_returned':True,'unregister_failed':False,'local_callbacks_drained':True,
        'callbacks_in_flight':0,'failure':None,'grants_dispatch':False,'input_attempts':0},
        'PANEL_NATIVE_CONTINUITY_DRAINED_LISTENER')
    counts=('callback_arrivals','callback_finishes','last_callback_finished_elapsed_ms',
        'retired_elapsed_ms','unregister_started_elapsed_ms','unregister_ended_elapsed_ms',
        'original_deadline_elapsed_ms')
    need(all(integer(life.get(k)) for k in counts)
        and life['callback_arrivals']==life['callback_finishes']>=1
        and integer(input_deadline) and life['original_deadline_elapsed_ms']==input_deadline,
        'PANEL_NATIVE_CONTINUITY_CALLBACK_ACCOUNTING')
    clocks=('down_entered_elapsed_ms','down_returned_elapsed_ms',
        'up_entered_elapsed_ms','up_returned_elapsed_ms','finished_elapsed_ms')
    need(all(integer(actual.get(k)) for k in clocks)
        and 0<=actual[clocks[0]]<=actual[clocks[1]]<=actual[clocks[2]]<=actual[clocks[3]]
        and actual[clocks[2]]<input_deadline
        and actual[clocks[3]]<=life['retired_elapsed_ms']<=life['unregister_started_elapsed_ms']
        <=life['unregister_ended_elapsed_ms']<=actual['finished_elapsed_ms'],
        'PANEL_NATIVE_CONTINUITY_ACTUAL_PAIR_CLOCKS')
    original=continuity.get('original_callback_ordinal')
    last=continuity.get('last_callback_ordinal')
    checked=continuity.get('subsequent_complete_callbacks_checked')
    channel=actual.get('channel_binding')
    need(type(channel) is dict and integer(channel.get('callback_ordinal'))
        and all(integer(v) for v in (original,last,checked))
        and original>=1 and original==channel.get('callback_ordinal')
        and original<=last<=life['callback_arrivals'] and 0<=checked<=life['callback_finishes']-original,
        'PANEL_NATIVE_CONTINUITY_ORIGINAL_ANCHOR')
    need(all(k in continuity for k in timing_keys),'PANEL_NATIVE_CONTINUITY_COMPLETE_TIMING')
    if continuity.get('first_refusal') is None:
        need(all(continuity[k] is None for k in timing_keys)
            and last==life['callback_arrivals'] and checked==life['callback_arrivals']-original,
            'PANEL_NATIVE_CONTINUITY_NULL_TIMING')
        return
    need(continuity['first_refusal']=='GENERAL_VISUAL_TARGET_IDENTITY_CHANGED'
        and all(integer(continuity[k]) for k in timing_keys),
        'PANEL_NATIVE_CONTINUITY_POST_UP_REASON')
    ordinal,received,observed=(continuity[k] for k in timing_keys)
    need(original<ordinal==life['callback_arrivals'] and last==ordinal-1
        and checked==ordinal-original-1
        and actual['up_returned_elapsed_ms']<received<=observed
        <=life['last_callback_finished_elapsed_ms']<=life['retired_elapsed_ms'],
        'PANEL_NATIVE_CONTINUITY_ONLY_AFTER_RETURNED_UP')


# Explicit typed continuation. Historical ordinary-model/calendar verification stays separate.
FLIGHT_QUERY_SCHEMA='hepta.general-flight-query-tool.v2'
FLIGHT_QUERY_CHILD='hepta.general-flight-query-child.v1'
FLIGHT_QUERY_KEYS={'schema','child','query_dispatched_once','query_attempt_id','query_receipt_sha256','query_effect',
 'result_reads','independent_result_verified','result_proof','error','input_attempts','new_model_rounds',
 'finished_elapsed_ms','automatic_retry','replay_allowed','business_goal_from_accepted_click','physical_input_count',
 'original_login_return_pending','login_return_source_observation_id'}
FLIGHT_QUERY_CHILD_KEYS={'schema','workflow_id','task_id','generation','owner_sha256','authorization_sha256',
 'target_sha256','package','display_id','window_id','task_id_android','parent_model_run_id','model_receipt_sha256',
 'raw_text_sha256','model_origin','source_observation_id','source_graph_sha256','source_window_set_sha256',
 'source_started_elapsed_ms','source_finished_elapsed_ms','query_node_id','query_node_path','query_node_label',
 'complete_form','ordinal','initial_action_attempts','initial_model_rounds','original_work_deadline_elapsed_ms',
 'original_read_deadline_elapsed_ms','began_elapsed_ms','actor_kind','model_issued','replay_allowed',
 'input_authority_from_serialized_record'}
def typed_flight_query(terminal):
 value=terminal.get('flight_query_tool_workflow')
 if value is None:return None
 need(type(value) is dict and set(value)==FLIGHT_QUERY_KEYS and value.get('schema')==FLIGHT_QUERY_SCHEMA,
  'TYPED_QUERY_CLOSED_TERMINAL')
 need(type(value.get('original_login_return_pending')) is bool,'TYPED_QUERY_HANDOFF_BOOLEAN')
 need((exact_id(value.get('login_return_source_observation_id')) if value['original_login_return_pending']
  else value.get('login_return_source_observation_id') is None),'TYPED_QUERY_HANDOFF_SOURCE')
 child=value.get('child')
 need(type(child) is dict and set(child)==FLIGHT_QUERY_CHILD_KEYS and child.get('schema')==FLIGHT_QUERY_CHILD,
  'TYPED_QUERY_CLOSED_CHILD')
 need(exact_id(child.get('workflow_id')) and exact_id(child.get('task_id')) and exact_id(child.get('parent_model_run_id'))
  and exact_id(child.get('source_observation_id')) and match(NODE,child.get('query_node_id'))
  and match(PATH,child.get('query_node_path')),'TYPED_QUERY_LINK_IDENTITIES')
 reads=value.get('result_reads')
 need(type(reads) is list and len(reads)<=12 and all(type(r) is dict and exact_id(r.get('observation_id')) for r in reads),
  'TYPED_QUERY_BOUNDED_READS')
 return value

_legacy_allowed_path=allowed_path
def allowed_path(path,task):
 if _legacy_allowed_path(path,task):return True
 prefix='files/general-app-v1/'+task+'/'
 return exact_id(task) and type(path) is str and path.startswith(prefix) and match(
  'flight-query-'+ID+r'-(?:plan|terminal)\.json',path[len(prefix):])

_legacy_paths_for=paths_for
def paths_for(terminal,task,data=None):
 paths=_legacy_paths_for(terminal,task,data)
 tool=typed_flight_query(terminal)
 if tool is None:return paths
 child=tool['child'];need(child['task_id']==task,'TYPED_QUERY_LINK_TASK')
 base='files/general-app-v1/'+task+'/'
 paths += [base+'flight-query-'+child['workflow_id']+'-'+k+'.json' for k in ('plan','terminal')]
 paths += [base+'observation-'+r['observation_id']+'.json' for r in tool['result_reads']]
 paths += [base+'observation-'+child['source_observation_id']+'.json']
 attempt=tool.get('query_attempt_id')
 if attempt is not None:
  need(match(UUID,attempt),'TYPED_QUERY_LINK_ATTEMPT')
  paths += [base+'attempt-'+attempt+'.'+k+'.json' for k in ('claim','result')]
 paths=list(dict.fromkeys(paths))
 need(len(paths)<=96 and all(allowed_path(p,task) for p in paths),'TYPED_QUERY_LINK_BOUNDS')
 return paths

def require_typed_native_scope(state,binding):
 profile=state.get('expected_profile')
 providers={'qwen3.5-4b-q4_0':'original_qwen_npu_search_callback',
  'lfm3-1.7b-qad-q4_0':'original_lfm3_npu_search_callback'}
 need(profile in providers and state.get('expected_compute')=='npu'
  and type(binding) is dict and binding.get('model_origin',{}).get('provider')==providers[profile],
  'TYPED_QUERY_NATIVE_SCOPE_ONLY')

def query_link_limit(terminal,binding):
 return 96 if typed_flight_query(terminal) is not None else linked_file_limit(binding)

def typed_query_step(data,binding,chain,terminal,step,source,fields,spec):
 tool=typed_flight_query(terminal);need(tool is not None,'TYPED_QUERY_REQUIRED')
 child=tool['child'];same_scope(child,binding);pending=tool['original_login_return_pending']
 exact_fields(tool,{'query_dispatched_once':True,'independent_result_verified':not pending,'error':None,
  'input_attempts':1,'new_model_rounds':0,'automatic_retry':False,'replay_allowed':False,
  'business_goal_from_accepted_click':False,'physical_input_count':0},'TYPED_QUERY_SUCCESS_IS_READBACK')
 exact_fields(child,{'package':PACKAGE,'display_id':binding['display_id'],'window_id':source['window_id'],
  'task_id_android':binding['task_id_android'],'parent_model_run_id':binding['parent_model_run_id'],
  'model_receipt_sha256':binding['model_receipt_sha256'],'raw_text_sha256':binding['raw_proposal_sha256'],
  'source_observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
  'source_window_set_sha256':source['window_set_sha256'],'source_started_elapsed_ms':source['started_elapsed_ms'],
  'source_finished_elapsed_ms':source['finished_elapsed_ms'],'query_node_id':fields['query_control']['id'],
  'query_node_path':fields['query_control']['path'],'query_node_label':'查询机票','ordinal':step['step'],
  'initial_action_attempts':binding['initial_action_attempts']+2,
  'initial_model_rounds':binding['initial_model_rounds'],'original_work_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms'],
  'actor_kind':'local_flight_query_tool','model_issued':False,'replay_allowed':False,
  'input_authority_from_serialized_record':False},'TYPED_QUERY_ORIGINAL_CHILD')
 exact_fields(step,{'actor_kind':'tool_workflow','model_issued':False,'model_run_id':binding['parent_model_run_id'],
  'observation_id':source['observation_id'],'flight_query_tool':tool,'effect':tool['query_effect']},
  'TYPED_QUERY_SESSION_JOIN')
 need(integer(child.get('began_elapsed_ms')) and integer(child.get('original_read_deadline_elapsed_ms'))
  and source['finished_elapsed_ms']<=child['began_elapsed_ms']<child['original_read_deadline_elapsed_ms']
  ==min(child['original_work_deadline_elapsed_ms'],child['began_elapsed_ms']+45000)
  and integer(tool.get('finished_elapsed_ms')) and child['began_elapsed_ms']<=tool['finished_elapsed_ms']
  <child['original_read_deadline_elapsed_ms'],'TYPED_QUERY_ORIGINAL_DEADLINE')
 origin=child['model_origin'];parent_origin=binding['model_origin']
 need(type(origin) is dict and set(origin)=={'schema','provider','task_id','owner_sha256','model_run_id',
  'model_receipt_sha256','raw_text_sha256','calendar_claimed','serialized_record_grants_authority','model_observed_image'},
  'TYPED_QUERY_CLOSED_ORIGIN')
 exact_fields(origin,{'schema':'hepta.general-search-origin-evidence.v1','provider':parent_origin['provider'],
  'task_id':binding['task_id'],'owner_sha256':binding['owner_sha256'],'model_run_id':binding['parent_model_run_id'],
  'model_receipt_sha256':binding['model_receipt_sha256'],'raw_text_sha256':binding['raw_proposal_sha256'],
  'calendar_claimed':True,'serialized_record_grants_authority':False,'model_observed_image':False},'TYPED_QUERY_RETAINED_ORIGIN')
 projection=calendar_open_projection(source,spec)
 exact_fields(child.get('complete_form'),{'fields':source['flight_result']['form'],
  'query_node_id':fields['query_control']['id'],'query_node_path':fields['query_control']['path'],
  'root_id':projection['form_root_node_id'],'root_path':projection['form_root_path'],
  'source_observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
  'source_window_set_sha256':source['window_set_sha256']},'TYPED_QUERY_COMPLETE_FORM')
 need(set(child['complete_form'])=={'fields','query_node_id','query_node_path','root_id','root_path',
  'source_observation_id','source_graph_sha256','source_window_set_sha256'},'TYPED_QUERY_FORM_FIELDS')
 exact_fields(source['flight_result'],{'form_parameters_match':True,'full_form_date_proven':True,
  'proved_form_date':spec['departure_date']},'TYPED_QUERY_PROVED_FIELDS')
 need(child['query_node_id'] in source.get('click_nodes',[])
  and source.get('action_policy',{}).get(child['query_node_id'])=='ordinary_local_navigation','TYPED_QUERY_OFFERED_CLICK')
 base='files/general-app-v1/'+binding['task_id']+'/';prefix=base+'flight-query-'+child['workflow_id']+'-'
 plan=require_record(data,prefix+'plan.json');stored=require_record(data,prefix+'terminal.json')
 need(same_json(stored,tool),'TYPED_QUERY_ORIGINAL_TOOL_TERMINAL')
 exact_fields(plan,{'schema':'hepta.general-flight-query-plan.v1','child':child,
  'maximum_input_attempts':1,'maximum_result_reads':12,'maximum_duration_ms':45000,
  'model_observed_image':False,'model_coordinates_used':False,'automatic_retry':False},'TYPED_QUERY_ORIGINAL_PLAN')
 need(set(plan)=={'schema','child','original_model_output','parameters','maximum_input_attempts',
  'maximum_result_reads','maximum_duration_ms','model_observed_image','model_coordinates_used','automatic_retry'},
  'TYPED_QUERY_PLAN_FIELDS')
 need(type(plan.get('original_model_output')) is str and sha(plan['original_model_output'])==binding['raw_proposal_sha256'],
  'TYPED_QUERY_ORIGINAL_RAW')
 flat_proposal(plan['original_model_output'],spec)
 need(same_json(plan['parameters'],strict_json(plan['original_model_output'])),'TYPED_QUERY_ORIGINAL_PARAMETERS')
 return tool

def typed_query_result_reads(data,binding,terminal,returned,query,spec):
 tool=typed_flight_query(terminal);child=tool['child'];base='files/general-app-v1/'+binding['task_id']+'/'
 reads=tool['result_reads'];need(1<=len(reads)<=12,'TYPED_QUERY_NEW_RESULT_REQUIRED')
 seen={child['source_observation_id'],returned['fresh_observation_id']}
 previous=returned['finished_elapsed_ms'];last=None
 for index,item in enumerate(reads):
  need(set(item)=={'observation_id','observation_sha256','started_elapsed_ms','finished_elapsed_ms',
   'graph_sha256','window_set_sha256','verified','reason'},'TYPED_QUERY_READ_FIELDS')
  oid=item['observation_id'];need(oid not in seen,'TYPED_QUERY_DISTINCT_READ')
  seen.add(oid);current=observed_record(data,base,oid,binding)
  need(data['files'][base+'observation-'+oid+'.json']['sha256']==item['observation_sha256'],'TYPED_QUERY_READ_SHA')
  exact_fields(current,{k:item[k] for k in ('observation_id','started_elapsed_ms','finished_elapsed_ms',
   'graph_sha256','window_set_sha256')},'TYPED_QUERY_READ_PIN')
  need(previous<=current['started_elapsed_ms']<=current['finished_elapsed_ms']<child['original_read_deadline_elapsed_ms'],
   'TYPED_QUERY_READ_ORDER')
  need(item['verified'] is (not tool['original_login_return_pending'] and index==len(reads)-1),
   'TYPED_QUERY_STOP_AT_FIRST_VERIFIED')
  exact_fields(current['flight_result'],{'verified':item['verified'],'reason':item['reason']},'TYPED_QUERY_READ_RESULT')
  need(same_json(current['flight_result'].get('query_proof'),query),'TYPED_QUERY_SAME_ORIGINAL_QUERY')
  if item['verified']:current_cards(current,current['flight_result'],spec,binding,query)
  previous=current['finished_elapsed_ms'];last=current
 need(previous<=tool['finished_elapsed_ms'] and same_json(tool['result_proof'],last['flight_result']),
  'TYPED_QUERY_TERMINAL_RESULT_JOIN')
 if tool['original_login_return_pending']:
  need(last['observation_id']==tool['login_return_source_observation_id']
   and last['flight_result'].get('reason')=='AUTHENTICATION_REQUIRED','TYPED_QUERY_ORIGINAL_LOGIN_DETOUR')
  back=login_return_layout(last)
  need(last.get('click_nodes')==[back['id']] and last.get('editable_nodes')==[]
   and last.get('action_policy',{}).get(back['id'])=='ordinary_local_navigation',
   'TYPED_QUERY_ORIGINAL_BACK_ONLY_OFFERED')
 return last

def validate_typed_flight_query(data,state,identity,owner,terminal,control):
    """Complete business proof only. All arguments and independent cleanup remain unchanged."""
    if terminal.get('grounding_rejections',[]) != []:
        need(_GROUNDING_READ is not None,'GROUNDING_READER_REQUIRED')
        _GROUNDING_READ.validate_grounding(data,state,identity,owner,terminal,control)
    need(type(data) is dict and type(terminal) is dict and type(control) is dict and type(identity) is dict,'PARENT_RECORDS')
    exact_fields(control,{'cleanup_known':True,'active':False,'target_verified':True},'ORIGINAL_INDEPENDENT_CLEANUP')
    exact_fields(terminal,{'schema':'hepta.general-app-task-terminal.v1','goal_verified':True,
        'model_reported_complete':False,'tool_workflow_complete':True,'cleanup_known':True,'error':None,
        'external_model_used':False,'physical_input_count':0,'notally_tool_workflow':None,'product_search_tool_workflow':None,'calculator_tool_workflow':None},'ORIGINAL_SUCCESSFUL_GENERAL_TERMINAL')
    need(data.get('active_present') is False and data.get('active_absence_bracketed') is True,'ORIGINAL_ACTIVE_ABSENCE_BRACKET')
    profile=state.get('expected_profile')
    is_native=profile in ('qwen3.5-4b-q4_0','lfm3-1.7b-qad-q4_0')
    need(type(profile) is str and is_native and state.get('expected_compute')=='npu',
        'TYPED_QUERY_NATIVE_SCOPE_ONLY')
    need(same_json(data.get('runtime'),{'schema':'hepta.local-runtime.v2','model_profile':profile,
        'compute':'npu' if is_native else 'gpu','context_tokens':8192 if is_native else PROFILE_CONTEXTS[profile],'threads':4}),'ORIGINAL_RUNTIME')
    task=state.get('general_task_id');binding=terminal.get('calendar_read_grant')
    need(native_flight(binding)==is_native,'CLOSED_SELECTED_SEARCH_ORIGIN')
    require_typed_native_scope(state,binding)
    need(exact_id(task) and type(binding) is dict and exact_id(binding.get('grant_id')),'ONE_ORIGINAL_CALENDAR_GRANT')
    install=exact_target(identity['target_wire'],identity);journal=identity['raw_journal'];target=identity['target']
    new_sequence=sequence_grant(binding)
    expected={'schema':READ_GRANT_V3 if new_sequence else 'hepta.general-calendar-read-grant-evidence.v1','task_id':task,'owner':state['instruction'],
        'owner_sha256':state['instruction_sha256'],'generation':identity['generation'],'target_sha256':target['wire_bytes_sha256'],
        'authorization_sha256':journal['authorization_sha256'],'owner_uid':10481,'target_uid':target['uid'],
        'display_id':identity['display_id'],'runtime_generation':terminal['runtime_generation'],
        'runtime_config_sha256':owner['runtime_config_sha256'],'original_work_deadline_elapsed_ms':journal['expires_elapsed_ms']-30000,
        'maximum_input_attempts':2,'screenshot_purpose':'local_calendar_ocr_only','model_observed_image':False,
        'native_authority_created':False,'deserialization_can_recreate_grant':False}
    exact_fields(binding,expected,'ORIGINAL_GRANT_IDENTITY')
    need(match(UUID,binding['generation']) and exact_id(binding.get('runtime_generation')) and exact_id(binding.get('parent_model_run_id'))
        and exact_id(binding.get('initial_observation_id')) and digest(binding.get('model_receipt_sha256'))
        and digest(binding.get('raw_proposal_sha256')) and match(UUID,binding.get('task_token_id'))
        and all(integer(binding.get(k)) and binding[k]>0 for k in ('display_id','task_id_android','parent_task_id','local_tool_deadline_elapsed_ms','first_history_step','initial_model_rounds'))
        and binding['display_id']>1 and binding['task_id_android']!=binding['parent_task_id']
        and integer(binding.get('initial_action_attempts')) and binding['initial_action_attempts']>=0
        and binding['local_tool_deadline_elapsed_ms']<=binding['original_work_deadline_elapsed_ms'],'GRANT_BOUNDED_VALUES')
    exact_fields(owner,{'owner':state['instruction'],'model_profile':profile,'compute':'npu' if is_native else 'gpu','runtime_generation':binding['runtime_generation']},'OWNER_RUNTIME')
    need(sha(state['instruction'])==state['instruction_sha256']
        and state['start_settings']['files']['runtime']['sha256']==binding['runtime_config_sha256'],'ORIGINAL_OWNER_CONFIG')
    paths=paths_for(terminal,task,data)
    native_paths=[] if not is_native else _NATIVE_RECEIPTS.native_paths(data,state,terminal,native_receipt_runs(terminal,task,data))
    need(len(paths)+len(native_paths)<=96 and sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths+native_paths)<=MAX_LINKED_BYTES,'ALL_LINKED_NATIVE_BOUNDS')
    need(len(paths)<=96 and sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths)<=MAX_LINKED_BYTES,'COMPLETE_LINKED_BOUNDS')
    absent=rejected_no_input_paths(binding,data)
    if absent:
        seen_absent=data.get('flight_linked_absent')
        need(type(seen_absent) is list and len(seen_absent)==len(set(seen_absent))
            and set(seen_absent)==set(absent) and not any(p in data.get('files',{}) for p in absent),
            'REJECTED_ATTEMPT_ORIGINAL_FILES_ABSENT')
    for p in paths:
        need(allowed_path(p,task),'EXACT_SAME_TASK_PATH')
        if p not in absent and not binary_path(p):require_record(data,p)
    base='files/general-app-v1/'+task+'/';prefix=base+'calendar-tool-'+binding['grant_id']+'-'
    plan=require_record(data,prefix+'plan.json')
    exact_fields(plan,{'schema':'hepta.general-calendar-tool-plan.v1','model_decisions':1,'model_coordinates_used':False,
        'maximum_input_attempts':2,'model_observed_image':False,'external_model_used':False,
        'ordinary_session_loop_integration_enabled':True},'ORIGINAL_ONE_MODEL_PLAN')
    grant_snapshot(plan.get('grant'),binding,None,None)
    raw,spec,parent_request,parent_response=original_model(data,state,binding,plan)
    original_typed_search(data,state,binding,raw)
    need(binding['requested_date']==spec['departure_date'],'OWNER_PROPOSAL_REQUESTED_DATE')
    cleanup=terminal.get('model_cleanup')
    exact_fields(cleanup,{'task_id':task,'generation':parent_request['worker_generation'],'cleanup_known':True,
        'process_started':True,'process_exit_observed':True,'receipt_valid':True},'ORIGINAL_MODEL_CLEANUP_SAME_WORKER')
    need(integer(cleanup.get('exit_code')) and digest(cleanup.get('receipt_sha256')),'ORIGINAL_MODEL_CLEANUP_RECEIPT')
    chain=calendar_chain(data,state,identity,binding,terminal,spec)
    need(completed_time(parent_response)<=chain['start']['started_elapsed_ms']
        <binding['local_tool_deadline_elapsed_ms'],'MODEL_PROPOSAL_BEFORE_FRESH_FORM')
    steps=actual_loop_rows(terminal)
    local=[row for row in steps if row.get('calendar_grant') is not None]
    need(len(local)==1,'ONE_CALENDAR_LOOP_CALL')
    exact_fields(local[0],{'step':binding['first_history_step'],'maximum_history_slots':2,'actor_kind':'tool_workflow',
        'model_issued':False,'calendar_date_tool':chain['readback'],'calendar_grant':binding},'ORIGINAL_SESSION_CALENDAR_JOIN')
    need(not any(row['step']==binding['first_history_step']+1 for row in steps),'TWO_ORIGINAL_HISTORY_SLOTS_NOT_DOUBLE_COUNTED')
    arrival_proof=_arrival_validate(data,state,identity,owner,terminal,control,binding,spec,parent_response,chain['start'])
    before_inputs=sum(1 for row in steps if row['step']<binding['first_history_step'] and type(row.get('effect')) is dict and row['effect'].get('dispatch_attempted') is True)
    normal_inputs=sum(1 for row in steps if type(row.get('effect')) is dict and row['effect'].get('dispatch_attempted') is True)
    if arrival_proof is not None:
        before_inputs+=arrival_proof['before_calendar_input_attempts']
        normal_inputs+=arrival_proof['verified_input_attempts']
    need(before_inputs==binding['initial_action_attempts'] and terminal.get('action_attempts')==normal_inputs+2,'ACTUAL_RELATIVE_INPUT_COUNTS')
    need(integer(terminal.get('model_rounds')) and integer(terminal.get('max_model_rounds'))
        and binding['initial_model_rounds']==terminal['model_rounds']<=terminal['max_model_rounds']
        and terminal['action_attempts']<=terminal['max_model_rounds'],'ORIGINAL_MODEL_AND_ACTION_BUDGETS')
    query,query_return,query_step=query_chain(data,state,identity,binding,chain,terminal,parent_request,parent_response,spec)
    post=[row for row in steps if row['step']>binding['first_history_step']]
    need(len(post)==1 and post[0] is query_step and query_step is steps[-1]
        and terminal.get('model_summary') is None,'ONE_TYPED_QUERY_THEN_RESULT_READS')
    tool=typed_flight_query(terminal)
    need(terminal['model_rounds']==tool['child']['initial_model_rounds']
        and terminal['action_attempts']==tool['child']['initial_action_attempts']+1,'TYPED_QUERY_NO_NEW_MODEL_OR_EXTRA_INPUT')
    result_read=typed_query_result_reads(data,binding,terminal,query_return,query,spec)
    final=observed_record(data,base,terminal.get('last_observation_id'),binding)
    need(final['observation_id'] not in {r['observation_id'] for r in tool['result_reads']}
        and final['started_elapsed_ms']>=tool['finished_elapsed_ms']
        and final['started_elapsed_ms']>=query_return['finished_elapsed_ms'],'TYPED_QUERY_INDEPENDENT_FINAL_READ')
    need(digest(terminal.get('last_observation_sha256')) and terminal['last_observation_sha256']
        ==data['files'][base+'observation-'+final['observation_id']+'.json']['sha256'],'FINAL_ORIGINAL_OBSERVATION_SHA_JOIN')
    year=query.get('year_proof');nested=dict(chain['readback'])
    nested.pop('flight_year_proof_sha256',None);nested['existing_flight_progress_year_proof_updated']=False
    exact_fields(year,{'kind':'actual_local_calendar_selection_and_fresh_form','calendar_readback':nested,
        'proved_form_date':spec['departure_date'],'year_from_owner_or_model':False},'ACTUAL_LOCAL_SELECTION_YEAR_CHAIN')
    need(set(year)=={'kind','calendar_readback','proved_form_date','year_from_owner_or_model'},'CLOSED_YEAR_PROOF')
    final_path=base+'observation-'+final['observation_id']+'.json'
    need(chain['readback']['flight_year_proof_sha256']==sha(nested_wire(data,final_path,'flight_result','query_proof','year_proof')),
        'EXACT_PRE_UPDATE_YEAR_PROOF_WIRE')
    cards=current_cards(final,terminal['result_proof'],spec,binding,query)
    current_cards(result_read,result_read['flight_result'],spec,binding,query)
    result={'schema':'hepta.controller-typed-flight-query-proof.v1','verified':True,'task_id':task,
        'calendar_grant_id':binding['grant_id'],'flight_query_workflow_id':tool['child']['workflow_id'],
        'parent_model_run_id':binding['parent_model_run_id'],'parent_model_receipt_sha256':binding['model_receipt_sha256'],
        'worker_generation':parent_request['worker_generation'],'actual_open_attempt_id':binding['open_attempt_id'],
        'actual_date_attempt_id':binding['date_attempt_id'],'actual_query_attempt_id':query['actual_query_attempt_id'],
        'query_receipt_sha256':query['actual_query_receipt_sha256'],'original_owner_sha256':state['instruction_sha256'],
        'year_source':'actual_local_calendar_selection_and_fresh_form','date':spec['departure_date'],
        'from':spec['from'],'to':spec['to'],'current_visible_cards':cards,'target_installation':install,
        'source_image':chain['source_image'],'fresh_image':chain['fresh_image'],'phone_local_ocr_evidence_joined':True,
        'host_ocr_executed':False,'historical_fixture_used':False,'model_observed_image':False,
        'model_self_report_used_as_proof':False,'new_model_decision_for_query':False,
        'original_cleanup_independently_verified':True,'cleanup_rewritten':False,'business_counts_rewritten':False,
        'grants_input_authority':False,'availability_or_checkout_price_verified':False,
        'all_result_pages_exhausted':False,'native_hardware_execution_independently_verified':False,
        'linked_original_files':[{'path':p,'sha256':data['files'][p]['sha256'],'bytes':data['files'][p]['bytes']}
            for p in paths+native_paths if p not in absent]}
    if arrival_proof is not None:result['arrival_city_workflow_proof']=arrival_proof
    return result


# Arrival is an additional read-only proof; original calendar/query checks stay.
_ARRIVAL_PROOF = None
def configure_arrival(reader):
    global _ARRIVAL_PROOF
    need(_ARRIVAL_PROOF is None and all(callable(getattr(reader,k,None))
        for k in ('mentioned','paths_for','allowed_path','validate','load_inputs')),
        'FIXED_ARRIVAL_READER')
    _ARRIVAL_PROOF = reader

def _arrival_validate(data,state,identity,owner,terminal,control,binding,spec,parent_response,calendar_start):
    if _ARRIVAL_PROOF is None:
        need(terminal.get('flight_city_tool_workflow') is None
            and not any(type(r) is dict and r.get('flight_city_tool') is not None for r in terminal.get('steps',[])),
            'ARRIVAL_READER_NOT_BOUND')
        return None
    return _ARRIVAL_PROOF.validate(globals(),data,state,identity,owner,terminal,control,
                                  binding,spec,parent_response,calendar_start)

_arrival_original_applies = applies
def applies(terminal):
    return _arrival_original_applies(terminal) or (_ARRIVAL_PROOF is not None and _ARRIVAL_PROOF.mentioned(terminal))

_arrival_original_allowed_path = allowed_path
def allowed_path(path,task):
    return _arrival_original_allowed_path(path,task) or (_ARRIVAL_PROOF is not None and _ARRIVAL_PROOF.allowed_path(path,task))

_arrival_original_paths_for = paths_for
def paths_for(terminal,task,data=None):
    if _ARRIVAL_PROOF is None or not _ARRIVAL_PROOF.mentioned(terminal):
        return _arrival_original_paths_for(terminal,task,data)
    paths = (_arrival_original_paths_for(terminal,task,data)
             if _arrival_original_applies(terminal) else [])
    paths += _ARRIVAL_PROOF.paths_for(globals(),terminal,task,data)
    paths = list(dict.fromkeys(paths))
    need(len(paths)<=96 and all(allowed_path(p,task) for p in paths),'ARRIVAL_COMPLETE_LINK_BOUND')
    return paths

_legacy_validate=validate
def validate(data,state,identity,owner,terminal,control):
 tool=typed_flight_query(terminal)
 if tool is None:return _legacy_validate(data,state,identity,owner,terminal,control)
 binding=terminal.get('calendar_read_grant');require_typed_native_scope(state,binding)
 if not tool['original_login_return_pending']:
  return validate_typed_flight_query(data,state,identity,owner,terminal,control)
 need(type(terminal.get('result_proof')) is dict
  and terminal['result_proof'].get('query_login_return') is not None,'TYPED_QUERY_HANDOFF_NOT_BUSINESS_SUCCESS')
 proof=_legacy_validate(data,state,identity,owner,terminal,control)
 exact_fields(proof,{'query_login_return_verified':True,'original_query_preserved_after_return':True,
  'query_replayed_after_return':False},'TYPED_QUERY_ORIGINAL_RETURN_AND_FINAL_READ_REQUIRED')
 query=terminal['result_proof']['query_proof'];base='files/general-app-v1/'+binding['task_id']+'/'
 returned=require_record(data,base+'attempt-'+query['actual_query_attempt_id']+'.result.json')
 need(data['files'][base+'attempt-'+query['actual_query_attempt_id']+'.result.json']['sha256']
  ==query['actual_query_receipt_sha256'],'TYPED_QUERY_ORIGINAL_RETURN_SHA')
 typed_query_result_reads(data,binding,terminal,returned,query,owner_spec(state['instruction']))
 link=login_return_link(terminal['result_proof'],binding['task_id'])
 source=observed_record(data,base,link['preparation']['source_observation_id'],binding)
 need(source['observation_id']!=tool['login_return_source_observation_id']
  and source['started_elapsed_ms']>=tool['finished_elapsed_ms'],'TYPED_QUERY_NEW_ORIGINAL_LOGIN_RETURN_OBSERVATION')
 proof.update(typed_query_workflow_id=tool['child']['workflow_id'],new_model_decision_for_query=False,
  original_model_selected_guest_return_preserved=True,typed_query_handoff_was_not_business_success=True)
 return proof
