"""Independent exact reception of the fixed root subset TV producer.
Reads immutable bytes only; no producer/project import, solver, R, inverse or model.
The zero support conclusion is established from all actual repaired multipliers.
ROOT alone launches this fixed receiver after source and contract review.
"""
import hashlib, io, json, os, re, resource, signal, stat, sys, time, zipfile
from fractions import Fraction as F
from pathlib import Path
from itertools import combinations

SCHEMA = "hepta.root-subset-tv-independent.v1"
FIXED = {"bundle":[670503,"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"],"matrix":[378114,"1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7"],"audit_report":[99403,"3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab"],"audit_final":[467,"3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695"],"transport_system":[520628,"73166d9b485a0954e73d538d1ca389316e21da1642d20edee484b499023ad8c6"],"upper_normal":[11707,"d96a969ae5b3dd7b0ea414d736585eea81fc463eebd106b64129dce96a7a78fb"],"upper_result":[66602,"c253c1f6f0567befa0845d8fafd3ccd7c3b111408fc31737178945b7a8e093d5"],"strict_normal":[10497,"5012bdfcc9ec413773de718760466143449d08c0599c6caaa0d7b85e92b1bd38"],"strict_result":[26878,"6ad69ebb490b26580f4371c2dfe88fd3a0c146b4a6a387e5e5070485fb237464"],"transport_normal":[7165,"44ea71ca84995193d77c63dcea0cc3b5560852f995865bb2708ae5cc6aa0f48c"],"root_floors":[3196,"cee8061b6bb0bdc9b147e75ab7953c4c4646b270f883dd5d5cb34639547c13ce"],"subset_theory":[11637,"4c36252b349c92d676fd2dc0f75940f027e5876c66d6cc0d7e762f762158a7b7"],"subset_adapter":[7142,"4b4e954c8a1a919c18ba14e4071f9dfe62f0c9ad8500b53caf51c4aea40e6c76"],"producer_source":[42941,"c1890165eaaf85d1b1dc693d70ceea750b8d016b0d2f609a267094c05d466b76"],"producer_input":[6889,"aa9143d65c431c912dcedcca315c63feb4931ef886665c7daffa0394c602a3de"],"producer_process":[3826,"67841de3276b6e89aded990b0d532411f2c47c7753903c0e89b83c8fafb17311"],"producer_execution":[2192,"f05af101010fcf8dadced3d7638ddc82917c6177fff1c30eaa60682faa5b50fd"],"producer_preflight":[1210,"385047e1f0171359fecdf03c7849fb8f1bf0b568715a6c2ddf9b31fd5de65cdc"],"producer:ADMISSION.json":[6137,"6127701b8ed96904b2d22e069972edc753232756cb057316528398252614db6e"],"producer:CERTIFICATES.json":[111894,"d1024fc4a11c95a80765bf0d9dcc927a4ee246381f634404843d5823421b6c82"],"producer:LOWER.json":[24375,"1fed51958a1d3bbb089ec3ddaa03a091272ac39973a3a5e582b51e983a7b40f0"],"producer:LP_SYSTEM.json":[717370,"4e2ce8cebbabeb414d2f4d8a3ae6265314aa983d55f00c3743457d83d83bc2a6"],"producer:MANIFEST.json":[869,"c9c2d051638a2b9e685fe01478fe6923540a75c310b44e4c90ce67c6ff8e3405"],"producer:NUMERICAL.json":[164414,"f254034779920f7ad4a27623fc3852e3f76b0c58162d0b94f1b6ffc88cf85706"],"producer:RECEIPT.json":[1930,"c6c959d4aa9ca26aac2dd3bf4a89545dc9f088d694c2ffd60060f9d9c0502722"],"producer:RESULT.json":[13544,"f96aa5618fae943ae125538deccc5ded6fdc89ea7b5d5beca060e7251efaed1c"]}
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
MODES = ("text", "image", "audio", "video")
PRODUCER_STATUS = "COMPLETE_ROOT_SUBSET_TV_SINGLE_LP_AND_EXACT_DUAL"
PRODUCER_NAMES = ("ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "LOWER.json",
                  "CERTIFICATES.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json")
OUTPUTS = ("ADMISSION.json", "MATRIX_CHECK.json", "DUAL_CHECK.json", "ZERO_SUPPORT_CHECK.json",
           "GAPS_CHECK.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json")
CAPS = {"archive_members": 16, "physical_nodes": 72, "physical_leaves": 584,
        "base_rows": 2344, "old_LP_rows": 3856, "candidate_rows": 4416,
        "retained_E": 232, "retained_base_F": 2112, "retained_lifted_F": 3624,
        "flow_rows": 72, "quality_rows": 32, "root_words": 128, "root_pairs": 28,
        "distance_terms": 448, "old_singleton_rows": 280, "new_subset_rows": 560,
        "unit_upper_rows": 424, "dyadic_marginals": 4416, "auxiliary_hex_values": 4841,
        "scaled_columns": 424, "repair_columns": 848, "dropped_columns": 424,
        "dropped_multipliers": 560, "retained_nonnegative_z": 3624,
        "reused_rho_values": 8, "profile_links": 3, "gap_cases": 9,
        "solver_calls": 0, "new_R_calls": 0, "new_inverse_calls": 0,
        "model_calls": 0, "new_variance_cases": 0, "project_imports": 0}
COUNTS = {"checks": 0, "rounding_requests": 0, **dict.fromkeys(CAPS, 0)}
ROUND_CACHE = {}
READS = {}
WRITTEN = []
OBSERVED = {}
N = 424
Q = 1 << 32
START = time.monotonic()
CPU0 = time.process_time()
UNSEALED = False

class Rejected(Exception):
    pass

class Limited(Exception):
    pass

def need(ok, label):
    COUNTS["checks"] += 1
    if COUNTS["checks"] > 1500000:
        raise Limited("fixed check cap")
    if not ok:
        raise Rejected(label)

def count(key):
    cap = 60000 if key == "rounding_requests" else CAPS[key]
    need(COUNTS[key] < cap, "pre-work menu cap " + key)
    COUNTS[key] += 1

def work(sealing=False):
    if time.process_time() - CPU0 > (28 if sealing else 25) or time.monotonic() - START > (43 if sealing else 40):
        raise Limited("deadline")

def bound(value):
    need(isinstance(value, F) and max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 8192,
         "bounded exact rational")
    return value

def rat(value):
    need(type(value) is list and len(value) == 2 and all(type(x) is str and len(x) <= 2500 for x in value),
         "rational pair")
    n, d = map(int, value)
    need(d > 0, "positive denominator")
    answer = bound(F(n, d))
    need(value == [str(answer.numerator), str(answer.denominator)], "canonical rational")
    return answer

def pair(value):
    bound(value)
    return [str(value.numerator), str(value.denominator)]

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n").encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad(value):
        raise Rejected("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def stamp(s):
    return tuple(getattr(s, key) for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink"))

def read(pin, sealing=False):
    work(sealing)
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "exact pin fields")
    path = Path(pin["path"])
    need(path.is_absolute() and ".." not in path.parts and not any(p.is_symlink() for p in (path, *path.parents)),
         "absolute input without symlink")
    need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 2097152, "input byte cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        first = os.fstat(stream.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size == pin["bytes"], "regular exact-size input")
        raw = stream.read(pin["bytes"] + 1)
        last = os.fstat(stream.fileno())
    need(stamp(first) == stamp(last) == stamp(path.lstat()) and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
         "complete pinned bytes and unchanged seven-stat")
    return raw

def emit(directory, name, value):
    global UNSEALED
    work(True)
    need(not UNSEALED and name in OUTPUTS and name not in {p["name"] for p in WRITTEN}, "one fresh publication")
    raw = canonical(value)
    need(len(raw) <= 1048576 and sum(p["bytes"] for p in WRITTEN) + len(raw) <= 4194304, "publication byte limits")
    UNSEALED = True
    with (directory / name).open("xb") as stream:
        need(stream.write(raw) == len(raw), "whole output write")
        stream.flush()
        os.fsync(stream.fileno())
    need((directory / name).read_bytes() == raw, "whole output readback")
    WRITTEN.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    UNSEALED = False

def load_inputs(spec):
    need(spec["schema"] == SCHEMA + ".input" and spec["fixed_menu"] == CAPS and spec["no_retry"] is True,
         "fixed receiver request")
    need(set(spec["files"]) == set(FIXED), "all fixed input roles")
    need(spec["source"]["path"] == str(Path(__file__).resolve()), "receiver source path")
    READS["checker_source"] = (spec["source"], read(spec["source"]))
    for role, expected in FIXED.items():
        pin = spec["files"][role]
        need([pin["bytes"], pin["sha256"]] == expected, "immutable actual role " + role)
        READS[role] = (pin, read(pin))
    need(sum(len(raw) for pin, raw in READS.values()) <= 4194304, "joint input cap")
    return {role: parse(raw) for role, (pin, raw) in READS.items() if pin["path"].endswith(".json")}



def pin_fields(entry):
    return {key: entry[key] for key in ("path", "bytes", "sha256")}

def producer_gate(data):
    execution = data["producer_execution"]
    terminal = execution["original_terminal"]
    end = parse(terminal["output"])
    request = data["producer_input"]
    process = data["producer_process"]
    receipt = data["producer:RECEIPT.json"]
    result = data["producer:RESULT.json"]
    admission = data["producer:ADMISSION.json"]
    need(execution["executed_once"] is True and execution["original_launch"]["session_id"] == 38368 and
         execution["original_launch"]["chunk_id"] == "ebc20f" and terminal["chunk_id"] == "c89c73",
         "actual one original execution identity")
    need(terminal["exit_code"] == end["exit_code"] == 0 and end["status"] == PRODUCER_STATUS and
         end["publication_complete"] is True and end["reason"] is None, "complete actual terminal")
    need(execution["original_request"] == process["exec_command_request"] and
         pin_fields(process["source"]) == request["source"] == READS["producer_source"][0] and
         pin_fields(process["input"]) == READS["producer_input"][0], "actual executed request and source/input")
    need(request["input_path"] == READS["producer_input"][0]["path"] and
         process["output"] == request["output"], "fixed producer stdin/output identity")
    for role, pin in request["files"].items():
        need(role in READS and pin == READS[role][0], "all original producer input pins")
    need(len(request["files"]) == 13 and len(end["counts"]) == len(request["fixed_menu"]) + 1,
         "all producer menu counters")
    expected_pins = {"source": READS["producer_source"][0], "input_contract": READS["producer_input"][0],
                     **request["files"]}
    need(admission["pins"] == expected_pins, "producer full admission provenance")
    for record in (result, receipt):
        need(record["status"] == PRODUCER_STATUS and record["exit_code"] == 0 and record["reason"] is None,
             "producer successful internal records")
        need(all(record["counts"][key] == value for key, value in request["fixed_menu"].items()),
             "all producer fixed menu items")
    need(all(end["counts"][key] == value for key, value in request["fixed_menu"].items()) and
         result["counts"]["checks"] <= receipt["counts"]["checks"] <= end["counts"]["checks"] <= 1000000,
         "producer complete menu and publication check order")
    need(result["complete_fixed_menu"] is True and result["all_source_and_input_postimages_equal"] is True and
         receipt["all_postimages"] is True and result["global_optimality_proved"] is False and
         result["F32_Torch_or_Hamilton16_deployment_closed"] is False, "producer scientific scope")
    need(receipt["CPU_seconds"] <= 28 and receipt["wall_seconds"] <= 43 and receipt["maxrss_bytes"] <= 536870912,
         "producer observed resource bounds")
    runtime = receipt["runtime"]
    need(runtime["limits"] == {"AS": [536870912, 536870912], "CORE": [0, 0], "CPU": [30, 31],
                              "FSIZE": [1048576, 1048576], "NOFILE": [64, 64]} and
         len(runtime["affinity"]) == 1 and runtime["nice"] >= 15 and
         all(value == "1" for value in runtime["thread_env_after"].values()),
         "producer fixed OS bounds")
    raw_files = {name: READS["producer:" + name][1] for name in PRODUCER_NAMES}
    manifest = data["producer:MANIFEST.json"]
    need(len(manifest["files"]) == 7 and {entry["name"] for entry in manifest["files"]} ==
         set(PRODUCER_NAMES) - {"MANIFEST.json"}, "whole producer manifest")
    for entry in manifest["files"]:
        raw = raw_files[entry["name"]]
        need(entry == {"name": entry["name"], "bytes": len(raw), "sha256": sha(raw)}, "all original artifact bytes")
    need(end["files"] == 8 and end["bytes"] == sum(map(len, raw_files.values())) == 1040533,
         "original terminal total bytes")
    path = Path(request["output"])
    need({p.name for p in path.iterdir()} == set(PRODUCER_NAMES), "original exact artifact namespace")
    for name in PRODUCER_NAMES:
        need(Path(READS["producer:" + name][0]["path"]) == path / name, "artifact original path")
    preflight = data["producer_preflight"]
    need(preflight["normal"] is True and preflight["science_executed"] is False and
         pin_fields(preflight["source"]) == READS["producer_source"][0] and
         pin_fields(preflight["input"]) == READS["producer_input"][0], "source preflight binds original bytes")
    OBSERVED["admission"] = {"original_launch": execution["original_launch"], "original_terminal": terminal,
        "producer_status": PRODUCER_STATUS, "producer_artifacts": 8, "producer_bytes": end["bytes"],
        "whole_manifest_received": True, "original_process_receipt_is_not_a_checker_pass": True,
        "producer_source_imported": False, "input_pins": {role: pin for role, (pin, raw) in READS.items()}}

def accepted_binding(data, normal_role, artifact_role, name):
    normal = data[normal_role]
    need(normal["state"] == "NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
         normal["terminal"]["exit_code"] == 0 and normal["all_manifest_bytes_verified"] is True and
         normal["complete_output_namespace"] is True, "accepted previous whole normal")
    end = parse(normal["terminal"]["output"])
    need(end["exit_code"] == 0 and end["publication_complete"] is True, "previous actual terminal")
    found = [entry for entry in normal["artifacts"] if entry["name"] == name]
    need(len(found) == 1 and pin_fields(found[0]) == READS[artifact_role][0], "previous artifact exact binding")

def previous_bounds(data):
    accepted_binding(data, "transport_normal", "transport_system", "LP_SYSTEM.json")
    accepted_binding(data, "upper_normal", "upper_result", "RESULT.json")
    accepted_binding(data, "upper_normal", "root_floors", "ROOT_FLOORS.json")
    normal = data["strict_normal"]
    strict = data["strict_result"]
    need(normal["complete"] is True and normal["normal_exit_code"] == 0 and
         normal["all_source_and_input_postimages_equal"] is True and
         normal["all_three_roles_pass_original32_kappa_and24_guard"] is True and
         normal["all_three_C_minus_A_strict_positive"] is True, "accepted actual strict three roles")
    found = [entry for entry in normal["files"] if entry["name"] == "RESULT.json"]
    need(len(found) == 1 and [found[0]["bytes"], found[0]["sha256"]] == FIXED["strict_result"], "accepted strict result pin")
    need(strict["status"] == "COMPLETE_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT" and strict["exit_code"] == 0 and
         strict["eligible_roles"] == ["A", "B", "C"] and strict["all_roles_original_quality_pass"] is True and
         strict["optimizer_convergence_or_global_optimality_proved"] is False, "strict scope not a new evaluation")
    old = data["upper_result"]
    need(old["complete"] is True and old["exit_code"] == 0 and
         [x["profile"] for x in old["profile_gaps"]] == list(PROFILES) and
         [x["profile"] for x in strict["profile_bounds"]] == list(PROFILES), "all original profiles")
    floors = data["root_floors"]["result"]
    need(floors["uniform_lower_bound_on_whole_original_P"] is True and floors["total_cells"] == 3600 and
         floors["total_root_vertex_laws"] == 240 and
         floors["original_shared_nonrectangular_restrictions_not_replaced_by_claimed_box_feasibility"] is True and
         len(floors["all_eight_contexts"]) == 8, "previous uniform root-floor proof scope")
    rho = []
    for c, entry in enumerate(floors["all_eight_contexts"]):
        count("reused_rho_values")
        value = rat(entry["exact_root_variance_floor"])
        need(entry["context"] == c and value >= 0 and
             rat(data["upper_normal"]["root_floor_summary"][c]["exact_rho"]) == value, "unchanged context rho")
        rho.append(value)
    total = bound(sum(rho, F()))
    decrement = bound(F(2, 75) * total)
    need(total == rat(floors["sum_root_variance_floors"]) and
         decrement == rat(data["upper_normal"]["root_decrement"]), "exact single root decrement")
    rows = []
    lower_rows = []
    for prior, current in zip(old["profile_gaps"], strict["profile_bounds"]):
        high = rat(prior["selected_global_upper"])
        low = rat(current["new_strongest_rigorous_lower"])
        need(high == rat(current["previous_global_upper_unchanged"]) and 0 <= low <= high and
             current["strongest_lower_label"] == "C" and current["C_minus_A_ordering"] == "strictly_positive" and
             rat(current["C_minus_A_control_interval"]["lo"]) > 0, "unchanged accepted bounds and fair comparison")
        need(current["certified_optimality_gap_interval"] == {"lo": ["0", "1"], "hi": pair(high - low)},
             "previous exact gap")
        choices = current["new_role_intervals"]
        need([choice["role"] for choice in choices] == ["A", "B", "C"], "all three strict roles retained")
        for choice in choices:
            lo, hi = rat(choice["value_interval"]["lo"]), rat(choice["value_interval"]["hi"])
            need(choice["eligible_exact_real_head"] is True and 0 <= lo <= hi <= 1, "eligible real-law interval")
        need(max(rat(choice["value_interval"]["lo"]) for choice in choices) == low, "previous best lower")
        rows.append({"profile": current["profile"], "upper": high, "lower": low, "choices": choices,
                     "C_minus_A": current["C_minus_A_control_interval"]})
        lower_rows.append({"profile": current["profile"], "accepted_lower": pair(low), "all3_choices": choices,
            "C_minus_A_interval": current["C_minus_A_control_interval"],
            "all9_old_reference_comparisons": current["all9_role_vs_old_reference_comparisons"]})
    expected_lower = {"actual_roles": ["A", "B", "C"], "all_original32_kappa_and24_guard_pass": True,
        "strict_receipt": READS["strict_normal"][0], "strict_result": READS["strict_result"][0],
        "new_training_or_interval_evaluation": False, "profiles": lower_rows}
    need(data["producer:LOWER.json"]["result"] == expected_lower, "complete unchanged lower output")
    OBSERVED["previous"] = {"all_eight_rho": [pair(v) for v in rho], "sum_rho": pair(total),
        "Droot": pair(decrement), "root_proof_recomputed": False, "uniform_original_P_scope_reused": True,
        "strict_lower_proof_recomputed": False, "all_original32_kappa_and24_guard_from_accepted_strict_law": True}
    return rows, decrement


def finite_words(text,length):
 need(type(text)is str and len(text)==8*length,"F32 byte-word length");raw=bytes.fromhex(text)
 need(all((int.from_bytes(raw[4*i:4*i+4],"little")>>23)&255!=255 for i in range(length)),"finite F32 bit patterns")
 return raw
def catalogue(raw):
 expected={"INPUT_CONTRACT.json","audit.json","controller.json","mapping.json","policy_original.f32le","checkpoint.layout.json",
           "neural_media_model.original.py","neural_media_tree.original.py"}|{"tree_%02d.json"%c for c in range(8)}
 with zipfile.ZipFile(io.BytesIO(raw)) as archive:
  entries=archive.infolist()
  need(len(entries)==16 and {r.filename for r in entries}==expected and sum(r.file_size for r in entries)==2903455,
       "complete original archive")
  need(all(not r.is_dir() and not r.flag_bits&1 and r.file_size<=2<<20 and stat.S_IFMT(r.external_attr>>16)==stat.S_IFREG
           for r in entries),"bounded original members")
  members={}
  for r in entries:
   count("archive_members");members[r.filename]=archive.read(r)
 contract=parse(members["INPUT_CONTRACT.json"])
 need(contract["current_checkpoint"]==CHECKPOINT and contract["floor_checkpoint"]==FLOOR and contract["training_only"] is True and
      contract["development_used"] is False and set(contract["original_files"])==expected-{"INPUT_CONTRACT.json"},"original contract")
 for name,pin in contract["original_files"].items():
  need(len(members[name])==pin["bytes"] and hashlib.sha256(members[name]).hexdigest()==pin["sha256"],"whole member "+name)
 mapping=parse(members["mapping.json"]);control=parse(members["controller.json"])
 need(mapping["Q"]==Q and rat(mapping["global_context_probability"])==F(1,8) and len(mapping["leaves"])==584,
      "fixed Q32 and context prior")
 need(control["generator_checkpoint_sha256"]==CHECKPOINT and control["original_floor_checkpoint_sha256"]==FLOOR,"original checkpoints")
 floors={};seen={};problems=[];one=bytes.fromhex("0000803f");zero=bytes(4);half=bytes.fromhex("0000003f")
 for r in mapping["greater_equal_inequalities"]:
  if r["kind"]=="quality":
   key=(r["context"],r["modality"]);need(key not in floors,"unique original floor");floors[key]=rat(r["rhs"])
 need(set(floors)=={(c,m) for c in range(8) for m in range(4)},"all original32 floors")
 for c in range(8):
  work();tree=parse(members["tree_%02d.json"%c]);nodes=tree["policy_nodes"]
  need(len(nodes)==9 and len(tree["leaves"])==73 and len(tree["payloads"])==76 and len(tree["first_branches"])==8 and
       tree["all_canonical_paths_constructed"] is True and tree["integer_total"]==1024 and tree["failure_probability_count"]==0,"whole physical tree")
  root=finite_words(nodes[0]["state_f32_hex"],16);key=(len(root).to_bytes(8,"big")+root+(16).to_bytes(8,"big")+one*4).hex()
  public=control["domains"]["public_history"][key]["observations"];feature=control["domains"]["actor_feature"][key]["observations"]
  need(len(public)==len(feature)==9 and public[0]==key,"fixed public observation list")
  for n,node in enumerate(nodes):
   count("physical_nodes")
   state=finite_words(node["state_f32_hex"],16);budget=one+zero if n==0 else half+half
   packed=state+budget+one*4
   need(node["remaining_refines"]==(2 if n==0 else 1) and node["legal_actions"]==list(range(5)) and
        node["completed_modalities"]==[True]*4 and feature[n]==packed.hex(),"exact node features without float math")
   need(hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public hash")
   signature=(state.hex(),2 if n==0 else 1,feature[n]);need(seen.setdefault(public[n],signature)==signature,"public alias binding")
  grouped={}
  for n,branch in enumerate(tree["first_branches"],1):
   need(branch["first_action"]==(n-1)//2 and branch["stop_leaf"]==1+9*(n-1) and
        branch["refine_leaves"]==[[2+9*(n-1)+2*a,3+9*(n-1)+2*a] for a in range(4)] and
        branch["public_key"]==nodes[n]["public_history_sha256"],"original branch partition")
   grouped.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  groups=list(grouped.values());need(len(groups)==7 and sorted(i for g in groups for i in g)==list(range(1,73)),"original seven public groups")
  phi=[];quality=[];leaf_maps=[];integer_total=0
  for i,leaf in enumerate(tree["leaves"]):
   count("physical_leaves")
   if i==0:path,depth,column,chance=["STOP"],0,45*c+4,F(1)
   else:
    n,j=1+(i-1)//9,(i-1)%9;a=(n-1)//2;sgn=-1 if (n-1)%2==0 else 1
    action=4 if j==0 else (j-1)//2
    path=[a,sgn,"STOP"] if j==0 else [a,sgn,action,(-1 if (j-1)%2==0 else 1)]
    depth=1 if j==0 else 2;column=45*c+5*n+action;chance=F(1) if j==0 else F(1,2)
   need(leaf["path"]==path and leaf["depth"]==depth and leaf["structural_complete"] is True and
        leaf["terminal_status"]=="complete" and type(leaf["count"])is int and leaf["count"]>0,"physical leaf")
   integer_total+=leaf["count"];ids=leaf["payload_ids"]
   need(len(ids)==4 and all(type(j)is int and 0<=j<76 for j in ids),"four physical payloads")
   payloads=[tree["payloads"][j] for j in ids];values=[rat(p["quality"]) for p in payloads]
   need([p["mode"] for p in payloads]==list(MODES) and all(p["structural_complete"] is True for p in payloads) and
        all(0<=q<=1 for q in values),"physical quality support")
   record=mapping["leaves"][73*c+i];payoff=leaf["reward_q32_raw"];reward=sum(values)/8+min(values)/2-F((10,15,19)[depth],64)
   need(type(payoff)is int and 0<=payoff<=Q and rat(leaf["reward"])==reward and abs(F(payoff,Q)-reward)<=F(1,2*Q),"original Q32 payoff")
   need(record["context"]==c and record["leaf"]==i and record["path"]==path and record["variable"]==column and
        rat(record["chance"])==chance and [rat(x) for x in record["quality"]]==values and record["reward_q32_raw"]==payoff,"original mapped leaf")
   phi.append(F(payoff,Q));quality.append(values);leaf_maps.append((column,chance))
  need(integer_total==1024,"complete saved law count")
  scales=[max(q[m] for q in quality)-min(q[m] for q in quality) for m in range(4)]
  kappa=[floors[c,m] for m in range(4)]
  need(scales[0]==0 and all(s>0 for s in scales[1:]) and quality[0][0]==kappa[0],"text constant and active supports")
  problems.append({"context":c,"phi":phi,"quality":quality,"groups":groups,"leaves":leaf_maps,"kappa":kappa,"scales":scales,"root_state_hex":root.hex(),"root_feature_hex":feature[0]})
 need(len(seen)==64,"same public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups":56,"original_quality_rows":32,"binary64_model_calls":0}
 return problems,mapping

def sparse(r,columns=360):
 out={}
 for triple in r["terms"]:
  need(type(triple)is list and len(triple)==3,"sparse triple");j,n,d=triple
  need(type(j)is int and 0<=j<columns and j not in out,"unique sparse index")
  v=rat([n,d]);need(v!=0,"nonzero sparse value");out[j]=v
 return out,rat(r["rhs"])
def clean(coeff,rhs=F()):
 return ({j:bound(v) for j,v in coeff.items() if v},bound(rhs))
def accum(coeff,j,value):
 coeff[j]=coeff.get(j,F())+value
def saved_row(r):
 coeff,rhs=r;return {"terms":[[j,*pair(v)] for j,v in sorted(coeff.items())],"rhs":pair(rhs)}
def nearest_even(n,d):
 q,r=divmod(n,d)
 return q+(2*r>d or (2*r==d and q%2==1))
def rounded_hex(value):
 count("rounding_requests")
 if value in ROUND_CACHE:return ROUND_CACHE[value]
 if value==0:out="0x0.0p+0"
 else:
  negative=value<0;n=abs(value.numerator);d=value.denominator;e=n.bit_length()-d.bit_length()
  if (n<d*(1<<e) if e>=0 else n*(1<<(-e))<d):e-=1
  need(e<=1023,"finite binary64 coefficient")
  if e>=-1022:
   shift=52-e;nn=n*(1<<shift) if shift>=0 else n;dd=d if shift>=0 else d*(1<<(-shift))
   mantissa=nearest_even(nn,dd)
   if mantissa==1<<53:mantissa=1<<52;e+=1
   need(-1022<=e<=1023 and 1<<52<=mantissa<1<<53,"normal binary64 rounding")
   out="0x1."+format(mantissa-(1<<52),"013x")+"p"+format(e,"+d")
  else:
   mantissa=nearest_even(n*(1<<1074),d)
   need(0<=mantissa<=1<<52,"subnormal rounding")
   if mantissa==0:out="0x0.0p+0"
   elif mantissa==1<<52:out="0x1.0000000000000p-1022"
   else:out="0x0."+format(mantissa,"013x")+"p-1022"
  if negative:out="-"+out
 ROUND_CACHE[value]=out;return out
def hex_fraction(text):
 need(type(text)is str and len(text)<=40,"finite hex size")
 match=re.fullmatch(r"(-?)0x([01])\.([0-9a-f]+)p([+-][0-9]+)",text)
 need(match is not None,"finite binary64 hex grammar")
 sign,whole,digits,power=match.groups();e=int(power);mantissa=int(whole+digits,16)
 if mantissa==0:
  need(text in ("0x0.0p+0","-0x0.0p+0"),"canonical zero hex");return F()
 need(len(digits)==13 and -1022<=e<=1023 and (whole=="1" or e==-1022),"canonical normal/subnormal exponent")
 exponent=e-4*len(digits);n=-mantissa if sign else mantissa
 return bound(F(n*(1<<exponent),1) if exponent>=0 else F(n,1<<(-exponent)))
def float_row(r):
 coeff,rhs=r
 return {"terms":[[j,rounded_hex(v)] for j,v in sorted(coeff.items())],"rhs":rounded_hex(rhs)}


def root_word(raw):
    count("root_words")
    need(len(raw) == 4, "four exact root feature bytes")
    bits = int.from_bytes(raw, "little")
    exponent = (bits >> 23) & 255
    fraction = bits & 8388607
    need(exponent != 255, "finite root feature")
    sign = -1 if bits >> 31 else 1
    if exponent == 0:
        return bound(F(sign * fraction, 1 << 149))
    significand = sign * (8388608 + fraction)
    power = exponent - 150
    return bound(F(significand * (1 << power)) if power >= 0 else F(significand, 1 << (-power)))

def rebuild(data, problems, mapping):
    matrix = data["matrix"]
    old = data["transport_system"]["result"]
    saved = data["producer:LP_SYSTEM.json"]["result"]
    audit = data["audit_report"]
    need(audit["coupled_matrix_sha256"] == FIXED["matrix"][1] and audit["original_matrix_fully_retained"] is True and
         data["audit_final"]["passed"] is True and data["audit_final"]["exit_code"] == 0, "original coupled audit")
    need(matrix["variables"] == mapping["variables"] and len(matrix["variables"]) == 360 and
         len(matrix["E"]) == 232 and len(matrix["F"]) == 2112 and
         matrix["E"][:112] == mapping["equalities"] and matrix["F"][:392] == mapping["greater_equal_inequalities"],
         "original catalog matrix retained")
    for j, variable in enumerate(matrix["variables"]):
        need(variable == {"index": j, "context": j // 45, "node": (j % 45) // 5, "action": j % 5}, "physical column map")
    need({k: sum(r["kind"] == k for r in matrix["E"]) for k in ("flow", "alias", "feature_alias")} ==
         {"flow": 72, "alias": 40, "feature_alias": 120} and
         {k: sum(r["kind"] == k for r in matrix["F"]) for k in ("minmass", "quality", "ratio21", "shared_root_lipschitz")} ==
         {"minmass": 360, "quality": 32, "ratio21": 1440, "shared_root_lipschitz": 280}, "original row kinds")
    base_E, base_F = [], []
    for raws, target in ((matrix["E"], base_E), (matrix["F"], base_F)):
        for raw in raws:
            count("base_rows")
            target.append(sparse(raw))
    need(old["variables"] == 424 and old["E_rows"] == 232 and old["F_rows"] == 3624 and
         old["same_whole_original_P"] is True and old["no_delta_gamma_P15_added"] is True and
         old["all952_replacements_equal"] is True and old["all424_unit_upper_rows_retained"] is True and
         old["nonnegative_variables"] is True, "accepted old inner-variance LP scope")
    E, old_F = [], []
    for raws, target in ((old["all_exact_E"], E), (old["all_exact_new_F"], old_F)):
        for raw in raws:
            count("old_LP_rows")
            target.append(sparse(raw, N))
    need(len(E) == 232 and len(old_F) == 3624, "whole original lifted matrix")
    for i in range(232):
        count("retained_E")
        need(E[i] == base_E[i], "every original equality retained")
    for i in range(2112):
        count("retained_base_F")
        need(old_F[i] == base_F[i], "every original necessary inequality retained")
    got_E, got_F = [], []
    for raws, target in ((saved["all_exact_E"], got_E), (saved["all_exact_F"], got_F)):
        for raw in raws:
            count("candidate_rows")
            target.append(sparse(raw, N))
    need(len(got_E) == 232 and len(got_F) == 4184 and got_E == E, "all new equality rows unchanged")
    for i in range(3624):
        count("retained_lifted_F")
        need(got_F[i] == old_F[i], "every original lifted inequality retained")
    flows, masses = [], []
    for c, problem in enumerate(problems):
        local_flow, from_flow, leaf_mass = [], {}, {}
        for column, chance in problem["leaves"]:
            accum(leaf_mass, column, chance)
        for n in range(9):
            count("flow_rows")
            wanted = {45 * c + 5 * n + a: F(1) for a in range(5)}
            if n:
                wanted[45 * c + (n - 1) // 2] = F(-1, 2)
            target = clean(wanted, F() if n else F(1))
            matches = [i for i, item in enumerate(E) if item == target and matrix["E"][i]["kind"] == "flow"]
            need(len(matches) == 1, "unique physical node flow")
            index = matches[0]
            local_flow.append(index)
            for column, value in E[index][0].items():
                accum(from_flow, column, value)
        need(clean(from_flow)[0] == clean(leaf_mass)[0] and sum(E[i][1] for i in local_flow) == 1,
             "terminal mass exactly nine flow equations")
        flows.append(local_flow)
        masses.append(clean(leaf_mass)[0])
    numerical_F = list(old_F)
    transforms, quality_keys = [], set()
    for i, metadata in enumerate(matrix["F"]):
        if metadata["kind"] != "quality":
            continue
        count("quality_rows")
        c, m = metadata["context"], metadata["modality"]
        need((c, m) not in quality_keys and 0 <= c < 8 and 0 <= m < 4, "each original quality once")
        quality_keys.add((c, m))
        problem = problems[c]
        coefficients = {}
        for leaf, (column, chance) in enumerate(problem["leaves"]):
            accum(coefficients, column, chance * problem["quality"][leaf][m])
        kappa = problem["kappa"][m]
        scale = problem["scales"][m] or F(1)
        need(base_F[i] == clean(coefficients, kappa), "original physical quality coefficients")
        centered = {j: (coefficients.get(j, F()) - kappa * masses[c].get(j, F())) / scale
                    for j in set(coefficients) | set(masses[c])}
        numerical_F[i] = clean(centered)
        transforms.append({"index": i, "context": c, "modality": m, "scale": pair(scale),
                           "kappa": pair(kappa), "flow": flows[c]})
    need(quality_keys == {(c, m) for c in range(8) for m in range(4)} and
         transforms == saved["quality_transforms"], "complete independent original32 preconditioning")
    states = []
    one = bytes.fromhex("0000803f")
    for problem in problems:
        raw = finite_words(problem["root_state_hex"], 16)
        need(problem["root_feature_hex"] == (raw + one + bytes(4) + one * 4).hex(), "same root budgets and masks")
        states.append([root_word(raw[4 * j:4 * j + 4]) for j in range(16)])
    coupling = matrix["root_coupling"]
    need(rat(coupling["coefficient"]) == F(33, 16) and coupling["new_rows"] == 280 and
         len(coupling["pairs"]) == len(audit["rebuilt_root_pairs"]) == 28, "original root singleton metadata")
    added, witnesses, pairs = [], [], []
    for k, (c, d) in enumerate(combinations(range(8), 2)):
        count("root_pairs")
        distance = F()
        for j in range(16):
            count("distance_terms")
            distance += abs(states[c][j] - states[d][j])
        distance = bound(distance)
        limit = bound(F(33, 16) * distance)
        record = {"contexts": [c, d], "h16_l1": pair(distance), "q_coordinate_bound": pair(limit)}
        need(record == coupling["pairs"][k] == audit["rebuilt_root_pairs"][k], "all original pair distances")
        pairs.append(record)
        for a in range(5):
            for which, sign in enumerate((1, -1)):
                count("old_singleton_rows")
                index = 1832 + 10 * k + 2 * a + which
                meta = matrix["F"][index]
                need(meta["kind"] == "shared_root_lipschitz" and meta["contexts"] == [c, d] and
                     meta["action"] == a and meta["sign"] == sign and
                     base_F[index] == clean({45 * c + a: F(sign), 45 * d + a: F(-sign)}, -limit),
                     "each preexisting singleton direction")
        for subset in combinations(range(5), 2):
            for sign in (1, -1):
                count("new_subset_rows")
                coefficients = {}
                for context, orientation in ((c, sign), (d, -sign)):
                    for action in range(5):
                        if action in subset:
                            coefficients[45 * context + action] = F(orientation)
                made = clean(coefficients, -limit)
                index = 3624 + len(added)
                need(made == got_F[index], "independently reconstructed subset direction")
                added.append(made)
                witnesses.append({"F_index": index, "contexts": [c, d], "action_subset": list(subset), "sign": sign,
                    "same_RHS_as_original_singletons": True, "pair_record_index": k, **saved_row(made)})
    need(len(added) == 560 and saved["all560_subset_witnesses"] == witnesses and
         saved["all28_original_root_pairs"] == pairs, "all new cut proof records")
    G = old_F + added
    numerical_F += added
    need(G == got_F, "complete ordered independent lifted matrix")
    for j in range(N):
        count("unit_upper_rows")
        need(G[3200 + j] == clean({j: F(-1)}, F(-1)), "unit upper row identity for each variable")
    scalar = {"variables": 424, "E_rows": 232, "F_rows": 4184, "base_original_E": 232, "base_original_F": 2112,
              "old_inner_variance_F": 3624, "new_subset_rows": 560, "new_columns": 0, "new_equalities": 0,
              "A_tau_delta_gamma_or_P15_rows_added": 0, "unit_upper_first": 3200, "unit_upper_count": 424, "K": 16}
    need(all(saved[key] == value for key, value in scalar.items()) and
         saved["old_system_pin"] == READS["transport_system"][0] and
         saved["original_matrix_pin"] == READS["matrix"][0], "full dimensions and original LP identity")
    need(saved["objective_terms"] == old["objective_terms"] == [[j, "1", "8"] for j in range(416, 424)] and
         saved["only_objective"] == "implicit_cubic_q8over9" and saved["nonnegative_variables"] is True and
         saved["all_original_32kappa_and_old_E_F_retained"] is True and
         saved["original_952_inner_variance_and136_root_tangent_cuts_retained"] is True and
         saved["grid_error_added_to_bound"] is False and
         rat(saved["variance_free_grid_error_not_original_gap"]) == F(17, 221184) and
         saved["current_catalog_strict_nonimplication_proved"] is False, "unchanged objective and scope")
    hashes = {"exact_E_sha256": sha(canonical([saved_row(r) for r in E])),
              "exact_F_sha256": sha(canonical([saved_row(r) for r in G])),
              "numeric_E_binary64_sha256": sha(canonical([float_row(r) for r in E])),
              "numeric_F_preconditioned_binary64_sha256": sha(canonical([float_row(r) for r in numerical_F]))}
    need(all(saved[key] == value for key, value in hashes.items()), "whole exact and integer-rounded numeric hashes")
    OBSERVED["matrix"] = {**scalar, **hashes, "all_original_rows_retained": True,
        "all32_original_quality_rows_rebuilt": True, "all72_physical_flow_identities": True,
        "all560_new_rows_rebuilt_from_original_root_features": True,
        "all424_original_unit_upper_rows_retained": True, "original_pairs": pairs,
        "all560_subset_witnesses": witnesses, "no_new_variance_floor_or_inverse_evaluation": True,
        "same_class_and_same_original_thresholds": True, "all560_globally_redundant_proved": False}
    return E, G, numerical_F, transforms



def dual_columns_and_value(equalities, inequalities, y, z):
    need(len(equalities) == len(y) and len(inequalities) == len(z), "dual dimensions")
    columns = [F()] * 416 + [F(-1, 8)] * 8
    value = F()
    for (coefficients, rhs), multiplier in zip(equalities, y):
        value += rhs * multiplier
        for column, coefficient in coefficients.items():
            columns[column] += coefficient * multiplier
    for (coefficients, rhs), multiplier in zip(inequalities, z):
        value -= rhs * multiplier
        for column, coefficient in coefficients.items():
            columns[column] -= coefficient * multiplier
    return [bound(v) for v in columns], bound(value)

def check_dual(data, E, G, numerical_F, transforms):
    numerical = data["producer:NUMERICAL.json"]["result"]
    saved = data["producer:CERTIFICATES.json"]["result"]
    need(numerical["method"] == "highs-ds" and numerical["objective"] == "implicit_cubic_q8over9" and
         numerical["K"] == 16 and numerical["exception"] is None and numerical["solver_fun_is_not_exact_bound"] is True,
         "one actual numerical proposal")
    options = {"time_limit": 4.0, "maxiter": 10000, "presolve": True, "primal_feasibility_tolerance": 1e-9,
               "dual_feasibility_tolerance": 1e-9, "threads": 1, "parallel": False}
    need(numerical["options"] == options and data["producer_input"]["solver"] ==
         {"calls": 1, "method": "highs-ds", "options": options}, "same fixed one-solver menu")
    for warning in numerical["warnings"]:
        message = warning["message"]
        need(warning["category"] == "OptimizeWarning" and message.startswith("Unrecognized options detected:") and
             "'threads': 1" in message and "'parallel': False" in message and
             message.endswith("These will be passed to HiGHS verbatim."), "only documented solver option warning")
    result = numerical["result"]
    need(result["success"] is True and result["status"] == 0 and type(result["nit"]) is int and 0 <= result["nit"] <= 10000,
         "actual successful numeric solver return")
    need(len(result["equality_marginals_hex"]) == 232 and len(result["inequality_marginals_hex"]) == 4184,
         "all actual marginal words")
    y0, signed_z = [], []
    for text in result["equality_marginals_hex"]:
        count("dyadic_marginals")
        y0.append(-hex_fraction(text))
    for text in result["inequality_marginals_hex"]:
        count("dyadic_marginals")
        signed_z.append(-hex_fraction(text))
    for name, size in (("x_hex", 424), ("equality_residuals_hex", 232), ("inequality_residuals_hex", 4184)):
        need(type(result[name]) is list and len(result[name]) == size, "complete finite auxiliary vector")
        for text in result[name]:
            count("auxiliary_hex_values")
            hex_fraction(text)
    count("auxiliary_hex_values")
    hex_fraction(result["min_fun_hex"])
    z0 = [max(F(), value) for value in signed_z]
    y, z = list(y0), list(z0)
    for transform in transforms:
        i = transform["index"]
        z[i] = bound(z[i] / rat(transform["scale"]))
        gain = rat(transform["kappa"]) * z[i]
        for row_index in transform["flow"]:
            y[row_index] += gain
    y, z = [bound(v) for v in y], [bound(v) for v in z]
    numeric_columns, numeric_bound = dual_columns_and_value(E, numerical_F, y0, z0)
    before, before_bound = dual_columns_and_value(E, G, y, z)
    for left, right in zip(before, numeric_columns):
        count("scaled_columns")
        need(left == right, "quality preconditioning exact original-scale column equality")
    need(before_bound == numeric_bound, "quality preconditioning exact original-scale objective equality")
    epsilon = []
    for j, value in enumerate(before):
        count("repair_columns")
        need(G[3200 + j] == clean({j: F(-1)}, F(-1)), "correct unit upper repair row")
        correction = bound(max(F(), -value))
        epsilon.append(correction)
        z[3200 + j] = bound(z[3200 + j] + correction)
    after, upper = dual_columns_and_value(E, G, y, z)
    for j, value in enumerate(after):
        count("repair_columns")
        need(value == before[j] + epsilon[j] and value >= 0, "every repaired original-scale dual column")
    increment = bound(sum(epsilon, F()))
    need(upper - before_bound == increment and all(value >= 0 for value in z), "whole exact weak dual certificate")
    for name, vector in (("y_original", y), ("z_original_repaired", z), ("columns_before_repair", before),
                         ("epsilon_per_variable", epsilon), ("columns_after_repair", after)):
        need([rat(value) for value in saved[name]] == vector, "complete saved exact vector " + name)
    need(rat(saved["bound_before_repair"]) == before_bound and rat(saved["repair_increment"]) == increment and
         rat(saved["certified_tangent_upper"]) == upper and saved["negative_numeric_z_clipped"] == sum(v < 0 for v in signed_z),
         "exact saved objective and clipping counts")
    need(saved["valid"] is True and saved["variables"] == 424 and saved["original_E_rows"] == 232 and
         saved["original_F_plus_cuts_bounds"] == 4184 and saved["K"] == 16 and
         rat(saved["a"]) == F(9, 8) and rat(saved["b"]) == F(1, 64) and
         rat(saved["variance_free_grid_error_bound"]) == F(17, 221184), "certificate dimensions and unchanged recursion")
    need(all(saved[key] is True for key in ("quality_scale_all424_columns_equal", "quality_scale_objective_equal",
         "all424_upper_rows_verified", "all424_final_columns_nonnegative", "all_multipliers_nonnegative",
         "covers_sup_Vnu_on_P_TV", "root_D_not_yet_subtracted", "inner_D_not_subtracted_again",
         "grid_error_does_not_bound_solver_dual_suboptimality")) and
         saved["exact_LP_optimum_proved"] is False and saved["original_shared_NDU_global_optimum_proved"] is False,
         "certificate scope")
    OBSERVED["dual"] = {"all_exact_marginal_words": 4416, "auxiliary_finite_words": 4841,
        "binary64_parsed_with_integer_arithmetic_only": True, "solver_calls": 0,
        "quality_preconditioning_all424_columns_equal": True, "quality_preconditioning_objective_equal": True,
        "all232_y_original": [pair(v) for v in y], "all4184_z_repaired": [pair(v) for v in z],
        "all424_columns_before": [pair(v) for v in before], "all424_epsilon": [pair(v) for v in epsilon],
        "all424_columns_after": [pair(v) for v in after], "bound_before_repair": pair(before_bound),
        "repair_increment": pair(increment), "exact_raw_upper": pair(upper), "all_original_nonnegative_z": True,
        "all_original_columns_nonnegative": True, "saved_certificate_matches_every_rational": True,
        "numeric_primal_used_as_exact_witness": False, "LP_optimum_proved": False}
    zero_records = []
    for i in range(3624, 4184):
        count("dropped_multipliers")
        need(z0[i] == 0 and z[i] == 0, "every appended row has exactly zero repaired multiplier")
        zero_records.append({"F_index": i, "signed_numeric_multiplier": pair(signed_z[i]),
                             "clipped_numeric_multiplier": pair(z0[i]), "repaired_multiplier": pair(z[i])})
    retained_z = z[:3624]
    for value in retained_z:
        count("retained_nonnegative_z")
        need(value >= 0, "each retained old-LP multiplier nonnegative")
    old_columns, old_bound = dual_columns_and_value(E, G[:3624], y, retained_z)
    for j, value in enumerate(old_columns):
        count("dropped_columns")
        need(value == after[j] and value >= 0, "all424 columns preserved after dropping560 zero-support rows")
    need(old_bound == upper, "identical dual objective on original LP")
    OBSERVED["zero_support"] = {"all560_actual_rows": zero_records, "all560_repaired_z_exactly_zero": True,
        "full_original_LP_dimensions": [424, 232, 3624], "old_LP_pin": READS["transport_system"][0],
        "retained_y232": [pair(v) for v in y], "retained_z3624": [pair(v) for v in retained_z],
        "all424_original_LP_columns": [pair(v) for v in old_columns], "same_exact_raw_upper": pair(old_bound),
        "valid_dual_for_original_LP_without_TV_rows": True, "covers_sup_Vnu_on_whole_original_P": True,
        "new_bound_attribution": "stronger actual dual value also valid for original LP",
        "TV_rows_necessary_for_this_certificate": False, "TV_rows_globally_redundant_proved": False,
        "old_or_new_LP_optimum_proved": False, "TV_strictness_or_positive_TV_improvement_proved": False,
        "new_solver_calls": 0, "new_policy_or_R_evaluation": False}
    return upper



def check_gaps(data, previous, root_D, raw_upper):
    expected_rows = []
    for old in previous:
        count("profile_links")
        implicit = old["profile"] == "implicit_cubic_q8over9"
        adjusted = bound(raw_upper - root_D) if implicit else None
        selected = min(old["upper"], adjusted) if implicit else old["upper"]
        choices = []
        for entry in old["choices"]:
            count("gap_cases")
            lo, hi = rat(entry["value_interval"]["lo"]), rat(entry["value_interval"]["hi"])
            need(selected >= lo, "valid upper dominates accepted lower")
            choices.append({"role": entry["role"], "eligible_exact_real_head": True,
                "value_interval": entry["value_interval"],
                "certified_optimality_gap_interval": {"lo": ["0", "1"], "hi": pair(selected - lo)},
                "upper_minus_candidate_value_interval": {"lo": pair(selected - hi), "hi": pair(selected - lo)},
                "difference_interval_is_not_a_positive_global_gap_lower_bound": True})
        A, C = old["choices"][0]["value_interval"], old["choices"][2]["value_interval"]
        delta = {"lo": pair(rat(C["lo"]) - rat(A["hi"])), "hi": pair(rat(C["hi"]) - rat(A["lo"]))}
        need(delta == old["C_minus_A"] and rat(delta["lo"]) > 0, "full independent C minus A interval")
        expected_rows.append({"profile": old["profile"], "previous_accepted_upper": pair(old["upper"]),
            "new_raw_dual_upper_covering_Vnu": pair(raw_upper) if implicit else None,
            "uniform_Droot_applied_once": pair(root_D) if implicit else None,
            "new_NDU_upper_after_root_variance": pair(adjusted) if implicit else None,
            "selected_global_upper": pair(selected), "strict_upper_improvement": selected < old["upper"],
            "upper_reduction": pair(old["upper"] - selected), "accepted_strict_lower_unchanged": pair(old["lower"]),
            "strongest_lower_label": "C", "all_three_roles": choices, "C_minus_A_interval": old["C_minus_A"],
            "certified_optimality_gap_interval": {"lo": ["0", "1"], "hi": pair(selected - old["lower"])},
            "mean_and_MV_prior_upper_reused": not implicit, "inner_D_subtracted_again": False,
            "old_bound_fallback_without_new_solver_success": False,
            "all_original32_kappa_and24_lower_guard_retained": True,
            "Hamilton16_or_actual_Torch_law_covered": False, "global_optimality_proved": False})
    need(data["producer:RESULT.json"]["profile_gaps"] == expected_rows, "all complete exact producer profile/gap records")
    OBSERVED["gaps"] = {"profiles": expected_rows, "root_floor_provenance": OBSERVED["previous"],
        "raw_upper_also_valid_for_original_LP_by_zero_support": pair(raw_upper),
        "root_decrement_applied_once_to_Vnu_bound": True, "Dinner_subtracted_again": False,
        "tangent_grid_error_added": False, "old_mean_and_MV_upper_unchanged": True,
        "all9_original_role_gaps_verified": True, "latest_accepted_strict_lower_unchanged": True,
        "attribution": "any decrease here follows a stronger valid original-LP dual certificate; TV usefulness is unproved",
        "TV_rows_globally_redundant_proved": False, "original_LP_optimality_proved": False,
        "global_neural_optimality_proved": False}

def setup():
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 16) and
         sys.flags.isolated and sys.dont_write_bytecode, "fixed isolated Linux runtime")
    limits = {}
    for name, soft, hard in (("CPU", 30, 31), ("AS", 536870912, 536870912),
                            ("FSIZE", 1048576, 1048576), ("NOFILE", 64, 64), ("CORE", 0, 0)):
        kind = getattr(resource, "RLIMIT_" + name)
        old_soft, old_hard = resource.getrlimit(kind)
        hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        soft = min(soft, hard) if old_soft == resource.RLIM_INFINITY else min(soft, hard, old_soft)
        resource.setrlimit(kind, (soft, hard))
        limits[name] = list(resource.getrlimit(kind))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(45)
    return {"python": sys.version, "executable": sys.executable, "limits": limits,
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "work_CPU_seconds": 25, "work_wall_seconds": 40, "sealing_CPU_seconds": 28, "sealing_wall_seconds": 43,
        "alarm_seconds": 45, "cgroup": False, "external_watchdog": False,
        "stdlib_only": True, "timing_origin": "after standard-library imports; START and CPU0 explicitly saved"}



def main():
    directory = None
    runtime = None
    all_postimages = False
    status, reason, exit_code = "UNKNOWN_PREFIX", None, 1
    try:
        runtime = setup()
        incoming = sys.stdin.buffer.read(32769)
        need(len(incoming) <= 32768, "bounded fixed stdin")
        spec = parse(incoming)
        data = load_inputs(spec)
        input_pin = {"path": spec["input_path"], "bytes": len(incoming), "sha256": sha(incoming)}
        need(read(input_pin) == incoming, "stdin equals immutable input contract")
        READS["checker_input"] = (input_pin, incoming)
        destination = Path(spec["output"])
        need(destination.is_absolute() and ".." not in destination.parts and not destination.exists() and
             not any(p.is_symlink() for p in (destination, *destination.parents)), "fresh output directory")
        destination.mkdir(mode=0o700)
        directory = destination
        producer_gate(data)
        previous, root_D = previous_bounds(data)
        problems, mapping = catalogue(READS["bundle"][1])
        emit(directory, "ADMISSION.json", {"schema": SCHEMA + ".admission", "runtime": runtime,
             "result": OBSERVED["admission"], "prior": OBSERVED["previous"], "catalogue": OBSERVED["catalogue"]})
        E, G, numerical_F, transforms = rebuild(data, problems, mapping)
        emit(directory, "MATRIX_CHECK.json", {"schema": SCHEMA + ".matrix", "result": OBSERVED["matrix"]})
        raw_upper = check_dual(data, E, G, numerical_F, transforms)
        emit(directory, "DUAL_CHECK.json", {"schema": SCHEMA + ".dual", "result": OBSERVED["dual"]})
        emit(directory, "ZERO_SUPPORT_CHECK.json", {"schema": SCHEMA + ".zero-support", "result": OBSERVED["zero_support"]})
        check_gaps(data, previous, root_D, raw_upper)
        emit(directory, "GAPS_CHECK.json", {"schema": SCHEMA + ".gaps", "result": OBSERVED["gaps"]})
        need(all(COUNTS[key] == value for key, value in CAPS.items()), "entire fixed receiver menu")
        for role, (pin, raw) in READS.items():
            need(read(pin) == raw, "whole input/source postimage " + role)
        all_postimages = True
        work()
        status, exit_code = "COMPLETE_INDEPENDENT_ROOT_TV_DUAL_AND_ZERO_SUPPORT_RECEPTION", 0
    except Exception as error:
        reason = type(error).__name__ + ": " + str(error)[:2048]
        status = "UNKNOWN_RESOURCE_LIMIT" if isinstance(error, Limited) else "UNKNOWN_VALIDATION"
    try:
        if directory is None:
            raise Rejected("output directory not owned")
        for name, key in (("ADMISSION.json", "admission"), ("MATRIX_CHECK.json", "matrix"),
                          ("DUAL_CHECK.json", "dual"), ("ZERO_SUPPORT_CHECK.json", "zero_support"),
                          ("GAPS_CHECK.json", "gaps")):
            if name not in {record["name"] for record in WRITTEN}:
                emit(directory, name, {"schema": SCHEMA + "." + key, "state": "PARTIAL_NOT_ACCEPTED",
                                      "result": OBSERVED.get(key)})
        result = {"schema": SCHEMA + ".result", "status": status, "exit_code": exit_code, "reason": reason,
            "complete": exit_code == 0, "counts": dict(COUNTS), "all_source_and_input_postimages_equal": all_postimages,
            "all8_artifacts_and_normal_terminal_required": True, "partial_does_not_update_prior_bounds": True,
            "independent_no_producer_import": True, "no_solver_R_inverse_model_or_new_variance": True,
            "original_LP_dual_after_dropping560_zero_rows_verified": exit_code == 0,
            "new_bound_attribution_only_on_normal": "stronger original-LP dual value; no proved TV strictness",
            "profile_gaps": OBSERVED.get("gaps", {}).get("profiles"),
            "all560_constraints_redundant_proved": False, "LP_optimality_proved": False,
            "neural_global_optimality_proved": False, "actual_Torch_or_Hamilton16_deployment_closed": False}
        emit(directory, "RESULT.json", result)
        receipt = {"schema": SCHEMA + ".receipt", "status": status, "exit_code": exit_code, "reason": reason,
            "runtime": runtime, "counts": dict(COUNTS), "CPU_seconds": time.process_time() - CPU0,
            "wall_seconds": time.monotonic() - START, "maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "all_source_and_input_postimages_equal": all_postimages, "ROOT_full_reception_required": True,
            "counts_snapshot_precedes_publication_checks": True}
        emit(directory, "RECEIPT.json", receipt)
        need({record["name"] for record in WRITTEN} == set(OUTPUTS) - {"MANIFEST.json"}, "all seven data outputs")
        emit(directory, "MANIFEST.json", {"schema": SCHEMA + ".manifest", "files": list(WRITTEN)})
        work(True)
        print(json.dumps({"status": status, "exit_code": exit_code, "reason": reason, "publication_complete": True,
            "files": len(WRITTEN), "bytes": sum(record["bytes"] for record in WRITTEN), "counts": COUNTS}, sort_keys=True), flush=True)
    except Exception as error:
        print(json.dumps({"status": "UNKNOWN_PUBLICATION_PREFIX", "exit_code": 1, "publication_complete": False,
            "primary_status": status, "primary_reason": reason, "prefix": WRITTEN,
            "publication_reason": type(error).__name__ + ": " + str(error)[:2048]}, sort_keys=True), flush=True)
        return 1
    return exit_code

if __name__ == "__main__":
    sys.exit(main())

