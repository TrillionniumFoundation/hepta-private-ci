# Fixed48 词级 parity 失败：局部／全局索引根因复核

## 结论

原 SAVED_PARITY.json 把 fit pair 0 的两个输入、左 stop4 特征和右 stop8 原输出，与 FIT.risk_training_head_outputs 的首条左分数接在一起。该 FIT 字段来自 states[512:1024]；其中 digit 是切片内的局部索引。首条 digit=0/stop=4 因而属于全局 teacher digit 512，即 fit pair 256 的左输入，而不是全局 digit 0。

这是一项可由原 producer、原 FIT 和原 teacher 数据直接证明的参考身份错误。已生成独立候选 SAVED_PARITY_PAIR256.json，保留原十个左分数不变，改为它们实际所属的 pair 256 输入／状态，右侧取 teacher 513 已付费 stop8 的原输出。候选类别为 [0,6]，32 原始输入字节 SHA256 为 1b9e8923bb3109f2d5b10961a5cbc02149519450a513f84516e42eefed4a649c。候选没有消费失败 native 实际左分数。

原参考、pair 0 失败、原 H exit 1 和旧质量失败永久保留。本次没有改 native 源码，也没有执行新 parity；更正参考仍需一次独立真实验证。

## 1. 实际失败及范围

原实际 normal ref：a7e334f447bd28407181782083f82fdbb6dc918e。H 1a2b2a8ac03-d253-2fece，digest c70a368f17e1a68d89b5bf806709db0f2bd77629a585a85866089314e3b5372c。原 RESULT 的 passed=false、first_error=actual_expected_exit；前七条命令（两次 compile、list、四个新 lifecycle exact）各 return 0，四例报告通过；第八条 anchor48_parity return 1，native 报 actual_trained_HEADS_saved_word_parity。

原诊断显示 48 个 feature words、10 个原右 F32 words 和两类 [0,0] 与旧参考完全相同，只有新左十个 F64 words 不同。这不能单凭数值差的大小判断为 FMA、归一化或权重布局错误。本审先核来源，发现比较的是两条不同输入的已保存分数。

本审读取了原 RESULT 全字节，逐字段核上述命令和工作区身份；没有在本审重收全部原始 command stream 或两个 ELF payload。它们的完整接受仍由 Root 完成，不将 Root 正在收集的范围写成这里已审。

## 2. 原 producer 给出的精确索引

实际部署文件名为 pen_stop_readout_saved.py，其 blob 为 976f06e895f1c72ef0c393eba28d6e83ebea25ca，17910 B，SHA256 e3975111be8bf9a2f03fe4a8ca3f2a36a29f3cc9611a78130c2e3b6a76294eff。

- L52–65：StateTeacher 用原 row.index 直接写 self.states[i,a]；保存的是 final_view.state.sum + last。
- L186–191：原 fit 和 calibration 输入拼成 teacher 全局数组。
- L194–198：仅 states[:512] 与前 512 个 digit labels 拟合三个头，随后 HEADS.bin 持久化并冻结。
- L199–201：_decode(heads, states[512:1024], "risk_fit_digits_512_1023", ...)。
- L87–100：_decode 从 i=0 遍历切片，并写 records.append(dict(digit=i, stop=stop, ...))。
- L210–217：这些局部记录原封进入 FIT.risk_training_head_outputs。

因此 global_digit=512+local_digit；原 FIT 的 local 0/1 是 global 512/513；pair=floor(global_digit/2)=256。原 FIT 同时明确 head_fit.original_fit_pair_range=[0,256]、risk_fit.original_fit_pair_range=[256,512]。本审静态核全部 1536 条记录按 local digit 0..511、每条 stop4/6/8 的顺序齐全。

原 stop-readout RESULT 在 source_before 和 source_after 均绑定上述 producer 的完整 bytes/SHA，训练核也首末相同；不是用一个未执行的相似版本解释结果。

## 3. 正确 teacher、输入和参考

Root 正常发布的原 teacher_06.jsonl 为 767790 B，SHA256 dd7b4d8acbae313e2b34f3048b0e7813d386a2ef70ba781c3833609649ec32a0。本审完整取回并独立核全 SHA、80 行与连续 global index 480..559；第 32/33 行加原结尾 LF 分别与 teacher_512.json / teacher_513.json 原字相等。原 INFERENCE.critic_fit[256] 与两行 input 完全相同。

左输入：
[60,82,21,74,0,25,34,0,82,27,100,75,54,100,14,75]

右输入：
[100,97,76,100,29,72,0,39,15,8,95,0,78,22,0,16]

新参考的左分数复制 FIT.risk_training_head_outputs[0].score_words，十词与旧参考逐字同；对应 selected=0。右分数复制 teacher_513.receipt.completed[2].logits，对应 stop=8、已 Emitted、selected=6。右侧没有消费新 F64 stop8 头。

左 feature 复制 teacher_512 的 stop4 sum/last。24 个 sum 都是有限正常 binary32，指数至少 4，除以 8 后仍正常；因此只将指数减 3，尾数和符号不变，再接 24 个原 last word。这是保存字的精确整数位变换，没有执行 decoder。新参考还显式携带 producer slice、local/global digit、shard 行号与每个源 pin，防止再次依靠 digit 名称猜身份。

勘误：审计者最初向 Root 请求 teacher_08，是未经核实的每 shard 64 行假设。该请求已撤回。最终依据原 80 行合同和完整 teacher_06 实际字节；不得将 teacher_08 或虚构的 teacher_run_v1 路径写入后继。

## 4. 训练 wire、归一化及实际 native 的对照

原训练核 pen_stop_readout.py（17510ca6f2fbea0499da40fd286ee8f97a16bfb0）全文已读：

- L61–76：F32(sum/8)+last，随后精确转 binary64；没有 sum/4。
- L92–113：mean/std 只由 decoder-fit 输入生成，scale=max(std,1e-6)，lambda=1，intercept 不惩罚，导出 solution.T 的 C 顺序。
- L123–159：PNPSH001 的 104 字节 header；三个 stop blocks，每块 586 F64 = 48 mean + 48 scale + 10×49 weights。
- L161–182：z=(x-mean)/scale；每类从 weights[48] 的 intercept 开始，按 j=0..47 独立乘法、加法，严格大于更新 argmax，低类号平局保留。

HEADS.bin 实际 14168 B 的全字节已从 Git base64 解码并独立核 SHA；header 的 model、training-data、contract 三个摘要均与 FIT/原模型相同。没有把字段值重新训练或重新预测。

实际 native 工作区中的路径是 codex-rs/hepta-neuron/src/bin/pen_pair_support/stop_readout.rs，19560 B，SHA256 f4ddac34ff9119ab5eb87a7d2114bc407886069b86364fd5994eec5babd5fa3a，与原实际 RESULT.workspace_before/after 相同。相对原 19463 B 的 PNPS core，仅把 head 正文提取为 head_from_blocks 并附着 anchor48 模块。去掉统一缩进、把 self.heads 改为函数参数 heads 后，完整 head 正文 1636 字符逐字相等；本包附的是该已存在差分的审阅证据，不是新代码补丁。
