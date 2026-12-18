# 新 8 封存策略独立评分：实际结果与解释

## 1. 已完成的有限验证

实际唯一 Phase B 于 2026-12-18 14:03:08.781–14:03:15.199 UTC 完成，exit 0、wall 6.422 秒、child CPU 4.830 秒、峰值 RSS 42116 KiB。9 个评分源、6 个冻结依赖、policy、protocol、ABI 和决定封存件在执行前后保持一致。0 次模型调用、0 次拟合、0 次自动重试。

固定733项全部通过：480个逐图指标对、60个整批质量、144个封存策略回报、48个经验CE和1项源/输入绑定。最大误差分别为 metric scaled 1.5089095614456832e-16、quality absolute 9.466819111493269e-17、policy return 1.1423161058180182e-16、empirical CE 1.7629403065363628e-16；全部小于预定2e-12。逐图metric采用原先注册的归一化误差，其余为绝对误差。

决定来自先发表的144项原件 c812aa29ed854385ef312c18a8a6ba2d3dc32e5c，以及随后发表的封存件1a7cc77d2b25965679b75810f8c0407815676674。评分源码dfbf1af441233f937dd6dd706bccaa520d7f68a7、旧8训练policy 95a5dde9715957e275ef58dea984a33b2132ec99 均未修改。标签在决定封存后才开放。

## 2. 实际策略仍然是常量 FINISH0

144/144项均在k0选择实际FINISH，near_ties=0。在全部48个CE cell中，policy与常量FINISH0完全相同；它们也分别等于三节点树动作的逐cohort hindsight，以及全部已测可行方法的逐cohort hindsight。这里先对每个cohort取最大真实路径回报，再跨该条件下的3个seed求经验CE。不是先对不同方法求CE再挑最大。

预算2只允许FINISH0；预算4允许FINISH0/1；预算16还允许FINISH7，以及单独作为root基线的uniform8 Euler与uniform4 Heun。后两者不属于被训练的三节点head动作。两种hindsight分别保留，不把五方法事后比较伪装成三节点head会执行的动作。

这些结果说明在这一个固定新8压力组、这些有限动作及预先冻结的费用/折扣偏好下，常量FINISH0已经达到已测事后基线。它没有证明学习head带来超过常量策略的增益，也没有证明自适应停止、在线owner执行、总体内容泛化或全局NDU最优。

## 3. 原始质量和带费用目标应一起阅读

以下q均为先在整批8内按固定alpha=1/2聚合，再对3个seed的批值取平均；它们没有扣计算费用或时间折扣。

| 条件 | FINISH0 | FINISH1 | FINISH7 | Euler8 | Heun4 |
|---|---:|---:|---:|---:|---:|
| mean_matched | 0.50962830 | 0.50774585 | 0.64515785 | 0.67739964 | 0.69936528 |
| sampled_matched | 0.50804252 | 0.50651640 | 0.64193733 | 0.67314977 | 0.69395246 |
| mean_cyclic_shift_1 | 0.39080015 | 0.38967684 | 0.47964857 | 0.47992218 | 0.49526775 |
| sampled_cyclic_shift_1 | 0.39076085 | 0.38987911 | 0.47905989 | 0.47934827 | 0.49428170 |

长路径的原始质量更高，并不保证其在已冻结的费用/折扣目标下更优。下表是预算16、eta0=0时真实路径回报的经验CE；其他三个风险值与全部48 cell见原始POLICY_EVALUATION。

| 条件 | FINISH0 | FINISH1 | FINISH7 | Euler8 | Heun4 |
|---|---:|---:|---:|---:|---:|
| mean_matched | 0.48037604 | 0.45063776 | 0.40337604 | 0.42617443 | 0.44170649 |
| mean_cyclic_shift_1 | 0.36658581 | 0.34236800 | 0.28634331 | 0.28653678 | 0.29738773 |
| sampled_matched | 0.47885749 | 0.44951035 | 0.40109879 | 0.42316932 | 0.43787904 |
| sampled_cyclic_shift_1 | 0.36654818 | 0.34255348 | 0.28592705 | 0.28613096 | 0.29669049 |

alpha、kappa=ln2/32、utility_rate=1/256和所有风险profile均在开放新质量前冻结。本结果不能用于事后改偏好以制造动态切换。各方法的MSE、余弦、检索指标和所有较差端点也完整保留；加权q较优不意味着每个单项指标都较优。

## 4. 数据单位与费用

这是同一个新8内容批次的12个cohort：3个seed×两种posterior×matched/循环错配两种context。144项是这些cohort再复用3个预算×4个风险配置，不能声称有144个独立新内容任务。3个seed的经验风险也不是总体风险的一致估计。

本轮真实采集已支付624 batch decoder NFE、4992 sample NFE、342532030464 linear MAC，另有CLIP和encoder各1 batch。评分只读取保存的反事实端点。每项已选路径的2 batch NFE是逻辑反事实路径费用，不是采集成本退款；不能把复用同一端点的144项乘2当成新增真实模型执行，也不能从624中扣除未选方法后报告已获得线上节省。

## 5. 完整证据和阅读方式

SCORE_RESULT SHA256：d799597f96e0cd22a90fcfbad0f4b38f26ab8e29a8264926af004c9700de6610。

完整733行AUDIT_CASES原始249634字节，SHA256 adf1ac5591edf16beb41229af67f46013dcd9c82d11d4eb241b1fe8eaa271845。Git交付的AUDIT_CASES.jsonl.gz只是mtime=0、level9的无损运输；解压逐字节一致，没有抽样或截断。BATCH_METRICS和POLICY_EVALUATION同样完整无损压缩。COMPRESSION_RECEIPT列出每件原始与压缩SHA，PUBLICATION_MANIFEST列出全部不可变Git对象和原始进程收据；METRICS.npz完整交付。

例如Python可用gzip.decompress(Path('AUDIT_CASES.jsonl.gz').read_bytes())取得原始733行，再按原SHA核对。原评分输出与原artifact-manifest未改写。一次归档读取仅遇工具输出token截断，扩大读回预算后取回原字节；没有因此重复科学评分。

下一轮方法研究仍需处理非退化的状态可识别性、条件law与训练误差、真正在线owner接口及更广的独立内容。预算势变换是另一项精确表示研究，不会反向改写本轮固定偏好与已完成结果。
