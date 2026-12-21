# 完整 cell + media Phase I 单轮包

本包准备一个新的有限方向。当前受理锚点为 `5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22`，80/96、thetaF=null；总参数距离仍相对于原 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`。旧 R2 三点全拒绝、旧 UNKNOWN 与旧 F32 13 项失败不改判。

## 新链

24 个 legacy 提议行改为固定锚点 Hamilton 叶 mass 下的媒体导数。只 detach mass，媒体质量和 head→feedback→flow→后续 head 的链仍连接。连续/fine 提议保留连续路由导数。global joint NDU objective 原源码未改。

每轮保存48条完整16块原生F64 VJP，共317615232 B；四保护块仅在形成方向时置零。48个新基列重新产生全部2304质量收缩。另保存72×5×48=17280个完整raw-policy切向量词，包含状态与反馈改变；固定policy权重不能代替固定输出概率。K目前只有完整静态链审，没有新增独立机器数值验证。

唯一LP使用半步目标 .5Ac+t>=b+E、全部96原signed行、全部仿射cell行与L1帽。cleanup后逐行精确核验。零原gap弱行若方向增量为负，保留失败，不做虚假的radial repair。完整数值矩阵、RHS和small-entry mask均保存。

E明确是启发式：连续/fine消费完整旧288诊断；context2三legacy模态新增3个fixed-mass梯度与旧名义D的收缩，校正既有9个M0。其余21个非文字legacy E=0表示未估计，不表示误差为零。完整旧正负报告均绑定，不重算旧诊断或搜索。

## 实际验收不变

只生成原lambda=1、1/2、1/4。三checkpoint先冻结，再完整重建24棵真实codec树、公开分区、三分配律与288个原κ坐标。总原点范数、四保护块、文字等号、域/动作、原H/S filter和排序均不变。

所有代理flag与实际cell记录单列，不替代或短路原96质量门，也不增添隐藏科学拒绝门。真实跨cell而符合全部原门的点仍依原规则处理。PARTITION_UNCHANGED不代表Hamilton配额不变。正常退出、proxy t=0或更多κ通过数均不等于θF。

## 可执行闭包

INPUT绑定22源码及全部原/新数据；PROCESS及SCIENCE_REQUEST给唯一新direct-H身份；STAGE_PLAN与stage_only给完整create-only字节运输。EXECUTION_WORK_BUDGET列全部新增工作。SOURCE_CLOSURE给完整源码针与来源。

冷验源、INPUT与PROCESS模板已固定；真实新producer终态出现后仅绑定11项身份，完整冷重建全部3点，不预填成功。只有ROOT独立受理后才可能宣布共同θF。

原13组件DEL 9efafb35cee220e4b464b02e60c4010a309b6e77 保留。本作者0科学/模型/VJP/LP/codec/接收器/编译或AST执行、0H、0ref。所有新源码均normal Git create/fullfetch；ROOT唯一调度。
