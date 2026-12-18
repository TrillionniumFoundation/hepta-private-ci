# Tiny 首跑只读收件与精确算术复核

状态：候选，未 AST、import 或执行；不替代首次真实科学运行。只允许 ROOT 将实际已取回的原字节绑定后运行一次。任何失败 reader 的版本、argv、退出状态和原输出均保留，不隐式重试或修改原科学接受项。

## 1. 固定来源与输入

科学源固定为 ef2825b44be0c48e5c85f189b65eff50343c4681，26685 B，SHA256 eed469698c80ae5beef2f4583de94e1b3fcde0168642bfffdacb5d3488eb047e。父入口为 1294098a176312d49695731b12b8a2bf8014e038；协议为 75bb435be3ea4cb880c06a85259b8f5ae6314a59；完整交付 66c16584497899cb828813341a0297cc6126a1d5。业务 request ID 固定 ndu-tiny-four-media-joint-20261218-v1。

输入有六件：冻结科学源原 bytes、原 ZIP bundle、原 worker receipt、原 normal collect JSON stdout、原 stdout log、原 stderr log。每件读前检查普通文件/末级非符号链接与大小，按 cap+1 读取，同一内存快照参与全部验证，结束再逐字核原文件；不使用 remote path 发起读取。依赖 ROOT 已完成正常传输与来源保全，不将几个自报 hash 升级为独立执行证明。

输入 cap 分别为 64KiB、1MiB、64KiB、2MiB、2MiB、2MiB；除科学源外五项实际合计须≤2MiB，口径与 owner 一致。这个先逐项读取的最大临时输入量有独立上界，不宣称读前已经通过合计门。

ZIP 严格为 13 个预定普通文件、无加密、ZIP_STORED、无重复名；不解压到磁盘。逐 member CRC 由标准库检查，并核原 SHA/size 清单。12 件原文件各≤256KiB、合计≤768KiB，清单本身另限256KiB。

正常完成域要求四轮日志完整、worker complete=true/exit0、normal terminal succeeded/stopped、原 adapter job 一致且 release 完成。complete=true 但 synthetic_mechanism_accepted=false 是可通过收件复核的合法负结果。输入若为失败或未知状态，reader 会保留已读身份并以非零退出，绝不补造缺失轮次。原包和失败 traceback 仍在，不把本工具写成通用失败轨迹分析器。

## 2. 媒体原件的独立读取

tiny_media_readonly.py 不调用科学源函数，只读取已归档的八份文件。文本核固定方向串；PNG 核 signature/chunks/CRC/IHDR、受限完整 inflate、所有 filter 与完整像素；PCM WAV 核真实 RIFF/fmt/data、16000 个样本及固定波形；AVI 核完整 RIFF/headers/index、四个完整 BGR 帧与运动方向。

这是对八份有限规范原件的独立格式/内容检查。不会执行 emit、重新生成任何轨迹或声明已支持一般自然媒体。PNG 单次输出上限3105B，并核最终恰3104B、eof、无尾随数据；RIFF 分块数量受限。

八份原件的 size/hash 与 media_manifest 逐项匹配。每 cell 保存的首路径，其 bit、command、reward、两份 payload SHA 与模式计数支持同时核验；总计核到256个归档首路径。

## 3. 四轮精确数值检查

每轮必须按16 context×4循环 pair 的预定顺序，64 cell各1024、每cell八个整数计数；四 seed 28001…28004。所有计数先拒绝 bool/float，逐cell、每轮、总数闭合。源计数索引和原始媒体大小足以重算每个模式造成的发送/接收字节总量，核累计计数/字节量与 receipts。

从八类计数独立累积 Ehat[W]、Ehat[Wk]、Ehat[WB]，用
gω=(Ehat[Wk]−2ω Ehat[W])/[ω(1−ω)]，gp=(Ehat[WB]−p Ehat[W])/[p(1−p)]。
这与科学源逐路径 score 和同义，但实现从计数矩使用另一代数形式。梯度、八项 score 表、box 投影、实际位移、ε惩罚、L=1下降门、hold/commit 和整个参数链均用 Fraction 重算；原 Fraction 字段须等于独立计算的规范整数串。

解析真值使用独立八条原始 coin 路径的概率多项式积分，以及生成概率的显式导数；不调用原 partition/gradient 实现。它只复核此前已保存的 after-selection 审计，不选择新参数。逐轮核真实梯度、误差事件、真实收益、下降蕴含，以及同批未门控候选的原声明。

rounds.jsonl 每行 bytes/SHA 与 summary 的完成索引逐字核对，proposal 与 audit 两份副本必须一致。trained_model 必须绑定最后 committed 两参数。

最终同ω static 两候选、完整反馈比较、费用后分段有理下界、不同受限类 oracle、固定错误边缘分解反例与理论16exp(−8)有理上界均精确核验。counterexample 的联合四格由八路径重新积分，不只比较同一字面常量。float log2 只验证为有限并原样引用，明确没有把 libm 点值升级为严格区间。

## 4. 不能由聚合收件证明的事项

只核保存的 MT state 结构、word 域和自身哈希；不由 seed 重建状态，不推进 RNG，不从三个公开 randrange 计数推断内部随机 word 次数。

只检查 send/receive 摘要相等及累计 receipt 链。计数决定字节总量，不能决定全部事件的时间顺序；完整流 SHA 不从聚合表重算。256 个首路径不能代表另261888条逐路径明文已独立取回。

固定分层排程不是随机 context 的 IID 媒体轨迹。reader 的精确算术通过，不证明 PRNG 或总体统计独立性。条件 Hoeffding 结论仍依赖新一轮理想独立 coin/固定分层均值合同。

仅凭原件中的 used_for_selection=false 不能证明实际因果时序。这个解释继续依赖精确科学源的既有静审和 ROOT 保全的执行来源，不是本 reader 对远端执行的独立证明。

resource.getrusage 数据仅作为原 worker 在发布前记录的 CPU/RSS 观测。核 Linux RSS 单位和数值一致性、记录三个 rlimit，但不从 receipt 推出真正 cgroup、CPU affinity、整次云成本或资源强制已被独立验证。κ=1/64仍是冻结逻辑费，非测量成本。

## 5. 运行与保全

仅标准库和同目录只读媒体 helper；不 import/compile/exec 科学源，无网络、模型、RNG、H、子进程或训练。拟使用单核、CPU8/9秒、wall20秒、AS128MiB、单输出256KiB的外部监督；reader 自身15秒检查是附加检查，不声称可中断所有系统调用。ROOT负责真实约束、argv、解释器、原输入身份与最终退出原件。

命令形状为：python3 -I -B verify_tiny_receipt.py --source SCIENCE --bundle BUNDLE --receipt WORKER_RECEIPT --collect COLLECT_JSON --stdout ORIGINAL_STDOUT --stderr ORIGINAL_STDERR --output-dir FRESH_OUTPUT。
其中所有大写路径必须由 ROOT 绑定实际原件；本稿没有预造远端或本地收件路径。两个 reader 源须在同一目录。入口只读取自身目录的固定 helper 原 bytes，核5026B和固定SHA后 compile/exec同份原 bytes，不依赖 sys.path/PYTHONPATH 选择同名模块，兼容 -I；这是本reader的只读格式辅助代码，绝不把科学源传给 compile/exec/import。

输出 reception_review.json 含六输入身份、全部 member hash、四轮精确结果、原接受项复核和明示不成立的主张。输出目录只能新建；不删除输入、旧 reader 或任何失败目录。源前后会再做 hash 检查；解析/算术失败给原 traceback，未完成的数据不补齐。

本阶段尚未运行。完整本地源只做文本/哈希读取；没有额外模拟例子、旧训练重跑或新的质量样本。首次实际 run 后，ROOT应把这版 reader、实际命令、输入身份、报告、stdout/stderr及监督回执共同留存；若有真正 reader bug，修订须另存版本和失败原因。
