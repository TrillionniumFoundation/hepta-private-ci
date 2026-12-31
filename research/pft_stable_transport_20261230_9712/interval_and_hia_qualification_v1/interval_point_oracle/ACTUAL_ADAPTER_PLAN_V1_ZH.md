# 同源 interval actual 适配器计划 V1（尚未执行）

## 冻结对象与已有证据

新 core 为 interval_arithmetic.py（a7a773cdc8b0fd52af189f4d9c539eff9a7b3c64967684810d666dd358f71483）、
interval_point_oracle.py（d244566179d80e67c8779a083d78dabeff091b484aa6f2634a59996bebd27f71）、
interval_solver.py（371f816fc208ad0def7e7479f0fb0772db462577f85f25c8e1aff305bbed535a）。
资格原21尝试15通过、补充6/6；保留6次独立参考脚本笔误失败和两轮成本。
共6次新small solve尝试/5成功/1预期预算拒绝，2次旧small solve完成且未重复。
参考脚本修复不改变三个数值核心。真实NPZ、模型、候选构造及interval actual均为0。

已只读核过旧exact actual公共终态：
POINT_RESULTS.public.json 38881 B，SHA42cf3964f5c24d91ebe2128af787af4a92a5d452a5b7d785bcf0ed6e8f6f03bf；
OPERATOR_COST.public.json 2732 B，SHA8a3404a89b5f6762c8bc553811bcf8aae1d49949e1c75840661d69c95bf03802。
前者 completed、result_valid_for_claim、source_input_bindings_unchanged均true；
后者 status=completed、exit0、terminal_unknown=false、child_terminal_confirmed=true。
这只是原结果读取，不重跑旧solve，不读其私有witness或任何数组。

## 相同数学实例的绑定

复用未改的 point_actual_binding.py（5fbbe94d91db50974ac4366c4d415d90aa7e0102114a0fb734b7897d6c1c2a5b）
中 bind、envelope_columns、load_w。保留已合格metadata、sealed visible全764列/1619段、
parent、十artifact、物理row4..767、basis与原Gram/c、w来源的完整核验。
不重建hull、不重算Gram、不新建basis，不重新调用旧exact solver。

旧verifier含旧core/context身份，继续原样解释为父绑定；不能改CORE_SHA或把新core冒充旧core。
另生成新context，canonical绑定：
1. 完整旧绑定身份及原sealed ledger context；
2. 全部4×191列ownership映射与物理rows；
3. 精确Gram/c来源语义、w archive/member身份、h来源和完整范围；
4. 三个新core SHA、协议schema、二进制64条件、Fraction转换核验语义；
5. 精确 target_gap=1/1000000、max_rounds=96及全部caps。
查询/响应只能使用此新context，旧exact响应不可跨协议重放。

旧原始输入仍按独立冻结路径/SHA只读snapshot。唯一数组反序列化是原coefficients NPZ里的w一次；
不解码a0/a1/v、权重或模型参数。所有元数据/原字节读取与w decode分别计数。
从继承Gram与w准备时核c一致。只有一个新interval solve调用。

## 新runner与执行边界

新增 interval_actual_runner.py，不覆盖旧runner、旧协议或旧终态。
所有来源/source在导入前按immutable bytes核验；arith→point→solver按冻结顺序装载，
不让环境里的同名module替代已核字节。新context独立构造，不monkeypatch旧binding常量。
请求与协议均新身份、独立输出目录，禁止自动科学重试。

新的薄operator可原样复用已合格cleanup/BOOTSTRAP/constrain语义，保持可追踪的终态/kill/reap。
拟用与旧实际同一资源profile：1CPU、1thread、512MiB、CPU120s、wall180s、文件64MiB。
当前只是计划，实际profile和协议仍由root独立审阅。
若方向uncertain、round_budget或gap未达，返回真实合法界及target_gap_met=false；
不得把bounded状态描述成达到目标，不静默exact fallback。

任何失败保留 partial attempted/completed、源前后读账本、子进程真实成本；
未知终态不重发、不释放或覆盖输出。源码/输入前后身份不一致则claim invalid。
source/math不修改旧实验。

## 公开结果与比较

公开 lower/upper/gap、best_u/bracket、cutoff、distance² bound、终止原因、目标满足状态、
每一轮query逻辑bytes×4与每response实际bytes/SHA、全部计数。
初始Fraction转换/PSD/ell/c/序列化成本记录在preparation wall/CPU和whole-child；
初始逻辑输入包实际bytes/SHA另列。
physical_network_measured=false、initial_distribution_measured=false；
initial_serialization_measured=true；单进程4逻辑worker，不声称物理去中心化性能。

以原completed exact public结果作只读对照，严格核同parent/十artifact/完整binding、
旧输出及operator的互相SHA关系与终态，再做精确有理enclosure overlap检查。
旧exact solve调用数为0；旧原结果不因新比较而改写。
比较两次已发生的whole-child wall/CPU、核心准备/查询分解、逻辑通信及不同误差目标；
单次运行的observed ratio不是重复benchmark，也不代表全LLM训练加速。
interval目标1e-6远小于已有stored-family gap，只是选用精度的动机，不自动迁移存储下界。

公开文件不含w/Gram私有细节、私有路径或原始输入；private witness保留完整来源与查询trace。
该结果仅限同一all-feasible-κ理想族，stored/global-F32/全LLM最优均不声称。

## 最小新适配器资格建议

不重跑旧31、26或新21+6。
新增边界资格只覆盖新context含ownership与numeric profile、旧completed结果绑定错误拒绝、
新module roster/hash拒绝、target_gap/uncertain status正确分类和真实CLI一成功一身份拒绝。
全部用合成metadata/stub，无真实NPZ；冻结后root复核，再由root唯一实际执行。

