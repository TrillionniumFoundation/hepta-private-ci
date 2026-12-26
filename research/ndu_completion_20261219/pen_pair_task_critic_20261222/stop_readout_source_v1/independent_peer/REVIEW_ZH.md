# Stop-readout / 逐输出风险 critic 薄入口独立审阅

## 结论与范围

对最终 DELIVERY_INDEX 255325137115c4abd823eaf1291d77872443e66b、MANIFEST f94dea2f32586e313177ae3f17a5050799236916 的限定源码与数学接线审阅，未发现新的确定正常路径阻断。此结论不等于 Python 资格已运行、拟合已成功、质量改善、运行时稳定或 native/HIA 已接入。所有新实际字段仍为空，AUTH.approved=false；Root 独占实际派发与普通分支发布。

本轮完整读取新入口 374 行、精确父差分及最终计划/授权/预算/映射/格式与来源说明，接续已完成的 303 行核心、299 行保存消费者、197 行资格源码审读。三个科学/资格源及 PREREG 原字未改。11 个 Python 依赖与已审父包逐字相同。43 个 Git 对象共 347,918 B 首末全文相同；包含 40 payload、原索引、原 MF、入口父文件。原包是 40 payload / 302,972 B，native 为 21 件 / 214,396 B；不能把全部审阅对象数当作 native 文件数。

未调用 Python、模型、拟合、资格、H、host、HIA、归档解码或更改 ref。ARCHIVE_DECODE_CHECK / RESULT 本轮只核保存身份与其消费边界，没有据此重复解压或声称本人重做该归档检查。

## 一、最小父差分与源身份

父 run_saved_backoff.py = 94b6bd5100c3d14cc4765263526bead1fbfaf4b8。
新 run_saved_stop_readout.py = b1b1c902059dd2fc88d1a107b08e6468037a3bf3。
ENTRY_PARENT_DELTA.patch = e6a6ee527a660417f9fa974dcc01ac79b90c5016。

10 hunks、+45 / −27 经零模糊正向及反向逐字重构，结果均相同。变化限新 source/output/AUTH 身份、12 资格接线、候选输出集合、四次拟合统计、给定时间/写上限及新 schema。没有新增 Owner、模型 forward、旧 16 家族重跑或安装流程。

入口第 90–105 行核 20 个 freeze payload 名称、平坦源目录、Root 指定 freeze/AUTH 摘要和原 Reader。第 166–184 行全读 source/AUTH，核 plan 的 15 个 Python pin、37 输入表、runtime 与 reconciliation 相接。MATERIALIZATION_MAP 的 21 个目的路径为固定新目录，含原 SOURCE_FREEZE；输出目录必须不存在。

原成功的 NumPy profile 与 reconciliation 仅为本次前件。入口仍在 import 前执行原 NumpyEpoch.preflight，第 240–241 行取得 before settings/snapshot，第 295–305 行取得 after；不会把历史 profile 成功当作本次 loaded modules/maps/threads/rounding 已过。

## 二、训练数据、冻结顺序与真实目标

保存消费者第 176–198 行先 create-only FAMILY，沿原 37-pin reader 核 metadata、完整 teacher stream / footer / 原 paid work，然后仅取原 fit 前 256 pairs 的 512 digits 训练三个 stop 头。teacher_06 和 teacher_12 可能跨角色边界，物理读取完整 shard 并不赋予整个 shard 拟合权限；实际数组切片按原行索引分隔。

HEADS 由入口 save 回调实际写入、fsync、全文读回后返回 pin；消费者随后从同一 raw HEADS 建立 StopHeads。第 199–217 行只使用 fit 后 256 pairs，先用该永久冻结头生成标签比较，再拟合 9 输出 risk critic，HEADS 摘要嵌入 RISK。没有 cross-fit 头替换、全 fit 重训或校准后改头。

原 FIT.target_words 是外部固定来源而不是新造 exp：TARGET_WORDS_BINDING 指向原 FIT blob 883596f7e9f2c6d9f8fb2eb9d8114c2ee9f26c2b 的 1、exp(-5/2)、exp(-5) 三个 F64 字。它们用于提案目标与裁剪；最终质量计算仍使用原共同 exp160 区间及带符号共同系数。RISK wire 不内嵌 target_words，后续 native consumer 必须同时绑定这份外部来源，不能只验证 RISK 长度。

EXPECTED_TRAINING_INPUTS 的原 state/labels 摘要是 Root 可对 FIT 报告独立比对的固定参考；入口没有把它作为另一个 runtime 输入。完整原输入字节与确定切片由实际 source/37 pins 保证，本审不把支持文档中的 expected 字段误说成已运行通过。

## 三、sum/8、F64 算术与资格

pen_stop_readout.py 第 61–76 行严格保留 F32(sum/8) 加 last 的 48 维顺序。除以二的幂先在 binary64 精确缩放，再一次 binary32 舍入，包含 subnormal 和 signed zero；没有改用 sum/k。

三个头的每 stop 均值/尺度只来自 A 段，risk 的归一化只来自 B 段。lambda=1 仅惩罚 slopes，截距不罚；精确正规方程正定的条件成立。NumPy solve 的真实 F64 输出与残差不能提升为精确优化、校准误差上界或神经全局最优。

新 HEADS 14,168 B，RISK 17,104 B；little-endian F64、长度、finite、尺度下界、模型/data/合同/HEADS 摘要逐项检查。推断为逐项 multiplication 后 addition，不等于原 F32 FMA 头的逐位重放。原 paid head 不删除，新 F64 运算独立计账。

入口第 242–245 行只运行新 12 例并保存资格，确认 passed 后才进入真实保存数据。12 例约定 15 次指定拒绝、一个 2-row 合成 ridge。合成 gate 的 1、1/8、1/64 仅检查符号/区间逻辑，不能冒充真实 eta=5 指数。四个候选 solve 与一个合成 solve 分别保留 attempts/returns；旧 new_model_calls=0 的含义仅是无新 PEN 神经 forward，并非无新 readout/risk 预测。

## 四、同一 mu 与 test 门

消费者第 218–249 行先固定 HEADS/RISK/FIT，再对 calibration128 计算三条新头静态菜单诊断和唯一 actor。唯一 actor 用估计的两输出风险过滤后最小 moment，但这些预测不是风险上界，也未证明组成同一条件联合 law。

实际接受门始终参照原旧头、原静态 action2：共同 mu=(511/512)U_n+(1/512)delta_i 下 moment 差的所有上端严格负，left/right error support 各非正。三个新头静态诊断的 can_be_adopted=false，不准候选失败后择优替代。新头自身 action2 的估计可行性不能代替该旧基准门。

第 250–255 行校准拒绝时直接完成负结果，并明确 test_rows=0、没有 science/test_ 尝试。成功分支第 256 行还要求 FAMILY/HEADS/RISK/FIT/CALIBRATION/SELECTION 六输出恰一次返回且此前没有 test；之后才读取八个原 test shard。test 已曝光，只有固定诊断意义，不是新独立泛化证据。

外层第 265–289 行只复核完整读取过的 visited 输入。校准拒绝后不会为“首末全核”补读未访问 test。LABELS / 原 QUALITY 元数据的既有暴露仍如实保留；0 test shard 不等于从未看过 test 标签或历史汇总。

## 五、费用与预算复算

独立按全部实际固定输入尺寸和输出上限复算：

- 原 37 输入总 19,707,891 B，正常首末共 74 次完整读。
- 21 source + AUTH 首末 44 次；runtime profile 2 次；输出 readback 10 次；合计 130 opens。
- 全块读取及 EOF 正常上界 266 read calls，requested bytes = 2*(214396+65536)+2*19707891+2*15097+10680872+130 = 50,686,842 B。
- 校准拒绝保留 29 个输入、9 输出，113 opens / 231 全块 read calls，0 test shards。
- 10 输出单件 cap 总 10,680,872 B，小于 16 MiB 写帽；10 次正常输出创建小于 16 write calls。输入 returned-byte 门为 128 MiB；短读下实际 requested-byte 由 4096*1 MiB 的独立 4 GiB 结构界限制，不把完整文件预约误称短读总请求帽。
- 原 Epoch 的 2 GiB / 16,384 calls / 4,100 opens / 2,048 files 与普通 reader 分账。600/480/540 秒、512 MiB 是提议上限，不是实测充分性或峰值 RSS。
- 三头正常方程项 4,440,576，risk 9,980,416，总 14,420,992；残差 72,030+335,241=407,271。此为逻辑预留，不是完整 BLAS 指令或物理费用。
- 完整分支新头 3,840 次、新 risk 384 次；校准拒绝分支新头 2,304 次、新 risk 128 次；资格自身预测与小 solve 另账。

原 15 维 native point/paid-head 操作保留，独立的新 F64 归一化、读出、risk、复制/JSON/I/O/加载并未被折算成原 MAC。物理价格和原生新头执行保持 null，不称预算总体优势。

## 六、失败前缀与收尾

save 第 147–165 行在操作前记录固定名、pin、预约与 incomplete，调用原 create-only writer（0600、文件及父目录 fsync），随后全字节 readback，成功才 complete。原 byte_inputs 的 close 异常会抛出，不会因晚期收尾失败仍默默成功。

首错由第 263–264 行保存；visited/source/runtime 后验错误进入独立 cleanup 列表。partial ridge / prediction / input / output 计量保持已发生前缀。RESULT 在第 334–336 行使用 detached snapshot；MANIFEST 及有界 stdout 另包含后续 I/O。RESULT 写入后若 MANIFEST/readback/集合门失败，外层输出 late_error 并 exit1；仅看到磁盘 RESULT.execution_passed=true 不能替代完整 H0、MANIFEST 与 dual EOF 验收。

异步终止只保证已经成功写入/刷新之文件，未落盘的内存前缀不被本审称为持久。没有自动重试、换输入、扩预算或改变质量门。

## 七、尚未解决而不阻断本保存数据实验的边界

此包只在已经付费并保存的停止状态上训练及评估新 F64 头和 risk。后续真实执行需同一原 Point/Portfolio 会话到达合法 Ready，再按原付费 Emit 完成；不能把 teacher 的 Emitted 状态复活，也不能免费 preview decoder。新 F64/native/HIA 的字级对照、可见字段、加载频率与完整物理价仍需独立接线。

9 个独立裁剪分数只构成预测器。对于两个二元错误，真实 moment 与两个边际必须对应同一四格联合分布并满足 Frechet 约束；本包不声称此种相容性。因此当前输出不能直接作为一般递归 NDU 的条件转移 law。两步状态/风险预算控制属于新的明确后继，不修改本轮唯一候选或旧 16 家族。

审阅结论限于以上冻结来源与可定位源码。原 science H1、QUALITY=false、暴露事实及后续不改善结果均需保留。
