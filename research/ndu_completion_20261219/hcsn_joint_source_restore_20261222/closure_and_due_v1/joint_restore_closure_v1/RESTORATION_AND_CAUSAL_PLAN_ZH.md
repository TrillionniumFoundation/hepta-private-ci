# Joint 原来源恢复与 due-time 验证接线

## 已闭合的源身份

以原 `36e9ddd099e09688593bccf2c32d1dfabc39ac99` 的 `FORMAL_SOURCE_FREEZE_ATTEMPT2.json` 为准，20 件路径和 SHA 全相等：18 文本、2 个 NPZ，共 447,914 B；文本共 2,981 行。两 NPZ 已完整收到并按原字节核 SHA，未解码或运行。七个恢复组全部只加原字节；各组新增 496、467、465、444、475、458、176 行，删除均为 0。二进制仅按原 blob 复用，不伪装成文本 patch。

已核 main cc50 → `a2ec74eec54f9f2f5802e7535e8ba8601e2988ea` 的 6 commits／98 changed paths，相关原路径无新增或修改。原 20 路径在该 main 和审计研究父 `39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232` 均 absent。Root 会只在研究分支恢复；本 agent 没有修改 main、任何 ref 或宿主。实际提交前仍以 Root 的真实父做 absent 检查，不能覆盖并发新增文件。

原清单：[FORMAL_SOURCE_FREEZE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/FORMAL_SOURCE_FREEZE_ATTEMPT2.json)，blob `2f6c5bd19744468f2b1668a89bf3f39b97732bff`。全部恢复映射在本包 SOURCE_MAP，逐文件给出 original path/blob/bytes/SHA。

## 20 件之外的依赖

原运行依靠 Python 3 namespace packages；所核 main/ref 没有 tools、tools/hcsn 或这三个任务目录的 `__init__.py`。不需要为恢复补造这些文件。须让固定 source root 成为模块搜索根，保留原目录层次，不能把文件全部平铺。

| 消费边 | 精确来源／依赖 |
|---|---|
| joint_model → joint_kernel/task/deploy | 三个原相对模块均在 20 件内 |
| joint_train → budget/law/model/task | 均在 20 件内；原 protocol.json 也在其中 |
| joint_data → joint_task + task_value_factorial.task.calibrate | 两任务来源均在 20 件内 |
| joint_task → ContentAdapter/packet/save/sha + legacy fixed_action/public_features | 两个旧 task.py 均在 20 件内；只继承指定函数，不把旧 source-time Owner 当新 due-time Owner |
| ContentAdapter → UPSTREAM_FILES 四 pin | reference.py、benchmarks/data.py、memory checkpoint、baseline table 全在 20 件内 |
| reference.py → next/full_kernel/baseline_table.npz | 按原相对路径加载，已核原 253,216 B |
| 原完整训练／DP | 另需真实 NumPy、PyTorch、SciPy 运行库；本次没有安装或证明当前可用 |
| 本次 due-time 测试 | 另恢复原 joint_inference_package.py 的 fixture_rows；只需 NumPy 及其真实数值共享库，不导入 PyTorch/SciPy，不调用 Rust 动态库 |

ContentAdapter 是通过固定 reference.py 的 `spec_from_file_location` 加载 Python 源，随后调用 NumPy；它不是 Rust 插件加载。NumPy 本身的扩展和 BLAS/LAPACK 等仍必须由 Root 的真实 runtime 门认证。不能把“无额外本地源码导入”写成“没有本机动态依赖”。

## 固定 due-time 源与请求计划

新增测试模块只有 272 行；它与原 141 行 fixture producer 的恢复合计 +413／−0，不改任何任务、loss、decoder 或 Owner。固定 12 名在 PLAN 中：10 项直接调用原状态函数，2 项调用原 `task.Owner` 加真实 `ContentAdapter`。观察 wrapper 只记录调用并原样转交，不生成 decoder 返回。

纯状态例使用原 fixture_rows 的 public 结构，固定成二进制可精确表示的时间／费用：duration=1/4，read_price=1/8，latency=1/16，repair=1/4，delay=2。于是 READ0 后费用 9/64，WAIT 到 due2 后 10/64，失败后 REPAIR 到 tick3 为 27/64。这是状态合同测试，不是实际模型 golden。

实际文件例在新输出目录制造有限工程输入：请求时 slot0 为明确无效 JSON，due 时 slot1 由原 `packet(1,991801,32)` 产生并核原文件 SHA；READ0 必须没有任何 adapter 尝试，WAIT 才实际打开 slot1。成功例只要求 history 与真实 decoder 返回相同，不假定标签等于预测。第二例让 due 文件缺失，保存原 FileNotFoundError、收费、broken 和修复状态。最多一份原 decoder 初始化、一条 32-token FullHX forward/readout；无训练、无 policy 评分、无 expm、无 Native 调用。

固定外层计划为 H60／work45／收尾55 秒、512 MiB、CPU100，仍用 Root 现有 H/owner。源和固定数据每遍 467,155 B，前后两遍；新增输出五件：两包、公用 public 两份和 RESULT。正常／错误都保留测试结果、原 traceback、实际 read attempts/owner receipts 和真实 CPU/wall/memory。原 20 件之外只多 fixture producer 和测试模块。NumPy 实际 executable、包和 native epoch 当前未核，REQUEST 的这些槽保持 null、dispatchable=false；Root 填入既有真实 runtime 后才能派发，不能借旧历史成功填 true。

本测试模块不是自建通用 owner。它的工作钟从模块导入后计起，所有 bootstrap/import 和单次不可中断 NumPy 调用仍由外层 H 计费。Root 应保存完整 argv/stdout/stderr、22 源前后身份及部分输出清单，不能只看 passed 字段。

## affine_markov：存在真实 exporter，但当前 golden 门仍缺

原 `Policy.export` 同时支持 affine_markov，导出 endpoint generators 和实际 duration/drive tables。原训练 archive 索引明确包含五个 affine model.json；原二十权重 Native 资格 summary 也明确有五模型、二十个 affine 配对 episode。我们读到了原资格源码和 summary，不把尚未重新解包的全部 raw episodes 冒称本次独立验收。

当前 `joint_native_full_tests.rs` 的 golden 循环仍只有 renewal/full_markov/gru；旧 build receipt 也只绑定这三 model 和 states.json。更关键的是它按 family 过滤预测而没有保证非空，不能仅加一个 affine family 字符串就宣称覆盖。

计划优先复用原真实链：固定已注册 fit11 的 affine JSON（413,193 B／18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d），原 `fixture_rows()` 的全部 14 public/state，原 `NumpyPolicy.predict` 逐项实际产出 q/belief/mass/bank/logit，再固定新 golden 原字节。无需新训练、重新初始化权重、重算 CTMC expm、读取 evaluator 或选择新数据。完整步骤在 AFFINE_GOLDEN_PLAN。当前 golden actual pins/H 均为 null；旧 states 不能改名冒充新 affine golden。

原真实测试来源：`joint_native_full_qualify.py` blob72ec79805ad918a680bafab0b2dd33ab7630e168；`joint_native_frozen_weights_qualify.py` blob53b23b49710aabf2a525abc4a9df5d1429b2fef9。这些原脚本另需原 Native binary、fullhx.json、公开 fixture 或完整原 MODEL_FREEZE 输入；它们不因 Python 源恢复而变成当前可派发的生产资格。

## 与既有 Cell／Native profile 的边界

已与 runtime_hia 对齐：现有 Cell 库适配器 `e0b9d36cdb9b74a5620be6209033b8d4ea40b4b3` 只携带经 reader/readback/currentness 认证的观察，不是这三种模型格式的通用 loader。Native profile `c4fba2b7ed2cd286aa84226462fb13f0f31b5004` 不自动解释 public43/mass33/bank9。

| Profile | 本包保留的准确语义 | 不能自动推出 |
|---|---|---|
| HCSNPD01 | 原 PEN reader：24-cell scalar f32、8×2 raw trace、10 logits；独立签名／owner 约束 | joint belief、六动作 expected-Q 或 η5 CE |
| HCSNQ001 | 原八-cell、166 参数 full-law QVI 研究格式及既有 fixtures | PEN 权重兼容或 joint-policy-v1 state layout |
| joint-policy-v1 | public43、mass33、bank9；6 actions；TRAIN-fitted decoder law下的 expected-Q 与完成历史 | 全模态生产、无限维递归 NDU、entropic η5、原 Native request 的准入 |

恢复本身不注册新 provider。后续真实接合仍沿 runtime_hia 的单一 per-step provider：显式模型 profile/state → action catalog；真实 request/input/resource → 当次 NDU 可行集；原 FinalUse → completion。缺少这些来源时保留拒绝，不能让调用者填写 posterior 或把 joint JSON 交给 PEN loader。

## 当前验证边界

本次完成了原文、全 SHA、来源 manifest join 和零模糊恢复 patch 重构。没有 H、宿主修改、模型 import、AST、编译、训练、Native 执行或 ref mutation。due12 与 affine14 都还不是实际结果。源恢复只修正可运行源码闭包，不是效能或算法提升证据。
