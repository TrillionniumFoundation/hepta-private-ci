# 真实模型副本事务：正常 fresh context，revision 03

## 当前状态与父结果

此目录是 SOURCE ONLY。r2 的全部源和实际 AST 0 原件保留；其最终文件计数遗漏已在本 r3 修复，r2 从未派发事务。旧 Core v1 的 checkpoint_snapshot.py 与 model_snapshot_owner.py 原字节复用；旧 tap adapter 保留在父 source_v1，未发表或执行。本修订直接消费已修复 HIAAgentService.invoke_lease 的 process_output，不替换 runner，不修改服务或安装选择。
旧 12+4 的实际 H 为 1a2a6d41e46-d253-19274、exit 0；其 12 word cases、4 ABI 拒绝属于既有独立结果。旧 negative_u64 的 completed/incorrect 和旧 UNKNOWN 均不改。本次不重跑 12+4。

## 不能省略的新准入

旧 context 的 max_total_wall_ms=180000，_budget 以 contexts.created_ns 判断；复制关闭的 SQLite 和 artifacts 不重置 created_ns。旧 context、journal 和 receipts 全部作为历史保留。原 Adopt 请求只用于识别旧 context，绝不派发。
新自有 run_v1/transaction/state 从原 104 文件逐字复制，先后核原件不变，然后在副本内正常创建 fresh context。新 context id/created_ns 由服务产生，不手写数据库或 slot 表。
共 8 个准入 tool 调用：workload artifact、cost artifact、context、candidate、Core verify、emit、machine verify、evaluate；第 9 个正常 tool 调用是 adopt。新 workload 仅取真实 64-word bias 的第 0 字，expected=observed=旧字、replacement=候选字，预期返回 replacement。它用于新 context 的必要正常准入，不替代已通过的 12+4。
源码 artifact 702 B/SHA 5fe5a3c7…、Core ad153491…、ELF 13728 B/1fee9669…均保持。原 objective 221 B/b5a7dadb…明确 allow_unchanged=true、require_net_benefit=false；新 cost artifact 仅将 expected_invocations 从原 0 改为 128，外部成本仍 unknown，不声称净效益。
必须真实产生绑定新 context 的 Core、build、encoding、lowering、evaluation receipts。新旧 receipts 不能互换。正常 _required_claims/_native/_build_inputs/_verification/_reference_adoption_evaluation 均保持原门；新 slot 仅在这个隔离 store，初代 expected generation/epoch 均 0。

## 最小实际工作及完整证据

新准入预声明 2 次实际构建（emit 与 encoding 再构）、4 个 linker commands、5 个 SMT queries、baseline/candidate 各 1 个 reference 与 1 个 Native 案例。完整查询、证据、构建输出及 4 receipt/8 子流均保留在新 store。失败、unknown 或不完整立即停止，不伪填后续计数。
正常 adopt 后 acquire 一份 lease。事务恰 64 正向字调用、64 逆向字调用，共 128；加准入两次，共 130 Native calls。每次调用使用既有 invoke_lease 的返回 process_output，核 binding、lease、generation、artifact、单案例 report、实际双流、return 0、group absence 与完整性。Native 测量纳秒、Host 调用墙钟、普通 tool 成本表和事务预留分别记录，不能相加成统一性能数。
全部真实模型 forward、训练、Linear 调用和对应 MAC 均 0；整数字函数不执行 F64 continuation 求值，也不提供硬件 CAS 或 64 字原子 CAS。

## 模型与 Host 事务

MODEL_INPUTS.json 原 29901 B/87db7e30…逐字复用，固定 STEP600/actor/generator、7103/k4 的 PROPOSAL/MODEL_ROLES/CANDIDATE_BIAS 以及真实 loader/model 源。读取限定 NPZ/NPY 字节，不导入 Torch/NumPy。
完整模型为按固定 role 排序拼接的 21-role/119864 B；唯一选择是 parameter::theta.image_refiner__2__bias，64 个 f64le、512 B、区间 [75672,76184)。802 B NPZ 容器不是 512 B payload。所有 20 个未编辑角色逐字保持；原完整候选 checkpoint 不存在，此处由固定原角色与唯一候选 bias 重建副本。
锁与整批版本由已有 SnapshotOwner/ModelSnapshotOwner 承担：ready(g0,e0,parent)→staged(g0,e1,parent 仍 active)→committed(g1,e2,candidate)→restored(g2,e3,parent)。_publish 仅调用父 _finish 和期限检查，不清 ledger.await_decision，因此 commit 后可正常逆向。
完成后核全 21 角色、全 119864 B；完成 key 重放只返原 reply、不调用 Native；同 key 换请求与旧 parent 的新 key 必须拒绝且 head 不变。最后正常 release 同一 code lease。模型状态与代码 slot 的 generation 是不同对象。
这验证真实模型字节上的隔离提交/恢复，不采用科学质量，不修改生产权重，不改 Final Native V3，也不宣称全局 NDU。

## 时间、资源与失败

新 context 总 1700000 ms、每 Native 10000 ms、子进程地址空间 256 MiB。fresh admission 有 300 s 返回门（逐调用前后核；不是对每步另建强制抢占时钟）。事务预算 1330 s，含 128×10 s 的预留与原 cleanup reserve；开始 stage 前必须尚余至少 1335 s。
worker 总 1700 s，旧 owned_command 对子进程等待上界至 1710 s，outer 总 1750 s，H 总 1800 s；H CPU 200%、内存 1 GiB。实际快于预留则另报，不写成 180 s 或原预算保证。
输出目录采样上限 64 MiB；写完 OUTPUT_MANIFEST.json 和 RESULT.json 后再次扫描实际完整库存，核 final_count≤2048 与 final_bytes≤64 MiB，不能在 2049 时提前停止后声称得到完整计数。成功 stdout 写入实际 final_count 和总字节；后置门失败保持真实非零，早先 RESULT 不覆盖它。普通子流各保留上限 4 MiB。invoke 内既有 journal 限 stdout 2 MiB/stderr 64 KiB，属于保留字节上限；最终全局输出超限仍真实失败，不声明所有流无限可收。全部 partial 原件保留，不自动删减。
旧 owner/byte_inputs/owned_command 原字节复用。每次 Native 发出前后均有原 word ledger intent/observation；故障锁存 unknown，不自动逆向、release、换 key 或重派。Outer 收真实 child return、wait/ECHILD、group absence、双 EOF，并再次核所有源、45 runtime 文件、4453 repaired tree 与原 104 state 文件不变。
RESULT 内 elapsed_before_result 是写入前窗口；stdout 报含最终结果写入窗口，两者不相加。成功还要求最终 fsync/flush 后期限和真实 H0/完整终态双 EOF；旧 RESULT 的 passed 不能覆盖后置失败。

## 执行前唯一实际填值

Root 审阅、发布完整绑定与正常分支逐字读回后，在本目录 create-only 写 PUBLICATION_RECEIPT.json；模板中的 source_commit/full_content_readback 必须来自实际观察。精确请求只填该回执的实际 SHA，不改 SOURCE_BINDINGS、预算、key、模型输入或服务参数。run_v1 必须不存在。
本轮仅源码字节构造/读回及根代理明确授权的八模块 AST 解析；实际 AST 请求、终态和结果单独留存。不 import 候选，不运行测试、构建、SMT、HIA、Native 或模型。正常事务仍须根代理真实发布回执和唯一派发。
