# Q3 W/P、RUN 与物化最终独立静态审阅

结论：对冻结包 fa879a63e1fb74a04e2429a83399673d380d8639，本次范围内未发现静态阻断；可以由 ROOT 按原正常请求推进。没有要求修改候选源码、扩大资源或改变 CE∧B。本结论不是执行成功、科学接受或跨环境数值等价结论。

## 原件与范围
- 全文读取 W c79fe77ca36e9f4a07de19119bd9dbddadbfac20（769 行 / 45,650 B）和 P b199f561908543f98b628f0e72715026a839492c（700 行 / 45,569 B）；两前像分别为 95345bc8eb7165ce2e390977aa8d938e9b7da862 与 c686e35bda587b4457bf5b7851abbe2278953da6。
- W 的 13 组 delta d07a25be45b4d1c2da2e3c3ead70f8c23be10902 与 P 的 32 组 delta 554aac09c48e3d5b3257935ba5768aa8ee5ddb6b，均独立正反恢复完整原字。P 删除块按原位置恢复；15 个 W 定义、13 个 P 定义原字相同。
- T ae8ae423f7811f6b896e9da2039fe07a426b9b0f 的已封源码审阅 01f016032f3cd03b9aa476b395c04273abcbbe3c 继续有效：旧 a7a224 的 359 行 / 18,204 B 为完整前缀。M281650、codec1e6ede、intervale51a 继承既有审阅，本轮核其完整物化字节与原身份，不重新执行。
- 全文读取最终合同 91fc55767418508b114376392be86ffabcf29bfb、RUN036e8d、closure0b96cf、budgetd238be、输出上限、108 行 stager、111 行 phase helper、PROCESS/MKDIR/物化请求及完整 18 项载荷。RUN 四替换与 stager 十路径替换均正反全同。
- 共 219 项独立文字/JSON/哈希/容量检查通过；两个自有数据 reader 错误留底且已修正：Uint8Array 不符旧哈希 helper 的 Array 接口，以及误用对象 originals.length。均没有改动候选，也没有未解决检查。

## 实际调用与身份
- load_sources 只按 manifest 加载五个固定科学源；P 只加载固定 admission/phase。Q1 RUN、receipt、tree 与归档是身份绑定的输入数据，没有按其文件名执行历史脚本或反序列化运行对象。
- new builder 收到 model、embedding、mask、cohort 内 public map；目标只在完整构树之后交 evaluate_tree。所有 76 次发射仍真实调用 head、有限值检查和 codec；没有 target、packet id 或缓存 payload 供路由/发射选择。
- c 是本次 initial 的 h0 克隆。文字 head 用 c，非文字/actor/advance 用当前 h；M 内部按原 innovation 处理一次。W/P 核 72 节点、584 个叶 counts、456 份非文字 raw、24 根文字、152 份根 sigma 映射及训练目标 raw、608 份 public/head 输入记录。
- 所有候选权重原字等于拒绝的 Q1 seed95899；115 个 policy 词保持。accepted 基线仍 ef11。新的功能变化由 T 路由给出，没有 BP、优化器、solver、策略搜索或新编码器 forward。
- HOLD 明确保留 ef11 + 旧 current-h/build_tree；COMMIT 才为 seed95899 + 新 memory route。旧路由定义 SHA 和实际执行新模块内的旧精确前缀分别绑定。每个 fresh cohort 使用独立 public map。
- functional_model_id 直接包含 checkpoint、M、codec、T 路由定义、entrypoint、route；runtime/layout 没有直接进入这个哈希。完整可复查身份是此 id 加 source manifest、RUN、运行环境和实际 layout。T/codec 固定 scorer；M/layout 与外层核布局；P 核 CPython/Torch/线程/资源准入。这个外围绑定充分限定本次实验解释，不证明跨环境 F32 逐字等价或实际 uniform E。

## 接受门及独立父核
- fresh 8 train 后按原严格区间 L_new−U_accepted > 2^-32、四个 fixed-mu 均严格提高且全部 canonical path complete，再交 Q3 全部不变性检查；比较基线没有切换成拒绝 seed。
- 缓存的是已保存且逐原字绑定的 baseline/seed 树与原区间输入/报告；W 重建 qualities/counts/fees 对照原 Q1 decision。它没有把这些缓存当一次新 forward。
- 先保存 decision，再 fresh 8 retained eval；eval 不能改选。HOLD 的 fresh eval 元数据须完整等于旧 accepted eval。外部 eval 原件先被读取做身份准入，不等于用 eval 调参或选候选。
- P 不重跑模型/codec/区间引擎；它独立核完整权重、layout、F32 概率对应的 Hamilton counts、73 条 law、费用/Q32/品质、bundle 原字及 CE/B/不变性布尔。科学 HOLD 可仍是正常执行 passed；两个状态没有混写。
- 新 bundle 按 canonical 顺序保全部 raw，包括零 count 路径，不去重。W 全读回，P 全字核 offsets/size/SHA。候选途中失败可能已有 proposal/checkpoint；不能据此前缀宣称完整或接受。

## 原请求、资源与物化
- 科学 PROCESS96ce2ac3d05850fb226d0853ad5d111894d0c101 的 python、TASK、RUN SHA49f9…、P SHA5fa3…与最终原字全同；600 s / 1 GiB / CPU100 / nice15 保持。child 576 s、清理 2 s、每进程 CPU480/481、单文件 4 MiB、日志各32 KiB 保持。每进程 CPU 限额不是聚合 CPU 已测保证。
- 独立展开 output_schedule 得119 child 文件 / 59,671,396 B；加524,288 B父/外部预留为60,195,684 B，距96 MiB余40,467,612 B。5父文件及外部预留均在此额度内，最大单件3,308,492 B。成功总124件；实际耗时/RSS/输出尚须真实回执。
- 完整工作16树、1,216 head/codec 发射、144 actor、128 advance、16 initial、1,168 leaf scoring、2 strict batches；bank 的128次输入校验另计。此为完整成功路径计数，不把异常前缀冒为完成。
- RUN 的51项 Q1原件与旧RUN逐字段/全字相同，总15,894,538 B；连最大131,072 B RUN仍小于16 MiB。此准入子集不等于重新收齐全部120历史文件；bank/runtime/origin读取另计。
- 18份 base64 全部独立解码并核 bytes/SHA；新10份逐 Git blob 同候选，旧8份逐RUN origin同。总386,759 B，新源/RUN238,996 B，stdin520,578 B。SOURCE_MANIFEST五项与实际解码源逐项匹配。
- materializer仅十个固定TASK路径变化：create-only、逐组件 NOFOLLOW、单链接完整 regular file、前后stat和独立完整读回；既存文件只接受原字相同，不覆盖。它只写数据，不 import/执行被写源码。60 s /128 MiB/CPU100/nice15、50 s alarm、1 MiB stdin/512 KiB raw/262,144 B单项保持。
- 当前 binary_write 元数据为 data_base64/expected_version/host/path，CREATEe5042cc7a7bc170fec54610c951467045091947c 精确符合且解码同stager；旧 content_base64 拒绝仍是历史记录。最终出版不等于断电持久保证；外层终止可能只留真实前缀。

## 证明文字收口与限制
理论原稿5e4734的§4仅作功能身份范围修订，最终628c38c234ebb190e6b80d0302ef90719da0c52c，唯一段差da5f6abeb6e984d97b008af1cacb8b83280c5719。公式、H2假设、原24根前提、费用和所有候选源码不变；runtime 的独立数学peerfcd2d58d29b9c5f4122ce74b9129668c8856c21c仍覆盖未变数学，身份段由本审阅对照最终实现收口。
本次输入是同一 narration 的固定受损 caption，不是 video-only 未见语义任务。H2 条件结论不能推广长序列、自然总体、共享网络全局最优或部署资格；text fixed-mu 达1后原 strict-B 饱和边界也保留。
本审阅仅 Git 读取/创建原件与纯文字/数据核；没有 AST、候选/模型/codec/区间运行、H、CI 或 ref 写入。冻结包中的新实际字段为空，本文不预填结果。
