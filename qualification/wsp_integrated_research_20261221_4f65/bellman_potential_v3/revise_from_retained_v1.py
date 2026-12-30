"""Versioned textual revision from retained, independently reviewed original.

This is not restoration of the lost 10500-byte v2. No science is executed.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/4f65de059a71')
HERE = Path(__file__).resolve().parent
OLD = ROOT / 'neuron_audit/bellman_potential_math_review/ORIGINAL_DOCUMENT.md'
REVIEW = ROOT / 'neuron_audit/bellman_potential_math_review/INDEPENDENT_REVIEW_ZH.md'
raw = OLD.read_bytes()
assert len(raw) == 9678
assert hashlib.sha256(raw).hexdigest() == '955d9217e9005885b479fea76b356c26abcaf19647fd8413f9e64f39b41eea4d'
text = raw.decode()
text = text.replace(
    '日期：2026-12-21，America/New_York。状态：新数学推导与候选问题定义，独立审查待完成。本文没有生成新权重，没有求解、调用 Actor、运行 DP 或启动 HIA。',
    '日期：2026-12-21，America/New_York。版本：v3，基于持久保存的 v1 与独立审查重新形成的明确修订。数学主链已经独立审查通过；本次终端与成本澄清等待增量复核。本文没有生成新权重，没有求解、调用 Actor、运行 DP 或启动 HIA。'
)
text = text.replace(
    '把非终端状态按拓扑次序排列。候选的 P_π,l 是非负且幂零的矩阵。相同终端下，',
    '把纳入比较的全部决策状态按拓扑次序排列，包括最后时刻的 STOP/Call/Put 等决策。无后继的动作对应 P 的零行，其实际终端奖励与费用仍计入 r 和 A。候选的 P_π,l 是非负且幂零的矩阵。若采用省去独立边界状态的记法，以下无边界项公式只在被省边界的 Δ_T=0 时成立；外部奖励函数固定本身不保证该条件。采用全部决策状态的记法时，'
)
text = text.replace(
    '其中 K 取足够大的有限整数使后续幂为零。终端差值不为零时，将 P 到终端的加权差值加入右侧。',
    '其中 K 取足够大的有限整数使后续幂为零。若仅保留非终端子矩阵 N，则精确右侧为 A_N+P_NTΔ_T，势变量也需保留 b_T≤Δ_T 的边界条件。策略改变末时刻所选动作，可以在固定外部奖励函数下改变终端值，不能把这类策略相关决策误当成差值为零的固定边界。以下占用恒等式与对偶使用包含全部决策状态的记法；若使用 N 子矩阵，对偶目标中的 A 也必须同时替换为这个完整右侧。'
)
text = text.replace(
    '幂零性给出唯一非负 μ；b=Δ_l 与该 μ 同时达到相等目标值。',
    '幂零性给出唯一非负 μ；b 是自由实变量，b=Δ_l 与该 μ 同时达到相等目标值。μ 的唯一性并不推出最优 b 唯一，尤其当部分状态的根权重与可达访问质量为零时。'
)
text = text.replace(
    '候选每次推理新增的状态相关成本属于 r_candidate−r_baseline，应在差值恒等式中明确加入相应即时差。若 Q₀ 已含某类后继成本，再在外层扣同一项会重复计费。未知价格、单位或成本上界不填零。',
    '候选每次推理新增的状态相关成本用同动作差 d_r(s,a)=r_candidate(s,a)−r_baseline(s,a) 表达。在候选实际选中的同一个动作 a=π(s) 上，差值递推为 Δ(s)=A₀(s,π(s))+d_r(s,π(s))+Σ_t w(s,π(s),t)Δ(t)。不能再次减去 baseline 选择的 π₀(s) 的奖励，因为该策略差已包含在 A₀ 中。若 Q₀ 已含某类后继成本，再在外层扣同一项会重复计费。未知价格、单位或成本上界不填零。'
)
text += '''

## 9. 保存事件与版本身份

本次本地执行服务恢复后，旧临时目录消失。先前修订 v2 曾记录为 10,500 字节、SHA256 49622303c8c0d773911ecff590bbe0ac76f0d268e70516f15229d04847451e77，但其完整原字与修订 diff 未持久保存，不能声称已经恢复。当前 v3 由仍在 workspace 的 9,678 字节 v1 与 5,471 字节独立审查重新修订，具有新的实际字节和哈希；它不是 v2 的原字恢复。

共同安全动作完整原件已保存于 Library，报告与代码也在 hepta-private-ci 的 ab29b35dd4da3052207fc9d11a27ef377a2a9403。NDU 目标接口及数学边界完整归档已保存于 Library，代码文档提交为 fb3e706a4086d8b79ca35c250a497c63f621e983。上述旧 /tmp 路径只标识历史执行位置，不代表原件仍在该位置。

N3 缺失评价已报告完整结束，正在独立复核和归档；本稿未读取其全量数值，未据此构造 b。随后以保存的实际策略和值检验势函数时，必须明确同一 baseline 与 law：例如由 R3 差值构造的 b，不能与相对 BP4 的优势 A 混用。若需要改用 BP4 baseline，须从同一状态身份下的实际值重新形成差值，并将这次保存数据运算单独计账。
'''
out = HERE / 'BELLMAN_POTENTIAL_SHARED_PARAMETER_PROGRAM_V3_ZH.md'
out.write_text(text)
record = {
    'schema': 'hepta.wsp.bellman-potential-textual-revision.v3',
    'status': 'PURE_MATH_REVISION_PENDING_DELTA_REVIEW',
    'source_v1': {'path': str(OLD), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
    'independent_v1_review': {'path': str(REVIEW), 'bytes': REVIEW.stat().st_size, 'sha256': hashlib.sha256(REVIEW.read_bytes()).hexdigest()},
    'current_v3': {'path': str(out), 'bytes': out.stat().st_size, 'sha256': hashlib.sha256(out.read_bytes()).hexdigest()},
    'lost_v2_exact_bytes_recovered': False,
    'lost_v2_previously_observed_bytes': 10500,
    'lost_v2_previously_observed_sha256': '49622303c8c0d773911ecff590bbe0ac76f0d268e70516f15229d04847451e77',
    'new_model_actor_dp_solver_training_native_calls': 0,
    'new_value_potential_constructions': 0,
}
(HERE / 'REVISION_IDENTITY.json').write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(record, ensure_ascii=False, indent=2))
