# LS159 v2：固定调用影子价格进入真实 E6 Bellman 目标

旧研究已推导三预算影子价格并做旧世界occupancy/hinge实验。本轮新增的是：真实E6 frozen encoder、固定159残差空间及原信任球上，对新的IID世界运行固定调用影子价格菜单，严格比较无优化梯度代数拟合与同二次目标Adam，并以冻结后新评估判断能否生成满足原E6三预算的编辑。

v1独立训练域归因显示teacher本身calls3.695516已超E6的1.915260，direct又增至4.640506。本次只改teacher调用价格，暂不同时更改occupancy权重，以隔离这一原因。v1测试保留为已曝光记录，不用于设置v2参数。

## 数学合同

eta=1、原风险强度5、原调用价格.01。lambda固定菜单{0,1/64,1/16,1/4}覆盖二进制有理步长的不同数量级，不称最优dual。每次终止或继续动作统一成本c′=.01+lambda，续行目标为(E[V_lambda(child)]−U0)/A；当前c′在动作比较中抵消，未来调用惩罚仍保留于V_lambda。

终端F64 decoder、53维特征、159坐标、半径、ridge、checkpoint全部同v1，价格由候选标签绑定，不新增输入或控制权限。每world每price精确检查V_lambda(root)=original_support(PMF)−lambda*calls，并检查同固定terminal类的最优teacher calls随lambda非增（两个最优性不等式相加可证明）。

各价格共享Gram与精确LDL证明，RHS和constant逐价独立。Direct继承谱分解/共享球乘子及有理证书，每价无优化梯度；Adam每价4096步，完全同Gram/RHS/球，encoder不训练。lambda=0是完整控制。CPU计时需包含全部4价格及失败候选，不能只报告最终赢家。

## 新样本、选择和主比较

新32训练、16选择、64测试。独立nominal CTMC文件不进入fit云任务。候选、选择和实际运行环境seal后，test才生成新seed/world并加载independent law。test必须匹配fit记录的Python/NumPy/线程env及可观测BLAS pool。

每方法所有lambda×alpha∈{.25,.5,1}，在learned-law选择域按原mean/risk/calls三预算验收，以原pooled J选合格者；否则E6 fallback。另从lambda=0子菜单独立生成noprice_direct/noprice_adam。外评保留8个raw价格×方法臂、E6、zero159、四个selected，共14臂。

主比较selected_direct−noprice_direct；selected_direct−selected_adam、selected_adam−noprice_adam及相对E6为探索性次比较。多菜单搜索不等同最优dual或全局最优参数。终评仍原J=mean−pooled CVaR95(loss)/4−calls/100，lambda不能混入真实收益/成本/最终J。

预注册4,000次世界配对bootstrap（seed20261225045），每次混合完整PMF后重算CVaR；pointwise近似区间条件于冻结模型，不含训练随机性，不是同时优越推断。mean/calls另给Hoeffding界。没有生产自动采用。

## 云合同与资格

官方hepta-compute Colab私有CPU/60协议，优先qiqian。两个依赖阶段顺序执行，不能通过独立批量接口伪装并发：

1. fit输入sources.zip、PROTOCOL.json、MODEL.private.json.gz、REQUEST.json；产生新train/selection、候选和环境seal；输出results/ls159_fit_bundle.zip、results/ls159_fit_receipt.json。
2. evaluate在根任务回收并验证fit后，输入同一sources.zip、fit_bundle.zip、EVALUATION_LAW.private.json、新REQUEST.json；输出results/ls159_test_bundle.zip、results/ls159_test_receipt.json。

每阶段保留官方60wall、45/46CPU、1GiB AS、4MiB单文件、1–16输入/总8MiB限制。源包37,382B，入口4,118B，fit四输入总204,168B。预计fit/selection25–35CPU秒，test/统计25–35CPU秒，是基于v1的估计而非执行结果；若超限保留未完成，不放宽profile或把partial当完成。

本地两步解析fixture已通过：lambda0或1/64选择READ、calls2；lambda1/16或1/4选择STOP、calls1；root/targets全为精确有理数。无checkpoint、无模型forward、无抽样世界、无拟合，CPU0.00099196秒。17个源码AST检查通过，独立代理已审run/teacher/wrapper，无P0。冻结protocol sha为05d75aa367b064818903b433648d3bd192090d5c8bbe4578ca2f04c0e8b1a5f5；全部源码身份见其sources。此文件后续只补执行结果，科学源码不可静默修改。

固定fit request：wsp-e044-ls159-lambda-fit-v2-r1；test request：wsp-e044-ls159-lambda-test-v2-r1。根代理负责正式plan/execute/collect、完整输入/输出/资源/释放证明。未回收前不声称云成功。
