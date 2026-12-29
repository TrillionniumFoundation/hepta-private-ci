# N7 固定方法前瞻执行桥：G / R / T / S

本目录是新的源级实现。它不改已冻结的 A/R/B、B2 恢复、十二成员 checkpoint bridge V2 或二十五成员窗口 producer V2。当前没有运行任何 N7 模型、codec、目标评分、native、训练或 normal 科学作业。最终闭包已逐字继承独立 GPU 源；准确版本见 `GPU_ADMISSION_PORT.json`。这不是环境或科学成功声明；实际 lock/normal/输出未知均拒绝。

## 1. 方法和数据单位

开发来源是 ordinal 2/3 的 P18_08 / P31_06。原 P25/P30 设计、负结果和后来文本头修复保持原历史。方法来自成功 B2 原返回：原二十三块、独立 kernel、baseline/shared/Direct 三组 actuator/critic 共 58 个 F64 数组，以及在开发集上已经选定的全局模式。N7 不重新初始化、不训练、不按测试值重选。

七视频顺序固定为 P17_01、P17_02、P17_03、P17_04、P37_101、P37_102、P37_103。它们是两个 participant 聚类。总体描述权重分别为四个 1/8、三个 1/6，等价于每 participant 占 1/2；不能称七个独立 participant 或人群泛化。原全 annotation CSV 历史访问、未知全项目目标使用以及未知预训练重叠仍披露。

四臂为 original static、同 shared owner 的开发选定静态组合、独立训练 Direct 的开发选定静态组合、开发选定方法。四臂重复也不合并。Root 已报告实际 B2 选择 index 26（shared mask 9），另两个比较臂为 shared mask 9 与 Direct mask 9。实际准入仍须读取已成功 exporter 的完整原件；不能以本段文字替代。若该实际 freeze 一致，四臂均为静态，N7 将真实生成 28 bundles / 112 payloads，G 735 named calls，S 353 named calls，0 physical ticks、0 native 会话。没有为取得动态结果而另选模式。

六个 bridge 数值模块逐字继承；保留其一般固定模式分支的源定义。任何可执行矩阵都由实际冻结模式确定，并在输入前验证，不能根据测试结果改变。新任务没有宣称旧模型所有可见输入上的数值或质量保证。

## 2. 窗口及编码器的前置关系

actual checkpoint export / 模式 freeze → metadata-only preparation plan → selector 的实际 publication 绑定 plan identity 与 encoder lock → 一次七窗口 selector / HEAD / 各窗口 → 全七窗口 collect → GPU 28 次真实编码及其独立准入 → N7 G。

`prepare_public_plan.py` 仅处理已冻结 checkpoint JSON 和四份元数据/source pin；不恢复模型或读取 annotation/media。G 会将它与原 bridge `preparation_plan` 的输出逐字 JSON 语义对照。Selector 的原 publication 可加 `prospective_plan_identity` 与 `prospective_encoder_lock`，无需改冻结 selector；G 校验其完整 SHA 正是实际 selector REQUEST 中的 SHA。不能在窗口选择后补写一份未绑定的计划冒充前置计划。

公开 collect 的完整 normal、archive、expanded files、source-after 由 N7 重新验证，跨 desktop/ROG 的 original_root 与 staged_root 分列。GPU 准入必须执行 runtime 的已审 `admit_encoder(binding, output_root)`，核其实际 normal、成功 cloud/sole-reap、完整档、typed 返回和 28 个 F32 pair。N7 再连接原 public/GPU manifest、同视频/窗口身份、28 个 observed 字节和 28 个 raw/unit F32 pair；只将实际 staged 路径替换，SHA 和内容不变。不把 payload-set digest 当成 `Memory.packet.identity`；后者由实际 G 的原 `admit_packet` 产生。

GPU 是独立 T4/Python/NumPy/Torch/Transformers 环境，不声称与旧 CPU 编码逐字相同。N7 数值推理仍使用既有锁定 ROG Python 3.14.4 / NumPy 环境，只提升原 F32 unit 词到 F64，不重新归一化或调用 encoder。

## 3. 四个独立正常阶段

| 阶段 | 工作 | 必要后继门 |
|---|---|---|
| G | 读取公开输入、恢复已冻结 owner、四臂实际 forward/完整四模态 compose，逐 phase 真实 durable ACK | child 成功、全部 phase close、source/environment-after、science 与 control 两档、完整 normal |
| R | 对 G 全部 typed 原返回、观察 identity、实际硬 bytes 做独立读回；0 模型/codec/评分重放 | R 自身正常成功、两档和源身份，并绑定同一完整 G |
| T | Root 在 R 完整成功后才取得 7 descriptor + 28 target 原件；本阶段只验证受控 packet 并 create-only 安装、全字读回 | T 自身 normal/两档、35 个不同原件和完整 transfer history；0 科学 decode/score |
| S | 一次科学释放 7 descriptor / 28 payload、28 原 decode；从 G 保存图恢复四臂原输出；完整 hard reward、固定费用、必要时 fresh C0、固定聚合 | S 的全部30相位、原始返回、独立 outer typed 读回、normal/两档/source-after |

每阶段使用独立 key/output，执行器不启动下一阶段、不重试失败。原错误、异常前缀、已完成相位和全部返回先保存再判门。任何归档 helper 返回失败数据也必须使 receipt/退出失败，不能只捕获它是否抛异常。

T 并不把目标出现时间改写为“全项目此前从未读目标”。窗口 operator 已准备私有返回，历史 CSV 也曾读取。新的保证是：本次固定方法的完整测试输出 G 及独立 R 完成后，root 才执行本次目标转运，S 才进行本次科学评分。Root 接受的 source attempts / FAILED / UNKNOWN 与 35 个被接纳不同原件分列；不把重试历史缩成 35 次。源工具全返回由 root 审阅并保全，T 验其 ledger 对应、完整原字及预生成 private commitment。根控制 attestation 与程序直接核验的内容应分列，不能声称代码证明未知全局历史。

## 4. 数学、费用与返回口径

每个硬 reward 保留原 exact `Fraction`：四模态质量和 `sum(q)/8 + min(q)/2`。静态净值用原费用 Fraction 扣除后转 F64。动态分支若实际冻结方法要求，使用同一个已保存物理状态、事件词和系数，重新创建每行四个 native LINEARIZE；不复用旧 factor。每 fresh4L 会话保留 23 个原回调（启动2、6条协议request/return共12、scalar8、终态1），0 VJP/FD/compile。

新的 native 回调是明确标记的 generic typed `core_snapshot`，不是旧 N2 full endpoint39协议。读回分别数这些回调并验证完整传输词；legacy storage kind `training` 只是通用保存格式，本 profile 的 DP/LP/优化/更新均为0。不得把该 role 名称或旧 readback 的 `native_callbacks=0` 解释为新的物理 native 进程数。

节点 action CE、physical-path external CE 和 context CE 保留各自原公式及后验，不混称同一梯度。本任务不求任何梯度。普通 F64 CE/C0 返回不是完整 IEEE 外包、不是严格实数正增益证书。费用映射、时间参照和 ψ 不变。规范单路径费用与本次离线四臂/支持枚举、重复初始状态、数据准备、GPU、retention、normal 的实际工作分别记录；不能用规范费用宣称部署硬件已标定。

S 不对测试臂取 argmax，不以最佳测试结果另存模型，也不自动采纳。保存全部每视频、每 participant 和按固定 participant 权重的总体描述值。读取目标后的完整 typed 原件保留目标内容；它们的后续完整性读取与新的 target-source 调用分列。

## 5. 有限矩阵

设冻结第四臂是 dynamic 的指示为 d。原 bridge 确定 bundles=7(4+8d)、payload=4bundles。G 为119个公开读入/提升调用加全部28 row-arm生成调用；S为77次目标处理、每bundle9次 hard reward/codec/visible 调用、每动态行6次 C0/CE，以及24次总体/participant CE。S共30个phase，source target只有一次7+28释放，0postcheck source重读。

每次实际 G/R/S 都保留冻结 matrix。所有 `.close()`、fsync/ACK、图切片、source/normal/归档和完整性校验另计，不把 named calls 当成总 Python 函数数。父/子进程/native各自 CPU 上限不构成一个已测合计CPU数。

## 6. 资源与失败

所有 normal 固定ROG、1CPU、nice15、父/子各2GiB AS。G/R work各1800秒、child wait2160、normal2400；S work1200、wait1560、normal1800；operator T work180、wait360、normal480。每流2MiB。science archive上限G8GiB/R256MiB/T16MiB/S4GiB，control64MiB。现场空闲磁盘门分别20GiB、1GiB、128MiB、10GiB。

这些是新的明确上限，不是实测耗用或承诺成功。任一门失败保留本次前缀和实际 normal，不更换视频、不缩减臂、不降低门、不循环重跑。执行器对子进程有界等待并完整保存两流；未有完整 science archive 时仅另存明确 FAILED_PREFIX 档，绝不将该档认作成功 science。

## 7. 尚未完成的具体准入

已存在 G/R/T/S 完整源；准确 GPU 原件/接口、source inventory 和 source-only 验证见 manifest 与 FINALIZATION_NOTES_ZH.md。实际 checkpoint exporter 已成功并由根准入；本目录只读四份返回 JSON 元数据，固定四臂及735/353矩阵，未恢复NPZ。后续仍须实际 encoder lock、前置计划、七窗口、28 F32及四个独立正常阶段。源码/AST不是任何后续实际通过。

## 8. 最终接线附注

请同时阅读 `FINALIZATION_NOTES_ZH.md`；其准确说明实际checkpoint、源布局、单向lock及后续身份门。
