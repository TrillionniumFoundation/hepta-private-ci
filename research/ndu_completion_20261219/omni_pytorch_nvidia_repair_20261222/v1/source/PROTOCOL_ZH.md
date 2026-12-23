# PyTorch-only 启动与唯一 NVIDIA wheel：离线资格协议 V1

## 1. 问题与新版本边界

旧 provider 17a00658-82b6-4da5-8026-fe33a81af239 已失败并停止；旧源码、原 null 模型计数、完整失败原件和 UNKNOWN H1508a 均保留。
本资格只有标准库、保存的官方源码 AST、假环境与完整固定 wheel 字节；不安装 wheel，不导入 Torch/Transformers/FunASR，不连接网络，不调用模型或 GPU。
候选修改 original official_wheels.py 与 worker.py；实际完整云执行另由新的 source freeze、发布回读和唯一请求绑定，不由此资格预先宣布通过。
根发布者消费原官方源证据和实际资格终态；本协议中的 SOURCE ONLY 状态不覆盖后来的真实运行记录。

## 2. NVIDIA 20 情形

固定顺序为 nvidia_cases.NVIDIA_PLAN；6 个接受路径、14 个明确拒绝路径；每项保存 expected_error、actual_error、通过布尔、假请求与时间。
接受：精确固定版本、分发名规范化、原普通 PyPI 一候选路线、精确 NVIDIA URL、原 PyPI 主机、完整官方 wheel→RECORD。
拒绝：无 Tag、Wheel-Version 错、CPython Tag、platform Tag、多 Tag、另一版本、另一 RAPIDS 包、普通 PyPI 两候选、元数据版本不符、另一 NVIDIA URL、HTTP、查询串、相似主机、完整 wheel 单字节损坏。
唯一 wheel 为 nx_cugraph_cu13-26.6.0-py3-none-any.whl，153298B，SHA256 9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef。
独立已保存 RECORD 的 SHA256 为 f3ddadb3693dc4f16c9a1141c5d3cf36224e771893b5a156b3a2e29e8cbbe3cc；_nx_cugraph/_version.py 为 783B/c3d0a0263ac16aee058f3b7481de3c6e677120a8981cca8ba60ee2d90c136903。
fixture 的完整字节通过候选原 record()，假响应每次实际读取 153298B；这是本地字节工作，不是网络下载。
固定 NVIDIA index SHA 表示已经审阅的保存快照，不冒称运行时再次抓取 index。候选仍逐次校验实际安装分发的版本/精确 Tag 与完整官方 wheel SHA/尺寸/RECORD。
本资格没有本次失败容器的实际 WHEEL 文件，故不宣称其 installed Tag 已核；下一真实版本仍须实际通过该门。

## 3. 官方后端决策与 guard 20 情形

固定顺序为 backend_cases.BACKEND_PLAN：7 个官方 AST 决策/反例、4 个 guard 接受、9 个 guard 拒绝。
官方原 import_utils.py 只编译顶层 86–96、220–269、300–309、321–325 四个固定段的 17 个 AST 节点；全部包可用性的 fixture 为 true，版本 fixture 为 2.20.0。
这直接执行已固定 Transformers 4.51.3 的条件，而不是另写同形布尔表达式作唯一参照；它不执行任意导入、包探测或官方整个模块。
固定五键 USE_TORCH=1、USE_TF=0、USE_FLAX=0、FORCE_TF_AVAILABLE=0、USE_TORCH_XLA=0 对应 Torch true、TF/Flax/XLA false。
保留 AUTO 全可用、FORCE_TF_AVAILABLE=1、Flax AUTO、TF/Torch 同时请求、XLA=1 的反例；不把缺少其中键当作等价方案。
另直接执行固定 image_transforms.py 三个 import 条件的 AST，所有 import 均为函数 stub：固定五键只请求 torch；AUTO 请求 torch/tensorflow/jax.numpy。
guard 测试只提取实际 worker.py 中 PyTorchOnlyBackend 类；os.environ/sys.modules/full_common 的文件写入均为 fixture。
拒绝继承冲突、提前加载 Transformers/JAX、必需模块缺失、官方 flag 错/非 bool、环境改变、其他 backend 已加载；失败清理阶段允许尚未导入 Transformers。
fixture 不覆盖完整 NoSiteEntry、整个 LoadedClosure、真实 provider 模块身份、真实初始化成本或模型。
真实 worker 在 required imports、model imports、结束三个观察点检查；不声称两次观察之间不可能有临时模块或任意篡改。
FunASR 的包级递归导入没有被替换/绕过；全部 required imports、官方来源/native maps/ABI/设备/完整 checkpoint 门继续保留。

## 4. 执行与证据

合计固定 40 情形；不增加随机输入，不自动重复，不更改错误字符串以求通过；出现意外错误仍保存该项并继续其余固定情形。
入口先核 source freeze 原字节、所有十个文件的 regular/nonlink 身份、闭合目录、固定 CPython 身份和 -I -S -B/optimize=0，再导入两个 qualifier 与候选 official_wheels。
worker 仅 AST 提取，不 import 整个 worker；官方 reference 源仅 parse/限定 AST；五个参考文件只读。
入口装 audit hook，实际 socket connect/getaddrinfo、subprocess、os.system 请求均拒绝并计数；fixture urllib opener 不访问网络。
publication receipt 由 root 对实际 Git 发布/逐文件回读/真实 ref 观察生成；入口消费其 commit、freeze SHA 与三个真实通过字段。
H 直接拥有单一 CPython 进程；计划 60s/256MiB/CPU100/nice10，无 child、无 GPU、无新科学数据；H 实际终态与双流由外部原请求身份收取。
产物 CASES.jsonl、RESULT.json、MANIFEST.json 和 NVIDIA 两个完整/损坏 wheel 的本地逐步证据目录；完成时 40 条记录和 40 个 passed 布尔必须全真。
I/O、mkdir、open、最终写出/封存失败可能只留下部分原件；真实 H 退出与 stderr 承担该边界，不承诺任何异常都有完整 RESULT。
完整保存首末文件身份、计数、网络拒绝、wall/CPU、maxRSS、全部负例。无 scientific forward、训练、数值模型或现场云资格结论。
实际完成后停止额外测试。后继完整 profile 仍为原 1260 keys、30 个输入资源、4 个真实文本请求/80 backbone forwards、T4/3600s；来源预算仍 128/5GiB/256 请求。
