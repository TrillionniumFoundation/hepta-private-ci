# Cost V2 执行前静态复核

结论：GO_STATIC_WITH_LIMITS，0 imports/资格/Reader/native。完整读过两核心、31-case 源、执行 runner、protocol 与修订合同。六文件 bytes/SHA 均等于 SOURCE_MANIFEST_V1.json 的冻结身份（9104bfc829fc1f6490eee52ff5bd512ab6105cb2e3b96e512feecc710dfa9f50）。

已核修正：非空CPU禁止UNKNOWN；unfinished完整树CPU和bytes_written只给下界，精确量null；RSS/输出under-budget需终态；TREE_PEAK_UPPER_BOUND<=cap才支持within，>cap仅incomplete，精确或下界>cap才violation；科学完整度字段明确不含工程。原V1文段由末尾V2修订覆盖，逻辑保留字节与物理分配分开。

31个固定人工案例涵盖两项独审问题、unfinished共享/单位成本、上界单向含义、固定56分母、reserved累计及三E调用。case02/31只证明给定记录成本字段完整，scientific_completion_established仍false。runner在import候选前校验完整六源、解释器、GO和31项顺序；create-only输出，保留失败/原件，不调用模型/native或读取真实任务数据。

无新的执行阻断。非阻断解释：cpu_missing_or_partial_phases目前计“CPU覆盖缺失或局部”的phase数，未结束但已覆盖整树的phase由unresolved_phases与cpu_ns_complete_tree=null表示；不要把该计数0单独解释成终态完整。真实计量覆盖、原件真实性和全部阶段有没有漏记仍需实际监督器/owner证据。
