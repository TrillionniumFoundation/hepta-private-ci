# 同一 capture 双视图 Joint 资格：运输合同 V1

## 1. 固定科学身份

只执行已根审的 shared_capture_joint_v1 full 入口一次。41 件科学源保持 SOURCE_FREEZE_V1 SHA 71fdcdf9fd2271e6bd8c0810cb8403aa2dc44fef4bf56eb6bf3cd552eea63ec9，依赖和资格门逐字不改。新的运输只负责精确材料化、资源前置、完整进程树监督、失败保存与公私归档。

已实际完成的纯 stdlib 准备是 H 1a2c4db2994-49c7-1c579，exit0，0 Torch/模型。11 个正式输入共 346030 B，INPUT_MANIFEST SHA 65b7b290feb3e7182060a57a49b0410b39447afb961759977a699a8a02ac74b8。原 PREPARE_RECEIPT 中 typed_digest_is_independently_checked_against_actual_Torch_tensor 表示后继真实接口的检查义务；纯准备未执行 Torch，不构成该检查已通过的证据。运输保存该原件并在 RUN 明确这一区别，不改原回执。

输入仅既有 bear 四个过去帧及第3帧确定灰度视图、两个原 checkpoint 和元信息。image 重建第3帧，video 预测4–7；同源派生视图不等于独立传感器配对、共同四模态语义或语义训练。Fashion image 在 bear 图上属域外；原资格只报告与 copy=0 的描述性 MSE，运输不能新增质量门或删负结果。

## 2. 源包装和唯一执行

BUILD_BUNDLE.py 是纯 stdlib 包装入口，读取精确冻结源、11 私有输入的原始字节，做 SHA/AST 与机械复制，不反序列化权重、不导入候选、不调用 NN/native、不重新准备像素。原件在包装前后逐字核对。固定 bundle 根是 continuation-20261229/execution/shared_capture_joint_bundle_v1，必须不存在；source.py、PACKET.json、RUN_FREEZE_V1.json 与正式 private manifest 独立保存。

source.py 是薄入口，只解包 driver/helper/packet 后启动独立 OS driver；不在 notebook kernel 改资源或运行科学。driver 材料化 41 源 canonical repo 和原11私有输入，调用唯一 SCIENCE_CHILD，再由原 ff8dcce9 Linux subreaper 监督。subreaper 源完全不改，不追加旧已过清理夹具。具体命令由 RUN 的 entry/rog_argv 和 driver 的 scientific_argv 唯一确定。

原科学入口 full 自行启动 crash/resume 两个子进程，各60秒并受父剩余预算。不得在运输重试、不单独补跑任何一条路径。crash 预期 os._exit(76)，在原 complete_batch 已提交、bridge 尚未返回的位置退出；其没有 SOURCE_AFTER/INPUT_AFTER/ENTRY_RECEIPT，也没有 Tensor snapshot，这是固定成功路径的一部分。运输只要求 crash 的四个原始公开文件及父记录 exit76。resume 为真实新 PID，两个 raw 文件缺失且 deny_raw，三个 epoch 同时变1。

## 3. 资源与当前路由边界

固定 CPU affinity1、Torch2.9.1+cpu/cudaNone、threads1/interop1、每进程 RLIMIT_AS=16GiB；内部180秒、整科学树240秒、外 H600秒。driver 在 Torch 前设置资源，SCIENCE_CHILD 再读回，并记录实际 Python/Torch/build 与自己的 cgroup 成员观察。

H 请求 memory_max_bytes=2GiB 与 AS16GiB 是不同声明。只报告当次观察；自身 cgroup memory.max 不证明整个存活进程树持续 aggregate 执行约束，不能把原任务或后续审计资源回推至本次。aggregate enforcement 不是这份已冻科学协议的准入门。实际路由由 runtime 读取当次正式 Colab/Kaggle 能力和版本；该 packet 不宣称云 ready、分配、执行或释放。

Formal private manifest 使用 installed 合同的 name 字段，11项每件≤4MiB、总346030B≤8MiB、数量≤16。license_name 是原授权私有研究材料标签，完整 source/模型 provenance 原样保留；不将它改称公开再分发许可。所有 raw、权重和状态保持私有。

## 4. 固定数目和真实结果门

科学资格有三条完整物理路径：原模型 reference、normal Joint，以及 crash 前缀+fresh 后缀。每条2506240 MAC/10 root calls/476 stem events/52288逻辑输出B，总7518720/30/1428/156864。直接参考不是免费动作。

8 round、10模型动作、20 owner操作；crash round01提交后 owner7，fresh后缀13。两个视图新raw loader合计6次，派生关系验证两次文件读取另列，fresh raw/native0。20拒绝、3独立PID、两模型payload和后缀emission bitwise、controller仅语义投影，均由原科学门判断。运输额外核原报告字段、27公开成功路径文件、4私有Tensor、2数据库和9fresh非raw副本，不补造结果。

原科学正常成功返回0；普通失败返回1并保存 FAILED/最新可取提交状态，已完成结果和 child stdout/stderr不丢。未记录的 hard-kill 工作保持未知，不能写零消耗。entry 失败或部分运行没有完整QUALIFICATION时，运输状态为 UNKNOWN_OR_PARTIAL_FAILED，归档原件后自身失败；不得以归档成功改标科学通过。

## 5. 树静止、失败与归档

原 ff8dcce9 subreaper 接管全部后代，包含 leader先退出的独立session；只有 terminate_all 返回 ECHILD 后才哈希日志、结果、输入和源。若没有完整 quiescence receipt，仅保存包装失败回执，不进行科学 artifact/hash I/O。任何实际调用由 runtime 唯一执行；这里没有科学许可。

public 是代码内27个固定原始结果路径和已声明普通失败路径，以及源码、哈希、数值摘要和4条监督日志。禁止用“所有JSON”或扩展名猜测公开性。正常crash的 SOURCE_AFTER/INPUT_AFTER/ENTRY_RECEIPT不存在；如异常出现则可保留为失败证据，不通过成功门。

private 分 tensors、owners、inputs：4正常PT加可能的 FAILED_LATEST_STATES；两SQLite及其明确-journal/-wal/-shm侧文件；原11输入和fresh9非raw副本。未知regular结果文件只进private unlisted组并使运输门失败，不静默公开或删除。symlink不跟随。所有原文件和原ZIP留存；压缩失败不重训。

完整停止后才生成4个原ZIP（public及3private；仅未知文件出现时增加private unlisted）。每件交付≤4MiB、同job总≤96MiB、用户声明≤30件且为实际regular文件；provider自动2件保留独立数量。超4MiB的原ZIP留private，按≤2MiB byte parts机械切分并逐字重组SHA；不分拆成另一个job、不把private当source绕帽。最终 artifact manifest 自身计入数量/字节，固定点计算后实核目录总量。所有原ZIP/member CRC与SHA同时保留，私有状态不进入公开ZIP。

若实际采用云collector，必须根据其正式合同声明确切regular文件并满足同job caps；此源码阶段不声称云收集已兼容。runtime可在合法准入证据下选择既授权ROG，仍保持全部科学预算与身份。

## 6. 审阅和已知范围

本运输继承 global-law V3 已实际包装的薄入口、AS16GiB、环境读回与归档框架，但改为本阶段独立名字、41源/11输入、真实SQLite/崩溃出口和公开白名单；差异记录保存。机械代码和原 ff8d 监督器身份单列，源文件均不足500行。

RUN 和 SOURCE_CANDIDATE 的 source-only字段只描述冻结时未执行；以后实际回执独立产生，不回写过去候选。严格无新训练、无native、无替换capture、无改checkpoint、无追加未来像素。外部delivery acknowledgement和内容语义效用均未在本资格中证明。
