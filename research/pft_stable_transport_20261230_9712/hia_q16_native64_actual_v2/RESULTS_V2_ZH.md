# Q16 原生有限观察 V2：完整结果与范围

## 结果

V2 独立正常链一次完成：六个唯一 mutation 均 completed，固定 retained checker 一次通过 **677/677**。两个参考 batch 共128次 VM入口、两个 native batch 共128次机器入口，全部对应同一固定64词清单；四个角色的结果都与独立字面预言相等，native每行mismatch=false。0warmup、1repetition、0adopt、0模型。原始逐词结果见 [measurements](retained/measurements.json)，逐项检查见 [RETAINED_CHECKS_V2.json](RETAINED_CHECKS_V2.json)。

这64词每角色包含52个合法字（18个舍入零、34个非零）与12个invalid sentinel（4个有限超域、2个Inf、6个NaN）。覆盖既定half-even、正负零、次正规/最小normal及域端点邻字。没有增加样本，也没有重跑V1或完整输入域。

六个原H worker另行一次status/read核验，均succeeded/exit0、output_complete/output_durable；stdout完整字节与已得HIA领域回执相等，stderr全空。原身份及检查见 [WORKER_IDENTITY_CHECKS_V2.json](WORKER_IDENTITY_CHECKS_V2.json)。H exit0只是日志/作业终态，本报告的样本通过另由完整测量验收支持。

## 不变的对象与真实生成物

原Core仍2函数、42 source op、1 export，raw5120B/1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e；canonical5119B/a0ba00a6552c48e8c1a47903f359e8765711eb9ac6fa33bcf5fe3fec6fc42f04。两者只差最后LF。原64词、profile、objective和300s总wall/10s native/256MiB均保持。四个V1 artifact复用，本轮没有重新登记。

新的object为2496B/SHA256 436cca3b75d00b47f655de9d5d5dc7ada7b37be920ad15b3fa6c899ff87dcca1；shared ELF为13768B/SHA256 505c4c85ed0c975a00af45529334ca96fbf30eeece26075c6ac52b68ddf40e2f。两份完整HIA原字节均已收齐核SHA。ELF的同一issued ref同时用于baseline和candidate；objective是artifact_bytes，两边均13768，改善比例0，领域outcome=unchanged。

encoding_check真实再次编译/链接，完整重导出object和ELF身份与首次相同；第二次object引用也与首次相同。两份native_build原样保留在 [首次build](retained/build_receipt.json) 和 [encoding evidence](retained/encoding_evidence.json)。这证明当前实现对同Core重导出字节一致，不是独立ISA语义证明。默认whole-program core_admission与有限native执行成功，也不会使独立unsigned scalar profile突然支持checked-shift。该全输入独立证明缺口仍在。

Git已接受两个binary blob，另附可逆base64文本以便正常文本接口全文读回；当前Git fetch明确拒绝binary UTF-8读取，因此不声称已经HTTP读回这两个Git binary本体。原HIA字节SHA核验与Git文本编码读回是分别记录的事实。

## 成本：不把廉价调用片段当完整端到端

| 范围 | 已观察数值 | 解释 |
|---|---:|---|
| V2 context前派发至协调链返回 | 158.036 s | 客户端连续六阶段及必要读取，含RPC/网络等待 |
| 六mutation服务侧可归属wall之和 | 6.228345942 s | context、candidate、core verify、emit、encoding verify及evaluation-through-report；不是CPU |
| 首次emit领域请求wall | 0.912756701 s | 包含该请求编译/链接及服务开销 |
| encoding verify领域请求wall | 0.889580555 s | 包含第二次真实重导出/链接 |
| 两reference child wall | 0.757960116 + 0.783203814 s | 合计1.541163930 s |
| 两native child wall | 0.211312678 + 0.222442334 s | 合计0.433755012 s，等于ledger native_child_wall_ns |
| 64次native计时之和，baseline/candidate | 106672 / 97780 ns | 仅调用窗口，包含ctypes FFI；同image、无warmup，不能解读为优化收益 |
| 两个当前critical-read领域wall之和 | 1.448030223 s | context manifest与build receipt；独立于六mutation和post收取 |
| post收取首请求至最后worker读回 | 774.069 s | 完整账本28页等只读运输，包含审阅间隔/并行等待，非科学算时 |
| 冻结retained JSON checker | 1.811 s | functions客户端wall，未执行Core或native |

具体原数值、归属及缺失见 [COST_PROJECTION_V2.json](COST_PROJECTION_V2.json)。reference/native child时长已包含在evaluation范围，不能再与上层成本相加。146次本轮H工具调用包括正常前置status1、context内19、post原件读取114、六worker status/read共12；并行RPC的已记客户端时长之和1022.016秒不是总wall。全部服务CPU/RSS、post服务CPU及未测外部费用仍null；full_search_cost_complete=false，未证明净优化收益。

候选diagnostics原件在服务器复用了相同已存artifact/read。其一条request-id匹配的ledger行早于本轮context创建，wall0.663967897秒属于历史读取，已独立列出而没有再次计入V2成本。仅按request-id匹配不足以把该旧行当新计算。

## 记录保全与公开范围

15个retained artifact合计2123930B/45页，另六worker stdout共17338B/6页；完整收取总2141268B/51页，低于冻结16MiB/512页/64artifact门。没有科学重试。最终14份冻结文件身份仍全同。

完整cost ledger实际1815003B/28页、8182行、entries_truncated=false；其中8174行是本轮无法归属的服务历史。原完整账本已读并通过SHA，留在服务issued immutable artifact及私有会话store，**未创建到公共Git blob**。公开包只含本context/当前原request的费用投影、单列的历史缓存读取以及完整原账本ref/size/SHA；28页原transport内容和带完整ledger的checker原返回也不公开。文件名带.private不提供访问隔离。[CONTENT_SCOPE_AUDIT_V2.json](CONTENT_SCOPE_AUDIT_V2.json)逐项说明了排除范围。没有把公开投影冒充原始完整账本，也没有声称已经存入私有Library。

## V1 保持失败，V2 保持有限结论

V1已由Root发布commit a46b331a28f2a36e59de23737007b7a6052767a1，59原件不改：8个唯一mutation中emit因原context总wall过期被E_HIA_BUDGET拒绝，encoding/evaluate未请求，VM/native为0。V2是另行批准的新正常实验，4artifact复用，全部静态核对提前，6个新key只各派一次；没有给V1增时、改profile、重开原context或抹去原失败成本。

本轮闭合了固定64词下Q16 helper的正常Core→direct shared ELF→同实现encoding→有限VM/native观察链。它尚不是完整12×128距离/radius gate的HIA实现，不是全部F32位型的独立机器证明，也不是LLM保持、去中心化运行或吞吐改善证据。后续full gate必须另冻结来源、整数边界、接口与真实调用，不扩大本轮128次native。
