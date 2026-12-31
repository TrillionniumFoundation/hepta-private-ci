# 固定半径逆域的独立静审

审阅对象为提交 f17766a17ef2c3a46fe53f0c36855036c17fef94 的 PROTOCOL_ZH.md 与 sharpen_domain.py。审阅者 theta_interface 全文只读；0 脚本导入、0 保存算术执行、0 ODE、0 金融调用、0 参数字段写入。本记录不表示新半径已通过实际资格。

## 数学链

固定 rho=1/5000，β=−c0−w−rho。由于固定理想 g∈[−1,1] 且内域 b_c=c+ε(g−g(L))，w=2ε=1/5，对整个漂移盒和整个空间半线均有 b_c≤−β。β>0 与原漂移盒准入在精确有理算术中检查。

沿用已审的参数导数界，J'=m v_cc−m_c v_c−2v m_cc，三项分别贡献 24、6、8，故 |J'|≤38Da²/β⁶。已存点 J 下端 gamma>0 给出全盒 J≥gamma−L_J rho。代码明确只接收原正 J 分支，没有把同一正向公式用于负分支。

m 的全盒上下界由 |m_c|≤a/β² 得到；jfloor>0 与 m_l>0 后，C'=J/m³≥jfloor/m_u³=k。目标 C 下端取 C0_upper−k rho，上端取 C0_lower+k rho，分别扣除点值不确定性，是保证像内窗口。目标严格位于其内部即可保证唯一 c，端点本身不需要被断言严格在真实像内部。

rate 下端 1/(h+1.5m_l)、上端 1/(h+m_u) 确保对全部 c，s=(1/r−h)/m(c) 严格位于 (1,1.5)。固定公共率窗口 (9/25,12/25) 逐端点同时检验新旧域。新 C 窗口扩大不意味着整个二维目标域包含旧域；代码和协议均明确限制此说法。

## 源码与原件

原 R11 结果、原有限域结果和原域脚本均按完整 SHA256 绑定。原 derive 经 runpy 的非 main 名称载入；该固定脚本只定义/导入标准库，不进入其 CLI main，也不调用模型。随后 wire(old)==baseline["domain"] 精确核对全部原域字段。

仅有一个固定 rho，不含扫描、优化或备用半径。baseline_reconstruction_attempts 在重构前增加，baseline_reconstructions 仅在重构相等后增加；predeclared_box_attempts 在新盒运算前增加，predeclared_boxes_evaluated 仅在完整计算后增加。中途失败的计数与异常保留，最终 JSON 使用 fresh output 和完整 Fraction 文本；源与输入在执行前后再次核对。

## 结论与执行边界

未发现阻止该固定保存算术资格的数学或接线问题。实际资源限制须由外层执行器设置并读回：sharpen_domain.py 本身没有施加 affinity、RLIMIT_AS 或 RLIMIT_CPU。本静审不替代该资源收据，也不代替未来实际结果。R12 联合编辑仍绑定原小域及其原目标，不因本后续理论改动。
