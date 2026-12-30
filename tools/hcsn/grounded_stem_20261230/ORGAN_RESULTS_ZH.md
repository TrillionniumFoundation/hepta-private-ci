# 听写、回读与实际点击的组合试验

[方案](ORGAN_PROTOCOL_ZH.md)在 [69e7f75](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/69e7f750cab452b84c6f9f52c56f57b440e6ba9c) 固定。复用旧的 300 条音频和手写测试集，重新计算预测并核对两份旧摘要。声学判断驱动连续书写，原生 Rust 模型读回笔迹。动作头和 HIA 选择离线 Chromium 的数字按钮。随机布局下五种策略的 1,500 个计划与实际事件读数全部一致，包括决定不点击的情况。[明细](organ_results.json)按真值和上游判断分别计数。

| 策略 | 正确 | 错误 | 不点 | 已点击中的正确率 |
|---|---:|---:|---:|---:|
| 单独听音 | 175 | 125 | 0 | 58.33% |
| 书写回读一致才点 | 157 | 117 | 26 | 57.30% |
| 单独读取额外手写输入 | 218 | 82 | 0 | 72.67% |
| 听音与额外手写输入一致才点 | 133 | 1 | 166 | 99.25% |
| 同时再要求书写回读一致 | 121 | 1 | 178 | 99.18% |

**回读的能力边界。** 书写器输出由声学决策 S 决定，若其余随机性独立于真实指令 Y，则有 Y → S → 回读结果 R。对每个给定的 S，额外观察 R 无法改变真值的条件分布，即 P(Y | S,R) = P(Y | S)。全局上仍可因不同数字的回读概率不同而筛选一部分样本。本次回读恢复了 274 个声学判断，挡掉 8 个原错误，也挡掉了 18 个原正确。这个通道适合检查传输和交付，不能为输入真值作独立背书。

**代价与适用范围。** 设错点代价为 1，不点代价为 c，正确代价为 0。仅用本批测量，双输入一致的总损失为 1 + 166c，单独手写为 82，单独听音为 125。前者同时优于后两者的必要且充分条件为 c < 81/166（假设 c 非负，不计额外输入成本）。附加回读再多拒 12 个正确动作且未减少错误，在此批没有收益。双输入由标签人工配成同一个数字，两位输入者没有天然配对，不能将条件正确率外推到真人多模态指令，更不能把不点当成成功。

## 复算

按 [音频](voice_zh.md)、[手写](pen_zh.md)、[笔迹读回](pen_motion.md) 和 [浏览器](WEB_RESULTS_ZH.md) 准备已校验的本地缓存、Rust 源和运行环境。使用离线 Cargo 依赖。在仓库根目录执行

~~~bash
src=tools/hcsn/grounded_stem_20261230
export PYTHONPATH="$PWD/$src:$vm:$PWD" OPENBLAS_NUM_THREADS=1 CARGO_NET_OFFLINE=true
python -B -m tools.hcsn.grounded_stem_20261230.organ_eval "$fsdd" "$pen/pendigits.tes" "$penroot" > "$work/organ.json"
cmp "$work/organ.json" "$src/organ_results.json"
~~~
