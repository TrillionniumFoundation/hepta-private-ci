# 同为 16 NFE 的真实 CPU 模型轮：原始结果

本轮只派发一次科学请求：`ndu-equal-nfe-63c8b045-81f0-v1`，desktop job `1a288e01a35-774e-516c`。原生状态为 succeeded、exit 0，stdout/stderr 完整且无截断；24 条新输出路径全部完成，failures 为空。冻结科学源来自 `63c8b045b4478c9899cd1198a450214af02670c4`。本记录不把打包、传输或事后汇总计作新模型实验。

## 真实新工作与边界

完整 [RESULT.json](RESULT.json) 记录新进入和完成的 batch NFE 各 384、sample NFE 3072、Linear MAC 210788941824。24 条路径各控制原来的 8 张图，每条均为 16 batch NFE。模型实际接受 144 个积分步、192 次新场计算；分类器自由引导各计算条件与无条件分支，合计 384 次 decoder forward，其中 u=1 的模型调用为 24 次。四个预算不足或重复消费边界均拒绝且产生 0 次新调用。

原始 stdout 记录最终墙钟 45.693218999076635 秒、CPU 42.108812792 秒；RESULT 在发布前记录墙钟 45.644551801960915 秒、CPU 42.060137356000006 秒、峰值 RSS 704249856 字节。这些时间观测的结束点不同，不混写。实际来源绑定检查到 aggregate cgroup MemoryMax 4294967296 字节、CPU quota 100000/100000 和 nice 15；CPU affinity 仍是 0–47，不能称为单核绑核。外层期限 660 秒、科学期限 600 秒。

本轮沿用原来的 CPU float32 路线、同一模型和冻结条件/初噪声，模型权重与生成 RNG 状态均未改变；没有训练、CLIP/encoder forward、新噪声或媒体解码。历史 natural36 的 792、prefix 的 600、FINISH 的 72 batch NFE 仅被引用，没有重跑，也没有重新扣作本轮成本。Linear MAC 排除了非 Linear 算子、编码器、媒体解码和服务开销。

## 同成本比较

以下值直接汇总原结果，每行是同一组 8 个内容、3 个种子和 mean/sampled 两种后验的 6 个重复条件；不是 48 个独立内容样本。MSE 越低、余弦越高分别是两个质量方向。

| 条件 | 方法 | 每条 NFE | 平均标准化 MSE | 平均原空间目标余弦 |
| --- | --- | ---: | ---: | ---: |
| matched | prefix7 + FINISH | 16 | 1.499548559 | 0.836451931 |
| matched | uniform Euler8 | 16 | 1.062146832 | 0.884593768 |
| matched | uniform Heun4 | 16 | 0.883686122 | 0.882502056 |
| cyclic shift | prefix7 + FINISH | 16 | 3.566376380 | 0.492483038 |
| cyclic shift | uniform Euler8 | 16 | 3.327994410 | 0.501676505 |
| cyclic shift | uniform Heun4 | 16 | 2.902243529 | 0.516451049 |

Euler8 和 Heun4 相对同成本 prefix7 + FINISH，在全部 12 个重复条件上都降低 MSE、提高目标余弦。固定一次大末步的 FINISH 不是优良的默认数值基线；均匀分配时间步后，同成本质量明显改变。

Heun4 相对 Euler8，在全部 12 个条件上降低 MSE。但在 matched 的全部 6 个条件上，Heun4 的余弦都略低，均值差约 -0.002091711；在 cyclic shift 的全部 6 个条件上，余弦均更高。因而这些结果没有给出两个指标上统一的最优方法，需要先规定效用中的质量项与风险权重，再判断 portfolio choice。

匹配条件下上述方法的八候选 recall@1 均为 1；错配条件下均为 0，错配输入对应候选的平均排名始终为 1。Heun4 改善错配条件的 MSE 和余弦，仍未恢复正确语义条件。新方法的输出范数也不同，因此不能将 MSE 改善自动解释为语义对齐问题解决。逐条件数值与范数见 [DESCRIPTIVE_GROUPS.json](DESCRIPTIVE_GROUPS.json)。

原 uniform Euler7 使用 14 NFE、uniform Euler25 使用 50 NFE，仅是未重跑的诊断参考。matched 下其 MSE 分别为 1.068381409、0.990548720。Euler8 相对 Euler7 的改善较小；Heun4 虽在本组 matched MSE 上低于 Euler25，不能由此证明收敛阶、全局最优或新内容泛化。试验是在看到原 8 图结果后设计的探索轮；种子与后验重复不能替代独立内容验证。

## 原件和核验边界

[ORIGINAL_RESULTS.zip](../ORIGINAL_RESULTS.zip) 保留全部 14 个原始成员：来源绑定、6 个冻结源文件以及 7 个结果文件，包括完整数组、trajectory、执行 ledger 和模型绑定。未删字段、未改变 ZIP 字节以适配仓库质量门槛。

- ZIP：10244627 字节；SHA256 `acd5fabdc69c119d8969a692636c8d0e8c3424294c5c9e90a1b6eb65a1564045`。
- 实际 Git blob：`bfe442b24ff9c9acc69a1e1ee9d12f6b697c3428`，与远端打包计算的 Git blob 完全相同。
- SOURCE_BINDING：3027 字节；SHA256 `28327b553675a42bcd89d474c799eaf0534b338966e1df538a2ae9a00285b3b2`。
- RESULT：360155 字节；SHA256 `279c78e1fd0d35df799cc3d2b36828350834e96b04018eedfd280aae1791be38`。

打包程序只使用标准库，复核原 artifact manifest、ZIP CRC、每个成员与源文件字节相等，并重读确认源文件没有变化；没有导入科学模块。下载使用 157 个版本锁定分块，完整连续覆盖原包。初轮间歇 SSH 255 仅影响只读传输，余下 10 块通过一次固定 offset 的有界读取取回。原生响应完整保存，不经过 JavaScript 数字重序列化；大整数指纹保留原字面值。functions 环境没有重新计算完整 SHA256，最终独立读者须从 Git 取回原字节并复核；本传输记录没有冒称独立 reader 已运行。

精确 dispatch、exit、stdout/stderr、pack 源和请求、每次原生传输响应见相邻 execution_v1。根代理负责用明确路径登记原包的 500 KiB 例外；未更改全局大小门槛。

## 下一步含义

本轮关闭的是同实际计算成本下数值积分方法的可执行与证据缺口。输出仍为特征向量，没有证明全模态媒体生成、NDU 学习、动态策略训练或 HIA 与真实生成器的端到端绑定。后续优先进行独立内容验证和合法现有资产的只读审计，确定真正的文本、音频和图像解码依赖，再冻结跨模态协议；不能把 CLIP 文本特征当作 MUNI 的 Gemma 文本特征。

## 根代理独立复核补记

2026-12-18 11:44:32–11:44:40 UTC，预先冻结的独立 reader 6ab34ced 实际执行一次并通过 1759/1759 项检查。全部接受状态与终点字节完全一致，最大指标/诊断绝对差 7.105427357601002e-15；没有模型前向或生产端模块导入。完整记录见 [独立 RESULT](../independent_review/results_v1/RESULT.json) 和 [外层退出记录](../independent_review/execution_v1/END.json)。根代理另从 Git 取回完整原包，重新计算 SHA256、Git blob、ZIP CRC 与全部 14 个成员哈希；见 [输入字节核验](../independent_review/INPUT_MATERIALIZATION.json)。原传输记录保留其形成时的状态，不重写历史。
