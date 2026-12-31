# main 增量审阅与真实编辑准备

审阅范围：`c6638a0f5c1438fca7316b7ab20d50e26e0f0961` 到 `0b827fdb5ea2a6873b87e044af68d26e912bcf76`。这是原固定全仓审计之后的第二批增量，不能以新的目录数替换原审计分母。

## 1. 完整差量与内容覆盖

GitHub compare 返回 11 个提交、69 个新增文件、8,180 行新增、零删除或原文件修改。全部文件在 `research/ndu_portfolio_continuation_20261229/` 内。与当前整合分支 84 个变更路径的交集为空，可以保留双方原始 Git blob 并形成双父提交。

逐路径元数据、11 个提交以及 8 份全文阅读对象的 Git blob 见 [MAIN_ADVANCE_MANIFEST.json](MAIN_ADVANCE_MANIFEST.json)。八份全文包括实际 HCSN 状态分析、组合更新 V2、尖锐矩界 V2、原架构审计、其 blocker 清单、效用锚定 V2、交付时序 V2 和结构化上下文恒等性。其余路径完成分类及身份记录，没有将它们全部算作全文复核。新材料自述的历史实验和静态结论没有被冒记为本轮新增实测。

## 2. 对本轮模型选择的影响

### 2.1 当前真实 checkpoint 的状态模型

新状态分析明确：实际 direct-stem 采用输入条件化的确定性 Erlang 仿射核。每个事件内固定通道 c,p,h 后，

\[
\dot a=1/2-(1/2+h)a,\qquad
\dot b=-3b/4+(3/4)(q+\kappa a),
\quad q=(3c+9p)/16,\quad\kappa=h/4.
\]

在 c,p,h 和初态都位于 [0,1] 的条件下，[0,1]^2 不变。同一外部驱动下，两初态的无穷范数距离至多乘 exp(-Delta/2)。这个结论不能直接推广到前层状态改变后层驱动的整个网络。

新稿还正确区分近零间隙的三次 Taylor 分支和精确积分。其实数截断方向及剩余项可控，IEEE 舍入仍需另计。原事件读出是确定性积分，不是实际随机脉冲采样。这与本轮 [MODELING.zh.md](MODELING.zh.md) 对完整 first-passage/reset 密度模型的区分一致。

真实末层编辑沿用这个原 checkpoint，不把它替换为本轮新的有限 CTMC，也不把其成绩当作新自由边界网络已经完成端到端训练。图像与语音的原输入、HCSN 内部时间、NDU 决策时间和 profile 均保持各自身份。

### 2.2 状态与输入信息

新增结构化上下文候选保留每事件 E_t，再注入零初始化的全局残差 C。实数算术下 C=0 可恢复原模型内容函数；旧 C-only 结构清零并不能恢复原 E_t。新结构增加计算与保留内存，因此函数恒等不推出含费用 NDU 恒等。

该来源明确尚未执行候选。当前末层实验也不引入该结构；固定 H 是从已经精确重放的 original_ndu 原模型取得。故后续质量差异可定位在最后 W、b，不能混入新的 encoder 或上下文结构效果。

### 2.3 固定目标和重新规划

组合更新 V2 的不等式

\[
\widehat V(\theta')-\widehat V(\theta)\ge G-\varepsilon
\]

要求同一个可行目录、同一完整费用/评分合同，以及旧计划的最优误差上界。真实目标还须减去新旧经验误差；本文没有得到这些未知量的数值界。单次末层的 F/U 提升因此只能报告在本轮固定 128 原子问题上，不能改称完整生成策略的净效用提升。

效用锚定 V2 进一步说明：改变 rho、beta 或 lambda 可改变分数，而不改变输出。当前 WSP 协议固定风险与评分 profile，仅拟合两个末层参数。这避免把偏好调整混入模型质量比较。

### 2.4 条件 law 与数据边界

尖锐矩界 V2 在已给定的 mean/second-moment 区间与支持约束相交后，给出准确的实数极值；独立 capture 的集中界仍需要相应独立性与固定选择条件。cell 条件 law 不能自动代表完整输入 x 条件 law。

交付时序 V2 指出，仅终端质量加折减费用会鼓励延后费用；这是固定目标的数学性质，并非模型生成更快。当前末层协议没有重新定价、修改时间槽或添加交付目标，报告计算耗时与内容收益分开列出。

## 3. 对真实实验和发布的具体决定

- 从已核验 CURRENT 恢复 original_ndu，保持全部 44 参数的父身份。只允许 speech decoder.2.weight 和 bias 进入候选编辑。
- 24 个实际 speech batch 已完成三 split 回放。validation/test 输出最大差为 0；三 split 原逐例 MSE 差为 0。固定特征导出 26 个纯数值数组，逐数组身份核对后供候选使用。
- 该阶段已有真实模型前向，不能继续沿用先前两个只读诊断的零前向统计；尚无参数拟合或修改的断言仅属于这一准备阶段。
- 末层拟合按独立冻结的 [WSP_SPEECH_EDIT_PROTOCOL.zh.md](WSP_SPEECH_EDIT_PROTOCOL.zh.md) 进行。原父工件保持只读；全部候选、失败、比较臂和简单基线均保留。
- 这批 main 材料以原始 blob 并入整合分支，不重写历史源码或其结论；必需 CI 与 Architecture 检查继续决定最终 main 合并。

原架构审计另报告 direct-stem program 与 upstream 摘要不一致，属于其固定提交上的静态演绎。当前真实数据路径已有单独冻结 loader，并已成功实际重放，不能把那个静态矛盾冒记为本次路径运行失败，也不能反向宣称已修复所有原工具入口。七类 cell 的语义能力、四模态共同条件律、生产 owner 与 HIA 全图仍保留明确边界。

## 4. 固定来源

以上八份全文来源均固定在 [main 提交 0b827fdb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b827fdb5ea2a6873b87e044af68d26e912bcf76/research/ndu_portfolio_continuation_20261229)，逐文件名称和 Git blob 由本页所链接的 manifest 给出。真实缓存的新证据见 [NDU_SPEECH_FEATURE_CACHE.zh.md](NDU_SPEECH_FEATURE_CACHE.zh.md)、[结果](NDU_SPEECH_FEATURE_CACHE_RESULT.json)与[导出结果](NDU_SPEECH_FEATURE_EXPORT_RESULT.json)。

