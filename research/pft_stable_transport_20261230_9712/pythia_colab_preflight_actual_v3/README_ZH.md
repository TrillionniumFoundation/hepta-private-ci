# Pythia-14m：Colab V3 元数据与环境预检已完成

本轮是一次实际 Colab CPU 预检。正常入口依次到达 PLANNED、REMOTE_TERMINAL、COLLECTED，最后确认 owned kernel/runtime 已释放。它闭合了正式输入传输、官方类导入、原始 token 重现和预检终态证据的缺口；完整模型编辑实验仍未执行。

## 实际结果

实际环境为 Python 3.13.18、Torch 2.14.1+cpu、Transformers 5.24.1、NumPy 2.4.6、tokenizers 0.23.3、safetensors 0.8.0。三份官方 GPTNeoX 类源码的 SHA 与版本锁已保留。GPTNeoXTokenizerFast 在该版本解析为 GPTNeoXTokenizer；原 prepare 验证实例 is_fast 为真。

实际仅一次 prepare，tokenizer 初始化 1 次、直接 encode 40 次、直接 decode 8 次。记录的网络、权重打开、预训练加载、模型初始化、模型 forward、子进程调用尝试均为 0。未安装包，旧资格没有重跑。Python 审计与主线程调用计数依赖已审源码和可追踪的 Python 入口，不是对所有原生库行为的系统级证明。

新的 INPUTS.json 为 12,060 B，SHA 为 54ae17f938ad30bb7dbaf630d680457485346c86eb2d874d7efad2b7c10ea065，与历史原件逐字节一致。4 个固定目标、32 个拟合保护前缀，N=12，4 个含 EOS 的目标长度均为 3，edited_token_ids=[0,2502,4797]。112 个 forwards 与 900 个 positions 仅是未来协议上限，本次实际为 0。

## 资源与终态

wait4 完整子进程 wall 为 27.55174547999991 s，CPU 为 22.191043999999998 s（user 21.122459、system 1.068585），峰值 RSS 431620 KiB。外层 source operator 在最终写回前的 wall 为 27.608309858999974 s、自身 CPU 为 0.148894123 s。这些分别计量，不能相加当成独立的总 wall，也不包含控制平面全部开销或未提供的云账单。

外层正常 CPU600 receipt 实测 AS16GiB、CPU550/560、文件4MiB、单 CPU affinity、nice15；没有 cgroup 总内存/CPU 配额声明。冻结的内部 preexec 进一步请求 CPU90/91、wall120、AS8GiB，并保留更严格的继承限制。内部 AS8GiB 是已审代码执行路径约束，不能改写成外层 attestation 单独实测到的内部 getrlimit；地址空间限额也不是 RSS 上限。

外部 3 个 JSON 数据总计 2,119,574 B，正式输入通道运行前后哈希均通过。代码源 103,745 B，低于正常源上限 262,144 B；所有 Python 与校验逻辑仍在代码包，只有公开 metadata 经过私有认证传输。原 V2 计划因 source limit 失败的原回执保留，V3 使用独立修订身份，没有修改限制。

14 个结果文件共 115,578 B 全部本地收齐并匹配 provider manifest。新 postrun 审计 201/201 条通过，包括 30 个源字段及含 freeze 的 31 项 operator 身份、provider 完整终态、私有输入生命周期、release、官方类源码、prepared tokens、资格与成本。一组文件的读取不是原子快照；每件以完整终态字节哈希绑定。

## 文件与解释范围

prepared/ 保留执行前冻结的完整公开源包，内部 waiting/prepared 字段是历史冻结状态；本轮实际终态见 actual/。transport_qualification/ 是已经执行的一轮新传输资格，8/8 组、46/46 检查，完整子进程 wall 0.20642156199937745 s、CPU 0.18817599999999998 s、RSS16256KiB，没有模型、tokenizer 或云工作。

actual/PREFLIGHT_REPORT.json、PREPARATION_STATUS.json、prepared/ 三件及事件文件保持原始字节。带 public projection schema 的文件明确列出原文 SHA 和省略字段。账号、远端地址、kernel/session/job 身份、完整原始日志与私有控制回执只存完整私有 Library 包；不因文件名带 public 就自动公开原始 provider JSON。

原 Pythia 权重 fetch 仍为 UNKNOWN，未由这次独立预检关闭。未来完整 GPTNeoX checkpoint 加载、forward 互操作、贪婪序列编辑与保护检验、持出泛化及端到端性能仍需独立科学协议和结果。本轮 API signature presence 不能代替这些实验。
