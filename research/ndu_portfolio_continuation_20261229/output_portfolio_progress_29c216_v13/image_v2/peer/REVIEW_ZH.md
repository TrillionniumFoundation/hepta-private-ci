# ROG 图像两动作 v2：独立源码同行审查

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY；must_fix=[]。** 本次完整读了 8 个活动 Python 文件，共 58,030 B，以及 5,900 B 的外部 installer；精确绑定 source MF `f341d9a756c1a87a0209faff9b3c077b1d99649bf09fa7e28ec0535c716611d8`。未导入项目、Torch 或 NumPy，未执行模型、数学、H 或 Git。源码范围内未发现阻止这套正式 ROG normal 首次执行的确定缺陷；实际安装、五原件复制、环境导入、两角色终态与完整 H 原文仍须由 root 独立准入。

独立元数据核验执行通过 535 项关系、72 份完整原件：`METADATA_VERIFICATION.json` 104,179 B，SHA-256 `d5c803854c7a5ba8ed22f9df451cb6bd91f8d682703f205de97d09a0735922d0`。该数量只说明字节、AST、ZIP 与 normal 对应关系，不替代下面的语义审阅。完整读本在 `originals/`。

## 科学与来源差分

4 个冻结模型文件、9 个输入/历史成员表及 dependency lock 与云 v2 `ae7b03e…` 原字一致。新 producer 从 `repo=source/"frozen_repo"` 到质量结果保存的完整模型加载、共享 prefix、state carry、六次 forward、Linear hooks、权重前后检查及 MSE 路径，与 `nir_model_cloud.py` 全字相同。独立 reader 从原 subset 到全部质量/逐类比较的完整算术段，以及四个原算术 helper，与云 reader 同字或 AST 完全相同。

本地恢复父的 5 件完整原文与云包保存的对应父件逐字接合；完整 `PARENT_TO_ROG_V2.patch` 独立重建相等。除新 schema/key/资产物理地址外，父 contract 的全部数值和资源 AST 不变，`nir_io.py` 全字未改。`nir_entry.py` 仅删除解释器退出前 disarm，保留 hard close；model 新增已实际导入的环境观察，saved 对该观察作严格对应。没有把尚未恢复的旧 163772 整包当作完整重新读取；这一限制继续保留。

模型语义仍是同一已知 28 行输入：先处理 14 行并从完整两层 state decode HOLD，再把 state 的逐项 clone 与剩余 14 行用于 CONTINUE；另重载完整 checkpoint 的独立 control 作 whole28 对照。全部 state、latent、phase 输入输出原词、checkpoint storage 和 Linear 维数都有 saved 对应。它是输入编码进度对照，不是新的媒体观测、编码完成后 output refinement 或已训练策略。八个样本已曝光，不能作为新泛化评估。

费用范围保持明确：每图 HOLD 185,600 dense MAC、CONTINUE 312,832；共享 prefix 的双分支事后枚举 371,200。六阶段总 6,000,008 MAC、36 次 Linear hook，不包含 scan、非线性、载入与保全成本。saved 不把质量改善设为通过门；所有不利质量和 ZERO/HALF/MLP 基线继续完整保存，split 等价由独立 saved 进行裁定。

## 实际入口、隔离与保存

四份正式 normal 都显式 `host=rog`，独立 task/key/root；producer/reader 使用已登记 venv，metadata 与 installer 使用 `/usr/bin/python3`。**`-B` 在解释器启动参数中，位于入口脚本之前，所以先于 `import nir_entry` 生效**。本审查不将缺少 `-B` 的手工裸入口列为已审启动方式，也不声称本次重新做过 import 回归。

installer 全部嵌入源码与 normal 的 `-c` 参数原字一致；stdin 291,460 B，与完整 packet 原文相同，base64 解码精确等于 218,362 B 的源码 ZIP `d5291dd1617d81ba357d153bd1e233bcb573652a0d39fda72f342aa6dec98772`。36 成员全 SHA、CRC、EOF、实际 source namespace 与 17 个 source AST 均核同。安装仅 AST/字节，使用 mkdir/O_EXCL；没有自动恢复覆盖原 namespace。

`COPY_ASSETS.py` 在写新资产树前核完整 source，以及固定 cloud v2 donor 的恰五个原件、mode/owner/single-link/token 和全 SHA；两 private parts 合并后仍核原 4,935,850 B private ZIP，公有 ZIP 也核全部成员。旧 cloud root plan 只作为来源原文保留，`donor_approval_reused=false`。任何原件或 namespace 变化会拒绝，不扫描其它 donor、不重放 cloud 操作。

producer 与 reader 各有三项严格布尔 root flags；模板全部 false、future_actual=null，provider 为 `explicit-local-rog`，cloud_attestation_claimed=false。reader 只消费完整保存的 ZIP/raw/source/weights/tensors 和四份 H 原文，不 import 模型、Torch 或反序列化 checkpoint。它精确核正式 normal 的 host、解释器、argv、key 与资源；**H start/status/logs 的调度语义仍明确依赖 root 对完整原文的审核**，源码字段 `external_H_semantics_verified_here=false`，没有假称自动闭合所有 H 生命周期。

## 期限和资源

两个科学角色仍为 work 120 / close 30 / absolute 150 秒，CPU 90/120；producer AS 3 GiB、reader AS 768 MiB；正式 H 外层均为 180 秒，内存分别 4 GiB、1 GiB。Clock 在信号关闭前阻塞相关信号，发布旧截止、绝对截止和本次关闭窗口的最小值；失败先 close 再展开 traceback，重复 close 不能延长已发布截止。新 entry 与 installer 均保留 hard timer 至真正退出。

raw 写入先预留文件槽和字节，失败不退款；目标 create-only，文件与目录 fsync，完整读回后才登记成功。ZIP sink 对逻辑高水位及累计请求字节分别受帽，异常 close 也使用同 sink。完整 source/input before/after 与 saved 当前代际闭合。两角色 raw/ZIP、metadata copy raw/ZIP 加安装写入的明确逻辑上限合计 84 MiB；这不是物理 quota、预分配保证或在任何 OS/I/O 阻塞下必成功的声明。

ROG metadata 原件仅说明解释器及发行版本元数据可读，原记录自己明确 `runtime_capability_proved=false`，没有 import Torch/NumPy。实际依赖导入或模型若失败，必须保留该次失败与完整已写前缀，不能把本 source peer 替作环境/模型通过。所有 actual 与 root 最终旗标仍未代填。
