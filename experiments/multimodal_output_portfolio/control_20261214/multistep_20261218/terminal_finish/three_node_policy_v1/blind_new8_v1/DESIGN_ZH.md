# 新8固定内容压力组：先封存决定，再独立评分

科学控制器保持c55224abd408692ab7335276710738d0c22290a4，实际旧8参数保持95a5dde9715957e275ef58dea984a33b2132ec99。生成器保持7581f7a786372f26543de45f2ebab39d6fad2f9b。本reader准备时只读源码、旧冻结时钟/模型元数据与新采集文件身份；没有读取新target、端点数值、质量或执行策略。旧144次全FINISH0的结果不会用于修改参数、费用或本轮规则。

## 1. 两个真实阶段

decision进程只接policy-only物理目录，读原始manifest、无标签index、context_c/initial_noise_z及当前被请求节点的state_x和完整绑定。它不读EVALUATION_ONLY文件、未来节点、采集velocity或完整RESULT。每个cohort依预算2/4/16与初始风险0/.125/1/2生成12项，合计144项；每一项立即append/flush/fsync，随后完整JSON与read日志再次持久化。用冻结replay和policy计算，全部已读取观察、源与参数在结尾复核SHA。

index仍含固定path_id/顺序，节点绑定含labels_sha256等身份元数据；精确保证是这些身份、标签与绑定字段不进入policy的特征或决策ABI。策略只得到当前x、context、初始noise、node、整数remaining、eta和固定系数。SHA属于来源核对。已付master0/2/14与最大cap16是观察合同；每次策略自身的remaining为当前所评预算减已选路径成本。snapshot_revision不是owner revision，观察不能重新授权消费预算。

根发布所有144项与RESULT、INPUT_READS后，另生成DECISION_SEAL，指向真实source/decision commit并绑定全部文件SHA。score进程必须验证该seal、原policy、输入binding、144项JSON/JSONL完全相同以及完整无评分read allowlist，才可打开full目录的EVALUATION_ONLY_*。run_phase不会自动从decision进入score。seal的发布与来源真实性依赖根工作流及调用方冻结SHA；它不是对抗性权限系统。

## 2. NDU、物理预算和质量

仍使用整批8为单个决策单位。k0到k1付2 NFE，k1到k7付12 NFE，真实FINISH另付2；终点路径成本分别2、4、16。计算时钟D(c)=exp(-ln(2)c/32)，费用r(c)=-(1-D(c))/(256*(ln(2)/32))，质量在FINISH完成后支付：R=r(c)+D(c)q。effective eta始终乘实际所选增量D，物理remaining只作整数扣减。

质量使用原保存统计而非新8重新归一化。每图计算标准化MSE及重建raw feature与原CLIP feature的cosine，q=mean_i[0.5/(1+MSE_i)+(1+clip(cos_i))/4]。八图先求q，再对三个整批seed回报取经验CE；不逐图取CE，不把风险网格当内容样本。零norm/未定义目标cosine触发保留的失败，不删除图或伪造质量。

full收集有60批端点：每12cohort的FINISH0/1/7、uniform8 Euler、uniform4 Heun。所有指标均保留，不按胜负选择报告。物理624 batch/4992 sample NFE是完整采集成本；选择路径的2/4/16是离线反事实费用，不退款、不代表本轮实测节省，也没有线上controller-owned执行。

## 3. 独立核对路线与固定门槛

原独立audit_metrics.py以math.fsum计算binary64指标；新metric_audit用70位Decimal把保存的float32位值当精确输入，独立重建raw feature、MSE、cosine、q。前者raw重建含binary64舍入，后者为实数定义的高精度数值代入；有限差按事前固定门槛比较，不声称全域舍入区间。

冻结direct_oracle.py独立核对当前观察统计、固定head分数、有效风险、整数mask及完整总费用回报；不导入训练目标或重新拟合。若实数分数顺序与实际浮点代表在2倍容差内不同，只记录near_tie并保留原动作，同时核真实已存分数比较与预算可行性；不能越过预算或改选更好端点。

| 核对单位 | 固定数量 |
|---|---:|
| 每图MSE/cosine对 |480|
| 完整批q |60|
| 已封存路径、风险、预算及全路径回报 |144|
| 分条件经验CE及全部可行常量/事后比较 |48|
| 源、观察、评分输入及seal未变 |1|
| 合计 |733|

MSE/cosine采用abs(float-Decimal)/(1+abs(Decimal))≤2e-12；q、分数、回报及CE采用绝对2e-12。此门槛与全部点在任何新质量访问前固定。normalization、alpha、cost、risk和系数均不调。全日志逐项fsync；失败、近并列、负面差值完整保留。

## 4. 常量基线、事后比较与解释范围

budget2只有FINISH0；budget4包含FINISH0/1；budget16包含FINISH0/1/7及Euler8/Heun4两种16NFE常量。树策略的事后最优只在自身可行三终点取max；另列全部已测五方法的事后max，不能把树外的积分器动作冒充训练过的continue。两种hindsight都不可部署，只提供已观察反事实的描述上界。

48单元分别是4个posterior/context条件×3预算×4风险；每单元的风险随机性单位是3个整批seed。8图是预先固定且与旧8内容字节分离的压力组，未作iid抽样；复用了旧noise与posterior epsilon。可报告此固定内容上的冻结策略表现，不能据此推出总体泛化、自然条件law辨识、真正多媒体语义质量、共享骨干训练或全局NDU最优。完整624采集账本和重建审计属于独立收集读者，本reader只核其固定身份、完整标志和费用摘要。

## 5. 执行合同与输入ABI

输入binding含encoder_root、generation_root（policy-only）、evaluation_encoder_root、evaluation_generation_root（只在score访问）、policy_path，以及两份原始manifest SHA。允许policy-only根包含整份原manifest而缺席未获准读取的evaluation文件；读取器不会遍历其余成员。full_generation尚未就绪时仍可完成decision，不能开始score。

固定本地Python3.12.16、NumPy2.3.5、BLAS1、每子进程1GiB。decision内部30秒、外部40秒、CPU30秒；score内部60秒、外部70秒、CPU45秒。每阶段仅一个create-only作业，独立CLAIM/START/DISPATCH/END/stdout/stderr；源与输入identity变化或失败均不自动重试。

DECISION_SEAL必需字段：schema=hepta.new8-decision-seal.v1，decision_source_commit、decision_artifact_commit、policy_freeze_commit、policy_sha256、protocol_sha256、input_binding_sha256、decision_directory、decisions_sha256、decisions_jsonl_sha256、decision_result_sha256、input_reads_sha256、complete_decisions=144、quality_was_opened_before_seal=false。四份被封存文件SHA均须匹配。根须实际发布其所声明commit，不能用未发布字符串替代冻结事实。
