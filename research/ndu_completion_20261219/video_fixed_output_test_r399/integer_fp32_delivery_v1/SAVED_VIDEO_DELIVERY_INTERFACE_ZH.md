# 原视频 raw-word reader 到新整数交付的最小接口

状态 SOURCE_ONLY；下面是 root 后续一次有界任务的设计，不是已运行 worker。
本包只实现单像素整数核与固定边界资格，不实现或启动物理 owner。

## 1. 原件与新权重分开

原 archive：
13596842 B / 11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450，
完整 Git blob 91b5416ae284a1780367b13af9be5fb1243f5475。
原 reader 包 f4737b50b6a940acef344b125bf8c7eeaf4a0d14；
本包随附其三个完全同字依赖：video_quadratic_io.py、video_quadratic_coefficients.py、INPUT_BINDING.original.json。

原 INPUT_BINDING 的 frozen_test_weight 仍是旧 263664964253/2^41；不得原位改写或当作此次权重。
新拟交付权重是 root 已保存连续诊断选出的 6396442686814087/2^54。
Root 已报告其实际保存在普通 commit f8a58f848eb6f4c927bae35dc6f7cccd23289e0e。本审阅未读取该 RESULT 原字，不猜测其文件 SHA 或字段路径。
新 owner 必须绑定原连续 RESULT 的完整 bytes/SHA、其真实选重字段和原有 ideal regret 上界字段；不得重新 solve 取得这些值。
SAVED_VIDEO_SOURCE_BINDING.json 明示此项 AWAITING_ROOT_ACTUAL_BINDING。该空缺不影响通用整数核证明，但当前规划不是可派发请求。

## 2. 已有 loader 的真实接口

video_quadratic_io.load_fixed_inputs(archive_path, original_binding_path, journal)
返回 (words, capture_ids, window_starts, original_binding)。
它完整核原 28 tar members、四 .pt 的全部 ZIP directory/metadata、storage 长度和 byteorder；
只读原 uint32 storage，不执行 pickle 或 Torch；array("I") 在非 little-endian host 上显式 byteswap。
words 的角色为 copy、final100、target、delivered。新混合只消费前三者；旧 delivered 仍可由原 loader 保全，但不冒充新输出。
shape=(34,4,3,32,32)，每窗 12288 个词，共 417792。窗口顺序为 capture 0 的 start 0..16，再 capture 1 的 start 0..16。

只复用上述 loader。不得误调用原 extract_saved_coefficients/reduce_window：它们绑定旧 w0 且属于已完成任务。
target 的数值准入可复用原 coefficients.dyadic(word)，再将 m·2^e 转成 m·2^(e+149)；仅使用这个精确解码函数，不计算旧系数或优化器。
C/F 由新核自行验证；target 也必须在 [0,1]、有限且非负（±0 可等同）后才进入 MSE。

## 3. 规划的单次数据流程

建议后续入口为 generate_integer_delivery(..., fresh_journal, create_only_output_sink)，实际源码由 root 单独冻结。
先完整核源、解释器、archive、原 binding、原 selection RESULT 和新 binding。
逐窗口/像素：
1. 先挂 window/capture/start/pixel、C/F/T 原词与 fresh scalar journal。
2. 调 mix_fp32_word(C,F,p,k,journal=...)，保返回整数、当前误差见证与工作计数。
3. 用同一返回位型对应 Nr 和已核 Nt 算精确 (Nr-Nt)^2；保 pending 新累计量。
4. 将该 word 作为 4 个 little-endian bytes 写入新的独占文件。短写按真实完成字节计数并更新 prefix SHA；成功才提交 completed_words/窗口累计量。
5. 任何失败保当前完整 journal、已完成窗口/部分和、真实输出前缀、第一错和次错，不重放旧未知任务。
物理写与数学完成不是一个原子操作；若只写了部分 word，要分别保 bytes_written 和 completed_words，不以摘要伪称完整 word。

成功产物至少包含：
- DELIVERED.INTEGER_RNE.u32le：417792 词、1671168 B 完整原字；
- 34 个原 window/capture/start 身份和精确 MSE [numerator,denominator] 十进制整数串；
- 共同分母 D0=12288·2^298=3·2^310 及每窗完整平方和，允许另存约分后的同值 pair；
- 新 p/k、所有来源 pins、完整输入/源码/解释器 before/after、输出 whole SHA/readback；
- 累计 checked_operations、最大位宽、实际词数/写字节数、阶段计时，0 模型/forward/backward/训练/optimizer；
- 当前全域 r=2^-25、E_NDU=2^-24 的适用前件，以及与原 R 连接后 R+2^-23 的新整数交付域 regret 上界。

后续如独立求当前新输出的 NDU，应只对上述 34 精确 MSE 作两个矩与一项根封闭，另计 root/位宽/时间；不能重放原连续优化。
当前 SOURCE_ONLY 包没有运行这些步骤、没有输出词/MSE、没有宣称新质量或启用。

## 4. 科学范围

这是同一已观察 test 窗口上的 posthoc 经验最优诊断后继。新选择不是新的 holdout 测试。
新核与原 Torch 交付序列不同，不承诺旧机器输出逐位相等；原来源、旧冻结策略和原负/正结果均保留。
未含两分支获取成本、付费终值、预算可行性或原主干递归目标的改进结论。
