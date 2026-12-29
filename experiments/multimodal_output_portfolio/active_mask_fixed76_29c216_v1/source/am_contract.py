"""Fixed source-only active-set qualification; no model execution on import."""
from fractions import Fraction
PROFILE = "ndu.local-raw-flow.real-active-mask.qualification.v1"
KEY = "ndu-active-mask-fixed76-29c21622-v1"
ROOT = "/home/qian-qi/work/ndu-active-mask-fixed76-29c21622-v1"
SOURCE_ROOT=ROOT+"/source_package"
OUTPUT_ROOT=ROOT+"/first_qualification_v1"
JOINT_SOURCE = "a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4"
PAIRED_SOURCE = "aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe"
SHAPES=((64,257),(3072,),(16000,),(12288,))
STATE_NAMES=("boundary","active","age","escape")
STATE_SHAPES=((1,8),(1,8,40),(1,8,8),(1,8))
WIDTHS=(376,768,8000,6144)
SELECTED_COUNTS=(4,768,8000,6144)
GENERATOR_NAMES=("T_weight","T_bias","I_weight","I_bias","A_weight","A_bias","V_weight","V_bias")
GAIN_CENTER=(1/8,3/16,1/4,7/16)
GAIN_MIN,GAIN_MAX=1/64,63/64
DURATION_MIN,DURATION_MAX=3/4,5/4
STEP,DIRECTION_SCALE=2.0**-15,2.0**-6
FD_ATOL,FD_RTOL=2.0**-18,2.0**-8
FD_MASKS=(5,10)
GROUPS=("generator","gain","duration","physical","raw_output")
WORK_KEYS=("candidate_blocks","text_selected_slots","numeric_selected_coordinates",
 "candidate_multiply","candidate_add","candidate_tanh","gain_multiply","exp","expm1",
 "flow_multiply","flow_add","flow_tanh","candidate_vjp","readout_vjp",
 "finish_compose","finish_serialize","finish_decode","finish_visible_check")
PRICE=Fraction(1,2000)
# These are independent new limits, not the old 540 s / 288 MiB profile.
MATH_WALL,CLOSE_WALL,TOTAL_WALL=3600,600,4200
NORMAL_WALL=4500
CPU=(3900,4200)
ADDRESS_SPACE=3<<30
SOURCE_CAP=32<<20
FILE_CAP=64<<20
META_CAP=32<<20
RUN_META_CAP=32<<20
ARCHIVE_REPORT_CAP=32<<20
RECEIPT_CAP=2<<20
EVIDENCE_CAP=12<<30
RAW_CAP=(11<<30)+(512<<20)
ARCHIVE_CAP=13<<30
FREE_DISK=32<<30
MAX_ENTRIES=8192
MAX_FILES=100000
STENCIL_NODE_CAP=64<<20
SKELETON_NODE_CAP=8<<30
GRAPH_NODE_CAP=2<<20
GRAPH_POOL_WORD_CAP=32<<20
GRAPH_PART_CAP=8
GRAPH_DENSE_INSTANCE_CAP=128
GRAPH_DENSE_WORD_CAP=1<<20
GRAPH_STENCIL_INSTANCE_CAP=16
SUCCESS_CAPTURE_BOUND=4096
SELECTED_NPY_CAP=14<<20
BASELINE_VM_CAP=1<<30
LOG_CAP=8<<20
READER_CPU=(3300,3500)
READER_WALL=3600
READER_OUTPUT_CAP=128<<20
READER_RETAINED_HEAP_CAP=512<<20
READER_RETAINED_NODE_CAP=2<<20

def active_modes(mask):
    if type(mask) is not int or not 0<=mask<16:raise TypeError("Exact four-bit mask, not bool")
    return tuple(m for m in range(4) if mask & (1<<m))

def work(**kw):
    if set(kw)-set(WORK_KEYS) or any(type(x) is not int or x<0 for x in kw.values()):
        raise ValueError("Complete nonnegative integer work")
    return {k:kw.get(k,0) for k in WORK_KEYS}

def forward_work(mask):
    r=work()
    for m in active_modes(mask):
        n=WIDTHS[m];r["candidate_blocks"]+=1
        if m==0:
            r["text_selected_slots"]+=4;r["candidate_multiply"]+=6392;r["candidate_add"]+=6392
        else:
            r["numeric_selected_coordinates"]+=n;r["candidate_multiply"]+=19*n
            r["candidate_add"]+=20*n;r["candidate_tanh"]+=n;r["flow_tanh"]+=n
        r["gain_multiply"]+=1;r["exp"]+=1;r["expm1"]+=1
        r["flow_multiply"]+=n;r["flow_add"]+=2*n
    return r

def reverse_work(mask):
    a=active_modes(mask)
    return work(candidate_vjp=len(a),readout_vjp=int(bool(a)))

def add(*vectors):
    for v in vectors:
        if type(v) is not dict or set(v)!=set(WORK_KEYS):raise ValueError("Full work dimensions")
        work(**v)
    return {k:sum(v[k] for v in vectors) for k in WORK_KEYS}

def subtract(before,charge):
    add(before,charge)
    if any(before[k]<charge[k] for k in WORK_KEYS):raise ValueError("Insufficient whole-mask work before entry")
    return {k:before[k]-charge[k] for k in WORK_KEYS}

def cash(mask):
    return PRICE*len(active_modes(mask))

def matrix():
    return {"rows":2,"center_masks":list(range(16)),"fd_masks":list(FD_MASKS),"groups":list(GROUPS),
      "forward":76,"reverse":32,"candidate":152,"candidate_pb":64,"readout_pb":30,
      "exp":152,"expm1":152,"fd_comparisons":20,"inactive_owner_comparisons":4,
      "inputs_recorder":65,"checkpoint_recorder":61,"warmup_recorder_each":44,
      "warmup_candidates":10,"warmup_q_ticks":32,"warmup_composed":4,
      "physical_endpoint_composed":8,"new_encoder":0,"native":0,"new_target":0,
      "public_input_decodes":8,"hard_emit_decode":0,
      "epsilon":STEP,"atol":FD_ATOL,"rtol":FD_RTOL,"seed_per_center_row":1.0}

def resource_contract():
    return {"wall_seconds":{"math":MATH_WALL,"close":CLOSE_WALL,"absolute_total":TOTAL_WALL},
      "cpu_soft_hard":list(CPU),"address_space_bytes":ADDRESS_SPACE,"cpu_quota_percent":100,
      "typed_evidence_bytes":EVIDENCE_CAP,"unique_raw_blob_bytes":RAW_CAP,
      "archive_bytes":ARCHIVE_CAP,"control_metadata_bytes":META_CAP,
      "source_packet_bytes":SOURCE_CAP,"one_file_bytes":FILE_CAP,"max_entries":MAX_ENTRIES,
      "max_files":MAX_FILES,"projected_node_bytes_per_graph":GRAPH_NODE_CAP,
      "graph_pool_word_bytes":GRAPH_POOL_WORD_CAP,"graph_parts":GRAPH_PART_CAP,
      "graph_dense_instances":GRAPH_DENSE_INSTANCE_CAP,"graph_stencil_instances":GRAPH_STENCIL_INSTANCE_CAP,
      "graph_dense_scalar_words":GRAPH_DENSE_WORD_CAP,
      "successful_capture_bound":SUCCESS_CAPTURE_BOUND,
      "all_stencil_node_bytes":STENCIL_NODE_CAP,"all_skeleton_node_bytes":SKELETON_NODE_CAP,
      "free_disk_before_entry":FREE_DISK,"max_log_bytes_per_stream":LOG_CAP,
      "reader":{"wall_seconds":READER_WALL,"cpu_soft_hard":list(READER_CPU),
                "address_space_bytes":ADDRESS_SPACE,"output_bytes":READER_OUTPUT_CAP,
                "retained_projection_heap_bytes":READER_RETAINED_HEAP_CAP,
                "retained_projection_nodes":READER_RETAINED_NODE_CAP},
      "limits_not_measured_consumption":True,"no_automatic_retry":True,
      "cloud_artifact_32_or_96MiB_admitted":False,"actual_bindings_must_be_root_filled":True}

