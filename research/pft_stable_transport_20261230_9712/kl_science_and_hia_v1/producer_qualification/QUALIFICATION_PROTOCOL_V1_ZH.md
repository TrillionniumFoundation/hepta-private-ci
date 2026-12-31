# KL 比较新有限资格：协议 V1（待执行）

## 1. 固定范围与状态

本资格只检查新增 KL 构造、跨文件接口和有界外壳。它不是模型实验，不复跑已完成的 V3 112 次 forward、原 4 NPZ capsule 预处理、此前 8/48 capsule 资格或旧 loader/lineage 套件。

生产原字节：PUBLIC_KL_COLAB_V1.py 156157 B，SHA256 3b987362a191bdf6d7a9b6d41798177592d376f9d192eff8d5e487ba2cfc0097；SOURCE_FREEZE.json 3096 B，SHA256 641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1；source ZIP 97910 B，SHA256 113560bf34034ef8242f02c2de6d0740296f5729d741cb1f7aa703c678fe9237。四个新增资格 Python 文件、生产 21 文件、生产 freeze、生成入口、未展开模板和 source ZIP 均在独立资格 freeze 中绑定。request 自身再由完整 SHA 绑定，并引用该 freeze SHA；无循环自签。

当前是源准备。主线程审阅准入后才运行固定 argv 一次。失败、timeout、未知终态或结果写入失败均保留原目录，不自动重试或清空目录。

## 2. 八组 52 个新增 case

| 组 | 数量 | 本次风险与独立期望 |
| --- | ---: | --- |
| 真实 metadata 前置链 | 9 | 正常 case 进入真实 perform，以 AST 确定首个 NumPy import 行并在执行该行之前停止，不是 mock perform。其余 mutant 在任务自有副本中重新绑定 fixture hash，使它们到达 policy 类型、未知字段、EOS、目标前缀链、保护重复、F32 nonfinite、段 shape 和 byte pin 的真实门。 |
| 新精确投影 | 8 | 手算 Fraction 期望涵盖已可行点、全活跃、单编辑竞争、outside 活跃、outside 系数小于 1、tie 最短活动前缀及目标置换；不用另一个同算法生成期望。 |
| 部分计数与拒绝 | 10 | 规范化、目标类型/位置、alpha/rho、非 Fraction、8192 bit、非空 trace；另两个明确故障注入：WORK_CAP 暂改 1、clock 抛 OSError，随后恢复属性。不是正常 4096 cap 被真实耗尽。 |
| F64 实现接口 | 5 | 极小正有理数 log、手算保护最小 lift、两种 rank 拒绝、合成 12×128/32×128 几何的绝对分数锚定。故意令 native 分数与 F64 线性分数有偏移，检查最终目标是 ell*。 |
| 原生 F32 指标 | 8 | margin=1、次正规引起的 float32 减法假通过、argmax 最小索引 tie、编辑 signed zero、outside signed zero 拒绝、手算 oscillation²/8、近似下溢和 KL(parent||candidate) 方向。 |
| 新 raw 格式 | 2 | 32 行合成 stage 与合成 patch；真实 writer 配独立 ZIP/NPY header/payload 检查，ZIP_STORED、无 extra、明确字节上界；不用 numpy.load。 |
| 外壳与 C2 接口 | 7 | 生成入口 source admission；真实 write_json 三字段结果进入真实 check_science，sentinel 在任何 stage NPZ 读取前停止；错 path/额外键/错 bytes 拒绝。另检查迟到 exit0、无 handle 未知成本、总日志预算、真实非法模板 CLI、ZIP 缺 S_IFREG。 |
| fetch 新边界 | 3 | 固定资产 roster；实际 fetch.main 对本地 config 缺失/不符在 HTTP 前拒绝，保留 attempted/returned/bytes。 |

52 个名字及顺序写入 request；实际报告必须逐一相等且全部 passed。断言计数按真实执行记录，不预造计数。组间异常保留，后续有限组继续记录；任一失败使整次失败。

## 3. 可信边界

投影期望为手算有理数。core 的 KKT 校验不证明输入概率是真实 softmax 的严格区间；F64 lift/log/exp/cast 不使 native F32 候选成为精确 KL 全局最优。

资格使用固定本机 Python 3.12.16、NumPy 2.3.5，解释器 /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3。它不同于生产 Colab 冻结环境；生产版本、模型加载、tokenizer round trip、原生门仍由新正常科学请求验证。不安装依赖。

先完成真实 stdlib metadata 链，再导入 NumPy。torch/transformers/tokenizers/safetensors 的 import、网络 socket、未批准进程、checkpoint 扩展名和 fixtures 外 .npz 打开由 audit hook 拒绝并登记。只读已有 capsule 字节以核 metadata，不重读原科学 NPZ，不用真实 capsule 几何构造候选。

真实 perform sentinel 只覆盖 NumPy import 前，不能背书模型生命周期。outer 正控制使用明确合成的先决记录，只证明真实 writer/receiver 身份接口。其余 supervisor mock 均标 fault injection。

## 4. 计划动作与费用

预定 core 入口 30 次：8 手算、10 拒绝/trace、12 合成构造；其中成功预期 21 次、拒绝 9 次。最小 lift 4 次、SVD attempted/returned 7 次、合成 construct 1 次、F32 cast 1 次；构造 108 个 scalar log 加极小分数 2 个 log。两个合成 NPZ 各写一次、各用 ZIP 读一次，numpy.load 为零。合成下溢测量含 50304 个 exp 参数。这是有限计划动作，不等于全部 Python 指令或 I/O 成本。

唯一真实子 CLI 是未展开模板，PAYLOAD_BYTES 保留字符串占位符，须在 source admission 拒绝并退出 1、phases 空、模型/科学入口为零。它与正常 actual.py 的 import/source 解包区分；不得称作科学请求。

资格子程序：单 affinity、nice≥15；CPU soft/hard 40/45 秒，AS 768 MiB，单文件 8 MiB，NOFILE 128，CORE 0。父 operator 监控子进程 60 秒 wall，迟到 exit0 仍拒绝；冻结 helper 另有最多 5 秒 cleanup、1000 次 reap 上限。75 秒为父级计划预算，不放宽子进程 60 秒。内层非法 CLI 独立 5 秒监控和最多 5 秒 cleanup。

完整 wait4 CPU/RSS 包含子程序已回收的非法 CLI 费用，CLI 与 case 费用只是子集，不再相加。operator 自身成本从 main 到 receipt 序列化前，不声称整个解释器退出成本。无 handle/未知终态时完整 CPU/RSS 为 null，已观察 reaped-child 费用另存。资格、原 capsule、V3 模型、后续 KL 科学成本分开。

## 5. 失败保全与一次性执行

create-only actual 目录；执行前、子程序前后、父收集后核源字节。case entered/finished JSONL 保留部分进度；CONTROLS.private.json 保存真实断言、异常、I/O、故障注入和局部成本。OPERATOR.private.json 保存原终态、cleanup、source 前后、结果/日志 SHA 与完整 child 成本。

event 单条≤64 KiB、总≤1 MiB；controls/operator 各≤1 MiB、stdout/stderr 各≤1 MiB。超限失败并保留已有字节，不删改或伪造缺失报告。普通 Python 异常也写 partial；SIGKILL 或 receipt 无法写时只报告父级实际观察，不补造通过。

资格源与 request 在执行前保存 Library。有限资格通过只允许主线程考虑固定正常 Colab 请求，不自动科学派发、不修改新 32 文本/候选/阈值。完整失败历史单独保留。

