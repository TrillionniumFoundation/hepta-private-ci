# 历史 HCSN Python 源码复核与连续编辑的保护条件

**最值得移植的是累计锚点和逐代验收。** 历史实现已有两套机制能约束连续编辑，一套把旧约束重新纳入求解，另一套显式保留旧设计矩阵的零空间，并在改写后重放任务。另有一个来自外部唯一事实的四代写入循环。三者都需要外部提供目标、事实或评价器。此处能核实程序怎样写，尚无依据把这些机制扩展为可自行发现任意目标、生成新器官或无条件自我升级的能力。

## 审计范围与复现

按 [历史对象清单](history_inventory_ZH.md) 生成的顺序固定前 1,200 个不同 Git blob，覆盖 1,195 个不同路径，代表来源分布在 43 个尖端。按路径优先抽取，比例不能外推到全库。同一内容的多个尖端由清单选择一个代表。队列行第三格的零是未知尺寸占位。脚本从本地缓存重新读取实际字节并计算 Git 对象 ID，随后只构建 Python 语法树。没有导入或执行历史程序、调用模型、加载其动态库、访问网络、训练或操作设备。

| 固定项 | 值 |
|---|---|
| 8,702 项优先队列 SHA-256 | `8366cfa2f89796c76138de663987989c722b312e29c2adf6e52a6d06860af1e1` |
| 首批按序绑定每条 Git ID 和源码 SHA-256 | `cfd79d0fb046d844e069d8360dce1524c402ef6ee534c98e34afec3b0664ca22` |
| [解析脚本](history_python.py) SHA-256 | `36e4a0deba798e1c77e2769afc96f1c4e2e0e62f70556d479310b45a281ec9b4` |
| [首批结果](history_python_1200.json) | CPython 3.12.16，8,308,048 字节，Git 验证 1,200，AST 解析 1,200，警告和解析失败均为零 |

从本报告所在目录运行。第二条命令适用于全部对象到齐时，分片可用 `--start 1201 --limit 1200`。任何对象缺失、路径是符号链接或内容与清单不符都会中止。UTF-8 解码、语法或递归深度错误按队列行单列。其他 Python 小版本可能改变解析结果。

~~~sh
python3 -I -B history_python.py "$QUEUE" "$CACHE" /tmp/first.json --limit 1200
python3 -I -B history_python.py "$QUEUE" "$CACHE" /tmp/all.json --limit 8702
~~~

行号和队列序号从 1 起算。结果中 `first_witness_rank_tag_line` 每行记录队列序号及一组“标签号、首处行号”，标签号从 0 起算，见 `tag_names_zero_based`。路径、Git ID、提交由同一队列回查。`local_edges_rank_caller_call_callee` 只列下文的提案与采纳、再提案和反馈门控关键边，三元组为调用方定义行、调用行、被调方定义行。解析器另含七条合成语法对照。独立重算对象 ID、内容绑定和逐项计数均一致，给验证器传入错误字节也按预期被拒。

## 语法证据的强弱

首批有 463 处类定义、7,268 处函数或异步函数定义、831 个 lambda。共记录 127,104 个调用表达式，12,667 处可按同文件唯一顶层函数名或同类方法名配对，形成 6,797 条不同的调用方与被调方组合。装饰器、默认参数和基类表达式未进入函数体统计。动态分派、条件定义、同名遮蔽、跨文件别名及控制流均未完整解析。下面每项计有相应语法的不同 blob，各行允许重叠。

| 内容 | 初筛 | 进一步核对 |
|---|---:|---|
| HIA | 85 个标识符匹配，71 个导入匹配 | 47 个含装配或指定 HIA 接口调用，43 个还含 ctypes 加载语法，未证明两者运行时相连 |
| PFT 与 Theta | 19 与 29 | 标识符可来自测试或普通角度变量。前者有 11 个落在测试或资格核验命名路径 |
| 直接赋权 | 2 个命名工厂 | 1 个同体含数值和约定参数名写入。另一个使用字典下标，人工复核也确实写了权重 |
| 编辑 | 26 个编辑函数定义 | 15 个同文件有线性求解调用，14 个有保护相关标识符 |
| 提案和采纳 | 11 个提案定义，7 个采纳定义 | 4 个同类定义二者，2 个同一函数内直接调用这两个本类方法 |
| 反馈与撤回 | 5 个含指定反馈或演化定义 | 1 个函数体同时出现本地 gate 调用和撤回调用 |
| 分裂和分化 | 9 个含 split 或 divide 定义 | 1 个同类另有 differentiate，且同文件有直接权重工厂 |
| 梯度和优化 | 50 个含 backward 或 autograd.grad 调用 | 37 个同文件含约定命名的优化器 step，35 个在同一函数体 |
| 设备 | 134 个含进程调用，40 个含 CUDA 相关调用 | 2 个用字面设备命令启动进程，均为 X11 试验窗。所列 GUI 或手机 API 直接调用为零 |

210 个路径符合测试或资格核验文件命名，13 个提案和采纳调用同体的对象中有 7 个落在这些路径。名称命中会误报。第 280 项 [split](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_evolve_20261229/editor.py#L45-L50) 划分数据源。反例也揭示漏报。第 239 项 [literal_weights](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/core/provider.py#L107-L125) 把驱动、时间、门和输出矩阵写入名为 t 的字典，未命中约定参数名。合成的永不进入分支中即使写着反传和更新，语法规则也会记录它。任何命中都不能证明训练发生、调用成功、运行位置或授权状态。

## 经人工追踪的实现

### 分裂、角色和累计字段

提交 `4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0`。

- 第 571 项 [直接赋权](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/model.py#L42-L81) 将明确列出的仿射式写成角色、4 个读出、特征三维数组。[角色与状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/model.py#L180-L230) 支持一次 2 至 64 个子体，复制 b、ready、memory 和时钟，沿用权重、算术后端和代数。分化选择已有角色头并改变作用域。仅在预算为正且选定 Decision 或 ActionProposal 时可偏离 WAIT。跨代状态迁移要求同核心、同算术、同作用域。重复从同一父体分裂时子序号可复用，不足以证明全局唯一谱系。
- 第 26 项 [编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/editing.py#L42-L113) 用角色均值与残差构造共享字段，对不可编辑角色用整组基向量固定父代算子。调用者明确传入角色、特征和目标。新头实体化后使用绝对和相对容差各 3×10⁻¹⁰ 检验目标，受保护角色的最大权重变化限定为 4×10⁻¹⁰。采纳时校验父代并重建候选。
- 第 28 项 [字段求解与采纳](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/field_edit.py#L190-L280) 将旧约束与新约束合并，在带度量的空间内用三角求解与 SVD 求相对先验的最小改动。提交前重查所属实例、代数、来源与内容摘要，旧约束和目标必须仍为完整前缀，再以实际权重复算误差。第 26、28 项恰好是脚本发现的两个直接调用本类提案和采纳方法的文件，均属于同一条实现链。浮点约束的通过不保证所有定点运行轨迹和类别都不变。
- 第 19 项 [桌面效果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/desktop_effect/gui_effect.py#L86-L145) 让模型选择阶段，宿主向自己的测试窗口输入协议给定的文本并核对回执。第 22 项 [单调时钟版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/growth_runtime/desktop_monotonic.py#L94-L146) 加入观察时效和实验者续期，另有同信息规则对照。此处只核对脚本，未重新执行，不能据此推断任意电脑或手机应用操作能力。
- 第 21 项 [手机宿主程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/growth_runtime/phone/phone_host.py#L36-L94) 经嵌套函数封装 ADB，向指定设备传入计算程序及数据并核对返回摘要。字面命令扫描漏掉了这个间接调用。第 25 项 [手机核验程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/growth_runtime/phone/verify_phone.py#L68-L105) 以 CPU 状态、动作和同信息规则为参照。这条路径的目标是手机端推理一致性，没有由模型选择并完成跨应用任务的终态证据。

### 保持、采纳和回滚

第 380 项，提交 `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` 的 [preserved.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/sequential_preserved_edit_20261227/preserved.py#L154-L273)。以旧设计矩阵 K 的数值零空间基 Q 约束增量 Δθ = QZ。满秩会拒绝非零改动。新设计 X 要达到残差 R，至少要求 R 位于 XQ 的列空间内，程序先检查最小残差，再用带岭项的解检验半径与误差。采纳时复核 KΔθ、真实单步目标、调用方提供的旧新回放、损失改善和版本一致性，通过后才把 X 追加到 K。评价器可信度、重放范围和数值容差都属于前提。它给出了比只对冻结基线检查更强的**累计保留过程**，仍不能保证未来未覆盖输入正确。

第 126 项，提交 `f96ac595e14585f6d0046560e5a5497211817065` 的 [typed_knowledge.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/r2/knowledge/typed_knowledge.py#L209-L272)。每个可变键必须给四个系数，显式直写和受保护求解结果必须相符。采纳时按当前父代重新提案并比较载荷，回滚恢复快照权重后仍递增代数。默认保留未更新的键，接口显式标注无生产授权。复用点是防止陈旧提案覆盖新状态。

### 实际反馈写入的边界

第 541 项，提交 `9aa6cccb65760ae3d9260a7a61d0a7549063c3fd` 的 [lineage.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/tools/hcsn/fact_feedback_20261229/lineage.py#L29-L96)。程序设定四代，按查询主体编号模 10 的余数 0 至 3 选择反馈组。按余数 4、5 选择保护组，只要求其中原先走完的路径输出保持相同，另核对无效查询和旧槽字节。临时写入后先恢复父代，再按通过条件重写并核摘要。保护依据是路径完整性和旧输出相等，尚未证明旧答案本身正确。

为确认跨文件调用，另验同尖端第 1,457 项 [source.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/tools/hcsn/fact_feedback_20261229/source.py#L16-L66) 和第 1,362 项 [write.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/tools/hcsn/fact_feedback_20261229/write.py#L9-L66) 的 Git ID 与源码，两项未加入首批统计。选择器定位首个未回答的关系，只取外部原始三元组有唯一值且当前缺失的键，受容量限制。写入器要求空槽，修改对应驱动行、偏置及输出列，保留撤销信息。该机制实现了由失败触发的有限增补。事实值由外部提供，排除相同查询路径不等于排除所有重叠三元组，不能据此推论开放域知识发现。

## 本轮反馈编辑为何仍会退化

以下是对 [反馈权重程序](feedback_cells.py) 的新推导和对 [既有回执](results/feedback_cells.json) 的聚合复算。未重做推理，也未读取语料。假设分词、地址、真值、冻结基线 B 和 HIA 投票语义固定。以 Hₜ 表示截至 t 批已经反馈的所有行，Cᵢ 表示第 i 行的地址集合，Aₜ 表示全部合格地址。每个合格地址的历史标签只有一个，所以任意已反馈行 i 只要命中，全部提名均为其真值 yᵢ。未命中则输出 Bᵢ。因此从版本 t 到 t+1 的旧行对转错数**恰等于**

$$
L_{t+1}=\left|\{i\in H_t:\ B_i\ne y_i,\ C_i\cap A_t\ne\varnothing,\ C_i\cap A_{t+1}=\varnothing\}\right|.
$$

该集合中的记录在新版本失去全部合格信号。若仍保持原提名和无命中回退规则，任何只使用 Aₜ₊₁ 子集的变体都无法挽回这些旧修复，包括单纯删行、调序或提高支持阈值。该结论限于同一地址集合及判决规则。若新证据改变地址空间或改用不同回退函数，需重新证明。

| HWU 批号 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 合计 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 撤销地址 | 0 | 11 | 17 | 13 | 9 | 16 | 12 | 11 | 20 | 109 |
| 旧行错转对 | 0 | 24 | 22 | 24 | 29 | 26 | 26 | 28 | 37 | 216 |
| 旧行对转错 | 0 | 7 | 22 | 21 | 9 | 11 | 10 | 20 | 28 | 128 |
| 新行吸收反馈后的修复 | 64 | 69 | 85 | 84 | 82 | 78 | 99 | 93 | 114 | 768 |

原轨迹中后八次相邻更新没有一次满足旧行零退化。若从某次开始拒绝采纳，后续轨迹会改变，不能直接沿用这八个数。最后相对冻结基线的重放修复为 768 + 216 − 128 = 856。该数含新行反馈，不能当作下一批盲测增益。相邻两次对转错集合必不相交，故第 9、10 批的 20 + 28 给出至少 48 个不同历史行发生过退化的下界，上界为 128。行可以含相同文本，不能推为不同语义或用户数。最后仍修复的 856 行和最后一次丢失的 28 行互斥，所以曾修复的不同历史行至少 884，至多 768 + 216 = 984。

以下复算仅使用已有聚合回执，独立于历史程序。

~~~python
from hashlib import sha256
from pathlib import Path
import json
raw = Path("results/feedback_cells.json").read_bytes()
assert sha256(raw).hexdigest() == "5853c3e2ecc32cfb1521c875cd1202704d45bec06b242e75392eac48ee0462c3"
obj = json.loads(raw)
assert obj["runner"] == sha256(Path("feedback_cells.py").read_bytes()).hexdigest()
last, rows = 0, []
for s in obj["history"]["64"]["steps"]:
    old, cur = s["previous_snapshot_on_previous_rows"], s["archive"]
    assert cur["losses"] == 0 and old["net"] == old["wins"] - old["losses"]
    fresh = cur["wins"] - last - old["net"]
    rows.append((s["revoked"], old["wins"], old["losses"], fresh))
    last = cur["wins"]
losses = [r[2] for r in rows]
assert list(map(sum, zip(*rows))) == [109, 216, 128, 768]
assert max(a + b for a, b in zip(losses, losses[1:])) == 48
assert last == 856 and last + losses[-1] == 884
~~~

**可执行的验收条件。** 固定上一已采纳模型及其回执版本，在候选写入前计算上式的缺口。若缺口非空，可在隔离候选中引入可解释的新上下文以区分冲突，或拒绝候选并保留父代。若原信号已被反证，保留旧父代同时需要单列新证据的失败，不能继续声称新旧约束都满足。若相同可观察输入对应不同标签，确定性单输出无法同时满足二者。获得额外观察或显式暂缓会改变任务，暂缓也不能计作保护成功。通过缺口检查后还应在实际量化、路由与回退逻辑下重放，核验旧正确项、已采纳修复、更新收益、父代摘要和撤销重放一致性。这个条件只覆盖已观测历史，新的独立输入仍需单独评估。
