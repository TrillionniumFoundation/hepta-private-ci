# V5 同点元数据入口独立源审

## 执行结论

对冻结 `runtime_hia_same_point_metadata_v5`、MF `d34c596eca649a0c2b24107947f73a856f4068468bfab0569ebb333e395e83c0`，结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY**。在本次元数据组装器及与原 58b6 consumer 的接线范围内，未发现需要修改的确定执行阻断。

这个结论允许 root 在实际输入完整后运行该元数据入口。它不表示两次新 V5 F、同点 NDU 或十次 R 已成功。旧 V4 F 的实际失败保留；不能用旧 F 的模型加载进度、某个局部返回或本 helper 的通过替代新 F 的真实成功及全档/typed 准入。

本片没有调用 MAKE_REQUEST、build_point、日志分类器、任何参考模块、模型、NDU、native、目标或 H；没有修改冻结源、共享账本或 ref。只做完整源码阅读、AST、现存原字与归档身份检查。早期 ADMISSION.json 保留原字，后续全文没有新增相反结论。

## 阅读及身份范围

全文读取 source/build_point.py（35,799 B）、controls/MAKE_REQUEST.py（4,805 B），以及新协议、输入合同、两个模板、完整 V1_TO_V5.patch、CLASSIFIER_INHERITANCE、STATIC、REFERENCE_SOURCE_IDENTITIES 和 HANDOFF。全文复核原 eg_admission、eg_contract、当前 eg_sources 的 consumer ABI、新 desktop_contract 与实际 V4 preparation binding；对 V5 desktop_admission 仅核完整分类函数及 completed_unit 的相关调用顺序，不重复 theory 的整份 V5 科学源码审阅。

独立完整核对 27 payload、28 成员源码 ZIP、30 成员交付 ZIP，逐成员 namespace、原盘字节、CRC、SHA 与 EOF。9 个 Python 仅做 AST。METADATA.json 记录 280 项关系及每项结果，包括原 consumer 所需的 19 个实际 provider 文件。没有把这些 19 件的字节相同扩成重新全文审阅全部继承数学。

源 ZIP 为 94,500 B / d9308b6702baa8afd728a63da4fbc2a4d9494d1c5937204a1f57285f38343041。完整交付 ZIP 为 188,074 B / 98093e402866f30426c8dc6ead7aecd1a36c76cedebbadb2b1f60497b25c6c19。

一次本片元数据核对先使用 AST.get_source_segment，比作者的完整源码行口径少末尾换行，导致“classifier declared pin”检查退出 1。该原失败记录保留；随后只纠正核对口径，包含末尾换行后为 3,599 B / d67ca26429d06ad03d0b56d75fa5f514f01992956560067a8b0e8e84f821ce90，与两份完整源码及声明一致。没有改分类函数、执行分类器或进行任何科学重跑。

## 新 F 与原 V4 准备环境分开绑定

build_point.py:21–31 将新执行 provider 固定为 V5 MF `08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a`，其 source/root 和两 F 的 key 全部使用 V5。准备来源单独固定为 V4 MF `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`。

preparation_metadata 在 395–397 行首先读取 V5 source 中原字保留的 V4_PREPARATION_BINDING.original.json，必须为 1,787 B / 384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb。两 F 配置里的 preparation 必须完全相同，并等于这份原件。该原件实际 job 为 1a2bcb607c7-49c7-8869；新包没有创造“V5 preparation 成功”。

后续核对使用旧 V4 的完整请求、START、STATUS、LOGS、receipt 和 report，要求旧 MF、旧路径、成功/exit0、完整持久化、原空 stderr 门，并核 archive/report 身份。大 preparation archive 和 inventory 在本 helper 仅作为完整描述符，不再次重读；完整环境准入仍来自 root 已保全的实际验收。

F 的 executable、current_environment 及最终同点请求都保持原 V4 shared_environment_v1/venv/bin/python。新 provider 不是新 Python 安装。metadata 只核观察描述符；原 eg_admission 在真实同点进程中仍会比较 sys.version、解释器实际 resolved 路径、NumPy 版本和两模块的当前完整文件，并拒绝 Torch 已导入的进程。

## 新 stderr 接口严格位于正常成功之后

normal 的 304 行先保全四份完整正常原件；307–320 行核 job.id、成功/整数 exit0、完整/持久化/终态发布、无 retry/timeout/cancel，以及两个流的 bytes_hex、text、offset/size/EOF、seen/stored、fsync 和截断状态。只有这些门通过后，324–327 行才允许两份固定 V5 F 进入分类器。

unit_stderr_profile 与 V5 provider 的完整函数 UTF8 原字相同。forward 允许空流，或从零开始、最终 1376/1376 的完整固定 Loading weights 显示；每个字符均受整个正则、单换行、CR 帧、单调计数、百分比/进度块及时间/速率限制。warning、traceback、ANSI 或额外文字都不被接受。这个门没有把进度条当作数学成功，也没有删除原 stderr。helper 另存分类结果，原日志仍在 originals 中。

原 preparation 继续要求空 stderr，未来 replay 的函数分支也继续要求空 stderr。本点 metadata 不调用 replay 分类分支，不给十次 R 作提前准入。若新的真实 F 输出超出冻结 grammar，它应被拒绝并完整保留，不能临时放宽或清洗日志。

## 原 58b6 计算与 19 源门保持

原同点 whole MF 仍为 `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`。build_point 中 PROFILE、KEY、SEMANTICS、PACKETS、RESOURCES、八 observed 身份、checkpoint 与三个旧 export 身份均与旧 metadata V1 相同。

eg_sources.configure:84–94 并非盲信新 provider whole MF。它首先要求七个 projection 模块、九个 encoder helper、NDU_BOUNDARY_SOURCE_PINS.json 共 17 件与旧 reference 完全相同，再要求 ep_environment.py 和 ep_entry.py 两件与原 desktop boundary 相同。本片直接对 V5 实际 19 文件、其 whole MF 条目和原 reference 条目逐字核同。V5 的修正位于控制/环境元数据边界；这里被 58b6 强制锁定的 ep_environment/ep_entry 没有改变。

因此不需要仅因 V5 whole MF 不同就修改 58b6 计算包或科学 key。metadata 指向新 V5 projection_root，真实同点入口仍完整 inventory/hash 该实际 provider，并执行原 19 源门。所保留的 reference MF 不被冒称为实际 V5 whole MF。

## F、W、root 决定和 input_identity

actual_forward 固定两份新 V5 路径、原观察输入与 model_root。实际 REQUEST 必须逐字段等于预期，包括 executable、完整 args、cwd、key、timeout/memory/cpu/nice。START 的 canonical job.id 与 status/logs 必须同一，并与请求 args/cwd/executable/host/key 相同。

F receipt 要与完整 stdout JSON 相同且 passed、exit0、wall≤1380、artifact 完整读回。FILE_MANIFEST 中 FORWARD_REPORT、VALUE_TICKET、FULL_TYPED_READBACK、RESULT 的完整原字 pin 被核对；固定计数仍为 4 foundation、0 replay/VJP、12 named、42 captures、44 frames、0 update/target。两个 job/live_session 和 journal 必须不同，而完整 projection_words 身份必须相同。此处读取票据和元数据，不重新执行 F typed reader；实际 58b6 读取 F 原 typed 图和 W 时仍有自己的完整门。

七个 root flags 必须全为实际 true，每一项有 1–16 份非空来源描述符，全部原字先保存再检查。模板仍全 false；global_first_run_assertion 必须 null，new_targets_authorized 必须 false。**保存一个证据文件并不自动证明其语义；这些判断必须来自 root 对对应实际来源的独立准入。** 本 helper 没有自动生成科学 PASS 的路径。

binding 的字段集合与 eg_admission 的精确 set 相同。先对不含 root_review 的完整 binding 作 canonical SHA；保存带该 input_identity 的 ROOT_REVIEW；最后加入其完整描述符，形成 ROOT_BINDING。这与 eg_admission.input_identity 排除 root_review 的定义一致，不构造循环 SHA。七项决定绑定实际 input_identity，不是可用于任意后续输入的泛化授权。

## 请求、持久化和资源

MAKE_REQUEST 全读本包 MF/27 payload，验证实际输入完整且无空槽，正式工具字段使用 stdin；完整 build_point 源位于 -c 参数，实际原 REQUEST 因而保留执行文本。源 SHA 是外部 root/source/request 的绑定，不是远端 helper 能自证的根信任。

新 metadata root/key 使用 v5；输出科学请求仍是原 58b6 key、原 first_same_point_v1r1 output、4800 s normal、3 GiB AS、3600+900/4500 s 与 CPU4200/4500。只有 binding 文件名变为 ROOT_BINDING.currentV5.json。root 应 create-only 复制输出 ROOT_BINDING 原字、核完整 SHA 后再使用该请求；metadata 本身不创建科学输出目录或发 START。

旧 peer 指出的本地 request 目录父目录 fsync 范围缺口已在 MAKE_REQUEST:88–90 补齐。远端 Saved 的创建/完整输入保存/文件及目录 fsync/回读/最终输入 token 不变。所有原始值先保存后做后续字段断言。

内部60 s work + 至多30 s close，总绝对90 s；CPU80/85、AS512 MiB、输入4 MiB、读和保存各64 MiB、单文件16 MiB，normal120 s。Deadline/Saved/main 与旧冻结实现逐 AST 或逐源码相同。work alarm 先武装一次绝对 closing，再抛 WorkExpired；hard closing 直接 _exit124，末尾不解除 timer。硬终止只保证已 durable 的前缀，不承诺一定形成最终 receipt。没有把这些上限说成已实测充足。

## 当前可执行次序与不可替代的门

1. 等待两次新 V5 F 真正完成；root 完整接收其 normal、归档和 typed 原件，保留旧 V4 失败。
2. 取得实际当前 V4 Python/NumPy 环境观察、已通过的 native 来源及同 key 对账；七项决定分别附实际证据。
3. 才使用本新 metadata 入口生成原 58b6 binding；这一步可以使用本报告的条件源准入。
4. root 完整读回新 metadata 输出并原字安装 ROOT_BINDING.currentV5，随后独占原同点科学启动。十 R 只能消费这次真实同点的实际返回；未在本片提前宣称可执行或成功。

本报告没有更改中央44项，也未把 word-only 资格通过、source install/CONTROL 成功、模型加载完成或 metadata 通过写成整条端点训练成功。

