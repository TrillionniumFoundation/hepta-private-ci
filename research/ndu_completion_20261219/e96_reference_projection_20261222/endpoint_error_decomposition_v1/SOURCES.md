# 实际来源与本稿范围

本稿使用下列固定原源码。S01–S14本轮全文只读；S15–S16使用本会话既有完整冻结回读。没有运行/import/AST这些文件，没有解码NPZ或执行模型/AD/LP/有理科学计算。代码事实与本文新证明分开；行号仅辅助定位，SHA是来源身份。

## S01 — staged_root.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/staged_root.py

10833 B；SHA256 8467eeeb1a442c4796cabcc25a331fc36cbbe17ecccd0f39280fcc49ec777fa2。

入口：def pin(raw):（L20）；def numerators(raw):（L24）；def payload(arrays, metrics):（L33）；class StagedAcceptance:（L44）；def __init__(self, seed, work):（L45）；def add(self, index, identifier, arrays, metrics, pair):（L54）；def _ce_row(self, index, output, checkpoint):（L88）；def finish(self, ce_output, checkpoint):（L132）。

## S02 — staged_metrics.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/staged_metrics.py

4024 B；SHA256 a7778ab9f33b021eddff7f4100aab08d05d8bf878b35d172dc716d5954642eb1。

入口：def endpoint(arrays, registry, target, label, record, work, checkpoint):（L15）；def paired(old, new, before, after):（L37）。

## S03 — row_metrics.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/row_metrics.py

8047 B；SHA256 b986c5004ce9a4f37f55785273538dc9c0a38d4c23a7b9c43820c65ea5dfc0af。

入口：def bump(work, key, amount=1):（L11）；def score_row(arrays, target, label, work):（L15）；def expectation(numerators, values, integral=False):（L41）；def interval_score(numerators, rewards, cache, work):（L46）；def evaluate(arrays, new_registry, saved, saved_row, target, label, record, checkpoint):（L60）。

## S04 — row_ops.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/row_ops.py

5297 B；SHA256 6d0366f9cd3adb29f8a3c8ae14870c8bd1b054a25cd90608f4860bb1be42a5d2。

入口：class State:（L8）；class Decision:（L21）；def draft_row(model, inputs, ledger):（L31）；def choose_token(state, token):（L47）；def actor_row(model, state, ledger):（L53）；def advance_row(model, decision, action, ledger):（L71）；def terminal(state):（L94）；def decision_record(decision):（L109）。

## S05 — endpoint_metrics.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/endpoint_metrics.py

6017 B；SHA256 6014097a2f2d36071ac10ad180ae1d40cd4c382bf9618418f496208831eb3231。

入口：def validate(arrays, registry, record, work):（L12）；def endpoint(arrays, registry, target, label, record, cache, work, checkpoint):（L42）；def output_mass(arrays, numerators):（L64）；def paired(old, new, before, after):（L75）。

## S06 — endpoint_pass.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/endpoint_pass.py

5015 B；SHA256 cb3557871c7cb147a2b7830f70a3d26cf7fc51f92f6015f2099dcc39256e3196。

入口：def failure(error):（L14）；def stacked(pairs, indices, ids):（L18）；def pair_attempt(seed, index, model, edit, public, targets, labels, ids,（L29）；def evaluate_seed(seed, model, edit, public, targets, labels, ids,（L73）。

## S07 — root_acceptance.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/root_acceptance.py

5527 B；SHA256 4a0714ecd4707ec0eb9d622d61bacef68fd851e3323b829a17e4b9daadae6852。

入口：def actual_moment(arrays, metrics, cache):（L13）；class RootAcceptance:（L27）；def __init__(self, seed, work):（L28）；def add(self, index, identifier, arrays, metrics, cache, pair):（L36）；def finish(self):（L62）。

## S08 — hard_mac_actual.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/hard_mac_actual.py

3328 B；SHA256 f3734330b622a7f42c673da296627e41369c0ea35f09e9d38ca8e4ab18d54359。

入口：def from_tables(index,identifier,before,after):（L10）；def live(index,identifier,arrays,metrics):（L36）；def trace(endpoint):（L50）。

## S09 — endpoint_row.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/endpoint_row.py

7242 B；SHA256 80d8bcd749dec4f9d00137339f8d71e1086be5df0b05046e3ae6b93ba5304552。

入口：class EndpointLedger(Ledger):（L13）；def __init__(self, model, checkpoint, tag):（L14）；def call(self, kind, name, *args):（L18）；def initialize(arrays):（L23）；def attempt(model, inputs, spec, edit, checkpoint, record, arrays):（L37）；def node(probability, family, position):（L54）；def actor(state, suffix, position):（L63）；def leaf(index, state, image_index):（L71）。

## S10 — positive_midpoint.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/references/positive_midpoint.py

4051 B；SHA256 5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8。

入口：def require(condition, code):（L11）；def compile_positive_midpoint(probability, grid_size=MAX_GRID):（L16）；def select_cell(compiled, cell):（L73）。

## S11 — endpoint_law.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/endpoint_law.py

1013 B；SHA256 8a6003079e24018f610ed6b4ecb720f79c81a760c05b645ceee9b04d42073714。

入口：def history_law(registry):（L9）。

## S12 — exact_law.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/exact_law.py

5502 B；SHA256 7d55d8a2905880359ae0d736a65183cb523162fd457b22ea8fe03d79cd3fe436。

入口：def require(condition, code):（L14）；class ReferenceNode:（L20）；def ceil_fraction(value):（L25）；def reference_node(values):（L29）；def registry_from_arrays(arrays, row=None):（L48）；def history_law(registry, arm):（L64）；def emit(index, steps):（L75）；def compare_laws(old, new):（L106）；def limbs(value):（L116）；def fraction_hex(value):（L121）。

## S13 — candidate_gate.py

路径：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1/source/candidate_gate.py

3868 B；SHA256 c45450c0b89c28761263f23a82b0200f53411fbc78343e6b027f74ad14566325。

入口：def candidate(original_bias_hex, direction, gradients, k):（L10）；def inner_actual_gates(summary, root_prediction):（L42）。

## S14 — robust_word_slot.py

路径：/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_word_bridge_review_v1/robust_word_slot.py

11141 B；SHA256 715cfd1f0bccb9f6a140393e23bc271a8b8654355c3455ba18656d18e850c8bf。

入口：class WordWork(Bounds):（L18）；def __init__(self,checkpoint):（L19）；def prepare_matrix(records,identifiers,coordinate_order,checkpoint,observation):（L27）；def digest(values):（L59）；def inputs(matrix,original,checked,k,work):（L63）；def build_words(old,point,radius,work,saved):（L99）；def metrics(matrix,point,old,k,t,radius,rounded,proposed,inward,work):（L134）；def run(matrix,original,checked,k,checkpoint,observation,saved=None):（L175）；def form(matrix,original,checked,k,checkpoint,observation):（L201）；def verify(matrix,original,checked,k,saved,checkpoint,observation):（L205）。

## S15 — e96_staged_decision.py

路径：/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_core_review_v1/e96_staged_decision.py

5171 B；SHA256 b1ca5a9b216953085610567c771922777a77ba6f463b5cbb4fa7bc07d3b5d718。

入口：def assess(summary,proposed,observation):（L10）。

## S16 — e96_saved_reference.py

路径：/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_core_review_v1/e96_saved_reference.py

1955 B；SHA256 70cda83f9f8ad3ca546b88e3e72842117f3b01226afe2ef76e759d9bbefe0103。

入口：def slope(boot,proposed,child,observations):（L8）。

## 范围限制

S13仅复用 inner_actual_gates；其中旧64 candidate()不是新96形成入口。S07的actual_moment被S01调用，旧RootAcceptance不是本轮新独立入口。S10/S12说明返回F64归一和整数律，未将它们当理想实数图。S14形成与核验实际96存储步，S15/S16才消费p/p4与实际五门。

本稿不预填当前端点H、结果、鲁棒分类或任何后处理实际费用。r2 dispatch最小修复见其独立SOURCE_MANIFEST；它不改变本稿依据的16份数学/物理源码。
