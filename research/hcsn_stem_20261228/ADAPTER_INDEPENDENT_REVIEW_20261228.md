# Episodic HCSN adapter 独立源审

日期：2026-12-28。范围：compile_patch.py、adapter.py、prepare.py、qualify_scales.py，并核对原 direct consumer、upstream event模型及 memory.py。未改root四个文件。

## 结论

CPU解析MEM4权重与32D DCT左逆读出路径明确，完整parent在CPU逐元素加载并覆盖后才迁到GPU，GPU调用均为评价；没有optimizer、backward或GPU权重求解。新增可寻址记忆从真实V矩阵读取。三尺度功能验收仍是明确知识/数值写入的执行与保持，不能据此称语言知识、通用foundation能力或RSI已完成。

发现一个可复现的state lifetime bug和两个建议在真实GPU验收前修复的证据绑定问题。已增加122行test_adapter.py，5个small-model unittest。只做py_compile，未声称本地Torch实测；远端可统一运行。

## 1. 必修：未消费的过期条目污染state有效期

adapter.consume目前从bank中同scope所有非revoked条目取最小expires_at，包含本次和历史从未消费的记录。例如：record0在t=5过期；record1永不过期；只在t=10查询record1，第一次返回Hit，但新state.expires_at=5，第二次t=11查询同record1被拒绝。这会使有旧过期条目的scope无法正常stream有效新记忆。

该问题已用明确的non-neural forward/Torch stub隔离复现，证据在adapter_lifetime_review_20261228.json。stub仅隔离生命周期逻辑，未提供神经前向证据。首次Hit、state expiry=5、实际消费记录expiry=None、第二次Rejected，mock forward仅发生一次。

建议：本次expiry取**实际Hit返回selected记录**的expires_at，再与旧BoundState.expires_at合并。未来过期的未消费记录也不应缩短状态寿命。被实际消费的旧record跨expiry时仍必须先拒绝、要求reset/replay。

test_adapter.py::test_unconsumed_expired_record_does_not_poison_valid_state精确覆盖此回归；当前源码预期不通过。

## 2. 必修：当前raw保存会遗漏失败前的真实返回

qualify_scales中完整baseline已返回后，先执行all_linear_sites_consumed断言，随后才将baseline数值加入raw；若该检查失败，刚完成的真实模型返回不会进partial_raw。后续old_probe/new_probe、streaming、rev/miss等返回也大多仅保留汇总。进程终止前raw只在内存，异常catch才写，进程被系统终止会失去已经取得的返回。

建议：consume wrapper获得每次真实返回后，立即将该label的decoded/MEM4/exact/Q24数值和lookup/status/bank identities写入独立原始记录，再做任何断言。全局report在开始load前先写running，逐调用记录pending/completed；成功必须建立在所有已冻结检查通过。至少把baseline raw更新提前到第一条断言之前，并保证所有比较臂/失败返回都有原件。

当前failed路径不会主动把failed改成passed，这是正确的；问题在于“失败被保留”仍不等于“每次返回的原件被保留”。异常详情出现NaN/Inf时，allow_nan=False的record/final JSON还可能再次失败；可用明确nonfinite字符串/结构化错误并保留原始NPZ，而非让失败报告自身丢失。

## 3. 必修：冻结preparation身份尚未逐项绑定实际加载对象

qualification验证evaluation.npz的hash，但memory.load仅验证各bank自身manifest/arrays，未比较bank.identity与protocol中bank/edited_bank/revoked_bank/zeroed_bank。read_patch也只验证自身；qualifier未比较实际patch与protocol.patches[preset]。它们可各自是内容一致的有效artifact，却不是此次冻结prepare选择的那个artifact。

建议在forward前精确比较四bank的identity及实际patch report/manifest身份与protocol冻结值。记录preparation.json自身digest，并在cold reference中绑定同一preparation/evaluation、base manifest、patch manifest、preset及raw.npz摘要。当前cold comparison只比较baseline数组，缺少这些原件身份/成功状态复核。

这是可复现性/功能正确性审查，不是对密码算法的攻击研究。

## 4. 正确且应保留的设计

- patch.weight真实替换heads.MEM.weight，附加32×D readout，且核对真实parent before-image。加载head和readout均在CPU，requires_grad=False，之后model.to(device)。parent磁盘权重不被改写。
- 4L+9个Linear sites计数正确：input1 + 每层4 + 七head7 + memory readout1。三档应为105、129、161。该指标证明调用覆盖，不证明所有元素都增加任务能力。
- 相同未修改payload的locality对照从相同新鲜history开始；同时报告改动前缀导致后续state变化的drift。这避免把合理的temporal变化误称为局部编辑破坏。
- body residual=0和同source/scope验证的compact memory比较保留。确切召回是memory功能；dense body不是该任务所必需，未见dense质量优势时必须照实报告。
- bank generation/digest、scope、model/patch、sourcefrontier变化均使旧state拒绝；时间倒退也在forward之前拒绝。整个batch预检失败不推进state。
- F32→Q24使用显式rint，在[-8,8]范围检查后转换；驱动和读出都为32维，能匹配CellRepresentation数值形状，尚非native owner接入。

## 5. 0.20阈值的准确解释

patch声明的是ideal real arithmetic最大分量误差0.03√L；L=24/30/38分别约0.14697/0.16432/0.18493。prepare冻结0.20是此实验的**实际F32误差验收阈值**，不是通过数值执行已证明全输入域F32误差上界，也不是新的知识质量分数。真实max/MSE应单独报告。构造系数不从这些评估payload拟合，信息来自显式写入的key/value。

prepare中的cpu_seconds实际上是perf_counter的wall elapsed，建议改为construction_wall_seconds，若需CPU秒另取process_time。其无Torch构造进程检查很有价值，但gpu_calls=0是此代码路径声明，不是跨设备监控观测。

## 6. 新增独立small tests

运行：python -m unittest tools.hcsn.episodic_memory_20261228.test_adapter -v

1. 未消费过期record不毒化有效state（当前bug回归）。
2. 真正消费的record到期后在forward前拒绝，原tensor保持。
3. bank/scope/sourcefrontier/时间变化拒绝旧state；fresh lookup仍执行source currentness。
4. batch中一个Miss导致整批拒绝，旧state原样保留、forward不调用。
5. 相同事件history的whole/stream一致，32维Q24输出shape/range及真实exact payload。

测试以smoke架构构造小CPU模型，源码路径与三档相同；不能把这些small tests通过转写成三档GPU验收通过。
