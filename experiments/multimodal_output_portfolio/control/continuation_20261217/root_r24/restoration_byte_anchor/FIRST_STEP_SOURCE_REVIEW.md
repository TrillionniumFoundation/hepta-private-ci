# R1 首训练槽：完整运输源与实际基线绑定独立 peer

结论：当前冻结首槽 REQUEST 555b4693008ea88c93635a268f5958cb346cc01e 未发现阻塞源码或接线缺陷。可由 ROOT 按此完整请求进行唯一正常派发。本审阅没有运行 Python、H、native 或模型，也不提前认定训练成功。

## 固定对象与实际起点

完整阅读 phase outer f9d86f78d5f070648dabe18edc6e0cae009050ad（56313 B）、packet builder decddbffd16e57ba86706fc699dcd9373f67830c（8473 B）、cfg 87f0b158cd82eb93cf44e0c1c87a36b7a9ec0a8a（355980 B）与科学请求 f77056bc4dc2d3ace359ac6a3b8ebb0e53816305（787 B）。执行 builder 的纯 JS 部分，完整450460 B REQUEST 和全部 cfg 逐字再现；额外40项固定身份检查均通过。凭据 df11b78022715f9a1d7fa3376341544916a46f8c。

唯一首槽为 adaptive_vertex / scale=1 / mean / step=0，prior_steps=[]，beta=0。CURRENT SHA730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2 保持原完整3308492字节。基线 cohort29b62005596a1adc57133e9f62109748e48f00bd、13631 B、SHA4e6d5a98eed75dfa763a9466da114783e6c280eb347b44864cd13f26297e009b 与刚完成的 baseline00 实际原件相同；actual_receipt_sha256 绑定 ROOT/peer 两方完全逐字相同的 f6369df72af75df37b546231dcde1adfcc1a4321。没有用声明替代此首基线的真实资格。

16 个完整输入合计8122763 B，仍小于8388608 B。原14个固定输入、科学 caller f22c7825bd2e4e6753271b16e225f2340cc3f984、core9a480465de6b758b134d53975068468d779428ab、登记79571976de49bb5d90b82ecb5d411a772a52e9ca、bootstrap da0e2908d7eb169a90022e96bd016ae8df29fb3a 与实际后端身份保持原字节。fresh root 为 /home/qian-qi/HeptaRuntimeTasks/ndu-r1-train-v1-0-0-0-0。

## 运输与状态边界

入口先严格完整读取实际 baseline325747运输库，O_NOFOLLOW、普通文件、单link、owner/mode、长度/SHA与稳定前后stat均核对，再仅加载定义。既有capture/prepare/resource/postimages仍从原库执行；源码不复制或放宽其WNOWAIT/独占waiter、输出上限或资源逻辑。

实际-I -B、零额外caller参数、45/46 child CPU、1 GiB AS、4 MiB单文件、64 FD、CORE0、affinity0、nice15、单线程、60 wall，以及 H512MiB/100%CPU/120wall 均保持。outer仍90work/110publication。每个槽只有一次真实child入口；未完成reap时不将可变spool作为完整结果，缺原件/发布错误/异常均非成功，不自动重投或关闭UNKNOWN。

同arm历史只有ACCEPT会同时更新CURRENT路径和对应cohort路径；HOLD、球拒绝或已由ROOT明示闭合的原生失败保持前一完整theta/beta/cohort。历史receipt真实性仍由ROOT从全H原件外部验收，native parser与builder只检查固定结构、顺序与完整point identity，源码/报告没有冒称其自身认证了历史H。首槽空历史已经由实际baseline独立复核闭合；本peer不是未来未知历史的自动准入。

## 候选接纳与核算

outer对完整CURRENT和候选的827123个F32词分别用2^-149整数单位重算原球，半径平方1/64，不只抽验actor。完全保存候选后才实际评估；PROJECTED_F32_BALL_REJECT保留候选并明确无cohort/无actual模型评估，不把未评估候选称质量失败。

普通候选完整核查8 contexts、3 actor nodes、7叶、28媒体实例/每context、所有残差账本及已量化整数变化。正beta无变化也仍计真实head成本；copy与emit/decode分开。生产248模型方法加96顶点控制诊断=344；梯度仅proposal，216代理方法、24代理decode和8次backward单列。全3价格、每价3 law/96质量约束、Q32、公共历史别名与完整递归NDU/mean体均由原exact engine再计算；这份outer验证开销不混入训练方法计数。

接纳是请求价格的完整eligible、fine64请求目标区间下界减旧上界严格大于2^-32，且theta或beta实际改变。候选两个目标原件都保留，未要求辅助目标也增长，未以连续代理代替实际codec质量门。只有ACCEPT同时推进theta、beta；HOLD保存候选供已登记counterfamily比较，但下一训练槽仍使用旧accepted cohort。

counterfamily分支只读取已完整返回的相同候选theta/beta，切换allocation family后重新forward；没有隐藏梯度或状态接纳。其真实来源receipt亦由ROOT先认证，未由一个布尔字段自动生成。

## 声明范围

此次为首槽源码/封包门通过。其实际训练终态、所有原始候选/审计/日志、独立JS数学复验及后续R1全媒体cold仍待ROOT实际执行与接收。任何目标增长都不能自动证明整数媒体变化；文本继续原bytes，已知corruption-restoration锚不能外推为首次/缺失模态生成。未改原J1/J2/J3/J4研究定义或现有登记，没有新全局优化器或encoder训练声明。未增加固定15206分母的语义覆盖计数。
