# Frozen Gate native88：科学接口独立静态终审

## 结论与已读范围

未发现阻挡本次冻结单次验证的数学或科学接口缺陷，无需修改这份源码或新增资格套件。该结论允许 Root 继续完成外层运输及实际准入，不等于模型已经执行、科学门已经通过或任何环境已经就绪。

完整读取未引用 tree 42a2f8bc277c7f7ce74e346c7b389720867f2db3 的全部 16 件：新 driver、inputs、outer、protocol、freeze，6919 B 固定 router，以及十份逐字复用的依赖。15 项 freeze 身份与实际读取 bytes/SHA 全匹配。主源身份：

| 文件 | bytes | SHA256 |
|---|---:|---|
| gated_native_driver.py | 38925 | b3089026813513e67c5408942a1b36082a42279408b86f246b7ae283825db8bb |
| gated_native_inputs.py | 15329 | 02725c0da706ef05f8411ae35d2dfd1552a14fb2a416ea04aaa1fe2368e0ddc0 |
| frozen_cell_router.py | 6919 | b804c05f80f9e545ccf0e889cdf42f1219fa48cb0529993c66f0a2b0bf900d5c |
| gated_native_outer.py | 24774 | 0edd6a6ae1dbef9aa05f3a2e00adbcc9bee2582fe8b5d14eb5e45b6338ce820e |
| PROTOCOL_V1.json | 7516 | 61359cf328e179bebc65406d1501c8b61d17805b6422a2ea8164f9beeab50d50 |
| SOURCE_FREEZE_V1.json | 2276 | 8a882a9b4baff37e3113fa51af0ffa3db61a90a9116c6f54df73fcebaa01d6a0 |

此外对已保存的旧 native88、retention64 和 token JSON 做了 174 项来源/schema/计数元数据对应检查，均匹配。它们不涉及 logits/hidden 数值运算，不读取 NPZ、不执行新源码。附属 JSON 保留具体检查范围。当前 0 Python import/AST、0模型、0分词、0 Gate query、0数组解码、0资格或科学执行。

## 一次实际 body 前向与路由

每次 call 只进入原 NativeEvaluator 的一次官方 model 调用；use_cache=False，attention_mask/position_ids 来自当前真实 token 序列。输出必须为 F32，形状 (1, len(ids), 50304)，且没有非空 cache。新 wrapper 先把原较宽的计数上限收紧为 88 calls、1136 positions 和四个阶段上限。

先安装的 capture pre-hook 只复制当前最后一个 hidden；后安装的 Gate pre-hook 接收同一实际 head 输入，独立取得该最后 hidden 的原 F32 字节。两者及 forward record 的 hidden SHA 必须相同，query/hook/call_id 也逐次相同。Gate 类没有 prompt 标签、target、golden logits 或旧 hidden 参数。原 6 份 NPZ 虽在模型前加载，其数组只在 call 返回后的 compare_gold/pair_measurement 中使用。

原 head 必须是未替换 forward 的 torch.nn.Linear，CPU/F32、无 bias、50304×128，并与 input embedding 不共享存储。Gate 只原位复制 0/2502/4797 三行的已固定绝对 F32 字节；随后仍执行这个完整 head 的原 forward，不使用独立三行矩阵乘法。每次复制前后均逐字核三行，完整参数状态另在阶段末核验。

明确的架构范围是：最后位置的 hidden 选择本次整个 head 调用使用的一个完整权重状态，完整序列都用该状态，但只验收最后位置 logits。这足以定义本协议逐次生成的输出；不得另称为一次调用内每个位置各自路由，或仍是单一全局线性 head。

## 固定整数门

F32 的绝对实数值写成 U·2^-149；Q16 就是对 U/2^133 作 nearest-ties-even。normal 的 U = (2^23+fraction)·2^(exponent−1)，subnormal 的 U=fraction；源码正确处理两符号，signed zero 量化为零。先用 magnitude≤0x43800000 限定 |h|≤256，非有限/越界沿原规则选父分支。

合法 Q 坐标及 center 坐标在 [−2^24,2^24]；128 项距离平方不超过 2^57，固定 radius²≤2^55。源码对所有合法 query 算完整 12 个距离，并以 distance≤radius 命中闭球；多命中只使用同一候选一次。7776 B body 与1536 B候选分别固定完整 SHA，不重求 Di/Ri、不调半径、不从新64拟合。此处只静态复核公式，没有重新执行任何量化或距离。

## 输入、6 个 golden NPZ 与顺序

11 个输入全部先做有界整文件 SHA，随后才数值导入。旧 native88 的成功以及原 retention64 的完成负结果都可按各自真实状态准入；没有把 retention64 的 0/64 负结果抹去。checkpoint、patch、76 项父/候选/恢复状态、官方版本与复用源逐项同源，原 parent/candidate 除 lm_head.weight 外相同。

6 个原 NPZ 分别为 teacher12、free12、parent_a32、parent_b32、candidate_a32、candidate_b32；合计 152 行、18 个 NPY。读取契约要求原完整 SHA、ZIP_STORED 三成员、固定 call_ids/hidden/logits 名称、C-contiguous int64/F32、准确形状、完整数组 payload SHA、逐行 hidden/logit SHA、原 call_id 和 input_ids 对应。parent/candidate 的新64 hidden 再作完整字节比较。

实际元数据已确认 teacher call_id 1..12，free 77..88；四个 retention captures 各自是 1..32，不能错用全局 call_id 作数组下标。driver 使用各 capture 内的正确 index 并核该行原 input_ids。12 teacher 与64新点共76个不同 token 序列。新64是已曝光开发输入，不是新留出。

阶段为 teacher12、曝光64的前32/后32、四条递归链。完整位置账本为120+438+458+120=1136。88是四条链各实际完成3步时的最大值；每链可在早 EOS 后结束，不能补齐或虚报88。

## 科学接受与真实递归

teacher 用完整50304词表的实际 F32 logits，先精确提升成 Fraction 求 target-minus-最大竞争者，保持原 margin≥1 门。三行加 outside 的压缩最大值还须与全词表 margin 一致；不拿近似差或只看三行。

64保护使用原完整父 logits 与当前实际完整 logits。outside原字节相同后才适用三行精确 1/5000 门及点态 oscillation KL 界；outside 不同时保留明确负结果，不误用三行上界。完整词表 F64 KL 仅统计，方向 parent||actual，温度1，负舍入不截断，不作严格实数 softmax 或科学接受门。

自由生成每步从当前实际 argmax 追加 token，EOS立即停止，最多3步。只有实际当前 prefix 与已保存 free prefix 完整相同、且当前选择候选时，才比较对应旧 candidate golden；偏离时记录 reference unavailable，不误套 teacher hidden 或目标前缀。该情况下仍保留真实输出/路由并完成可执行的负面测量，不为“得到正确答案”重试。

完整正结论同时要求 teacher12选W1及margin≥1、64原严格门与argmax保持、64全词表父字节相同、4条实际EOS链及各步margin、所有可用 golden 的 hidden/完整logits/outside字节相同。outer 只有全部正门成立时才要求完整88/1136；正常负结果允许80..88 calls并保持completed与scientific_gates_passed分开。未使用旧结果预写新通过。

## 恢复、失败与成本

模型由单一同步进程专有；hook不是并发锁。原模型必须没有既有 module/global前后hook。每阶段末按实际最后路由核完整76字段，且总共保留父前态、4个阶段态、最终恢复态6次观测。finally先移除Gate、再移除capture并刷新已观测数组，最后恢复整个原父 head，并检查全部76字段。普通失败下各项清理分别留错；没有把“复制三行成功”冒称完整父恢复。

driver 保留 attempted/invoked/returned/validated 和 reserved/invoked/returned/validated positions，路由另有 query/hook/copy、量化词与距离计数。计数是公开逻辑操作或提交长度，不是底层硬件 FLOP；safetensors/NumPy/Torch 内部 I/O 不因人工计数而被视为已全部拆分。模型 API、六原 NPZ 读取、全词表统计和hash成本均由真实进程耗时覆盖。

outer 的 owned Popen/wait4、480秒晚终态拒绝、5秒有限清理、no-handle UNKNOWN/CPU-RSS-null 修复均存在。它先完成全部scan/hash才置 inventory_complete，partial保留不会冒称全输出。child450/460 CPU、AS8GiB、1 CPU、24MiB science输出、固定每文件/metadata门和最终32MiB运输profile仍应由Root正式入口绑定；这份prepared源码本身不分配云资源。

final JSON自身write/fsync/stdout不在其内部快照内，outer wait4覆盖完整child；父最终序列化也有独立截止说明。正反科学结果都必须收齐权威终态和完整产物，unknown不能自动重派。尚未形成或运行的运输wrapper、编译器/底层kernel证明和未来样本均不在本审阅通过范围内。
