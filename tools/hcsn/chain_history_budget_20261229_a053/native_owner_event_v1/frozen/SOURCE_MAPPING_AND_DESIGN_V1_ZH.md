# 原生事件与旧历史字段的来源映射

本文件是第二次执行器重建后的未执行设计稿，0新增观察器/训练/推理。来源四全文已Library固定，见 SOURCE_MANIFEST_V1.json。普通 Owner 为 ce74c9f0c8a7d09748f91271f39b8fe4f5457853；R2与clock为cd00163976b05174ff207b935dad3917942df479。

| 项目 | 普通 Owner/Stem | 旧 R2/V32 | 接口约束 |
|---|---|---|---|
| numeric32 | x0在exact-receipt模型为−1/0/+1；其他31坐标真实参与投影 | observe的x0只能−1/+1，terminal另外输入全零 | 普通零输入不是隐含terminal |
| cursor | 每个提交事件增加1 | 两个Cell各推进，另外有observations/closed | 不混用事件和观察计数 |
| physical_time | 累加elapsed；theta据此衰减 | 所有观察和terminal elapsed=1 | 新elapsed语义不能沿用旧资格 |
| boundary/ready | 一个core的完整(layers,width)状态 | fast和slow各自第0层前两通道差，合为4个primitive | 单Stem状态不能伪造两个Cell |
| memory | 四通道、15个速率的物理时间低通 | 原24维不直接用普通memory | 原生theta四维保持原义 |
| receipt | 最后非零x0及event cursor | last是最后观察；majority是所有观察和 | receipt没有观察总和 |
| hidden | 当次残差向量，未存State | 四primitive及20个三次单项式 | 不从State截取/补零转换 |
| features | width个hidden+4theta+receipt+unknown+1 | 24+unknown_bayes/clock_gate/majority/last=28 | 独立schema；本夹具为71维 |
| outputs | (28,width+7)，PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN各4分数 | (2,28)二分类 | 两个28不是同一维度含义 |
| gate/Bayes | 原Owner没有对应持久状态 | gate先forecast后observe；Bayes12假设及log状态 | 未来需要完整版本化producer/恢复协议 |

准确调用点是 `leased_stem_20261230/model.py::Stem.step` 返回第三项features，而 `owner.py::Owner.step` 丢弃该项。候选增加独立 NativeEventOwner.step_event 并直接保留同一次原调用返回；原Owner.step仍继承原方法，不修改原模型或runtime_id。新增side-table与原事件/状态同事务；旧事件缺记录拒绝，关闭/撤销拒绝，active head变化仍保留旧lease。后验/gate/历史28维没有加入这个入口。

本轮是原生事件生产接口的软件资格。只有新增NumPy夹具与四个显式控制事件，不把软件输入叫真实任务样本，不把来源摘要叫机器证明，不把正常cold reopen叫崩溃持久化，不把新增方法叫主分支普通Owner服务已部署。原HIA NPZ、旧2×28字段和原Owner源码均保留。
