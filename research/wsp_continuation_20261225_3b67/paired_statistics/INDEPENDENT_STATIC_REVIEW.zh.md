# 配对统计组件：独立只读静审

审查者：/root/methodology。只读源码与协议；没有执行目标模块、Fraction fixture、模型、PMF 或统计资格。

绑定文件：pair_gate.py，18657 B，SHA-256 91dd55be25e9470f9dc1f102ba4d4cb49edbb78b2bd39db0c6eb45fc98ef78e3；qualify_synthetic.py，21185 B，SHA-256 5f4098e32fc9e18b3e34bc67afc80652a42f7745f7265ac3db7285489a1ce089；SYNTHETIC_PROTOCOL.json，4751 B，SHA-256 05331cb2f16ee60dc3432502c82aea4a814308c5a7b4192873543726a14dd3ce。

结论：本次所读实现未发现阻断。pooled 两半使用相同 pooled grid 与固定候选 eta，先向外区间平均，再单次 MomentBounds.update。其平方针对真实 pair 观测，包含交叉项；没有平均两组独立平方。五比较、两 law、三个 cohort 覆盖15150坐标。LOG_UPPER=14 由正项指数下界验证，confidence alpha 与CVaR尾质量分开。D-A 使用通用source alphabet，并逐atom检查覆盖；未将某个旧策略的实际atom集合当作所有策略支持。

独立 sorted-tail Fraction oracle 对等号采用零hinge，与目标一致。Q32端点由float精确ratio重构；15150个整数sum/square高低字、scalar与30行报告逐项独立重算。root_upper是80位向外界。8×15150=121200项函数和平方包围、10个guard、27项实际运行输入before/after与冻结协议相符。

范围：8对确定fixture仅检验算术实现，不能提供IID或population结论；原512流与D/A工件缺失仍保留。原pair组件本身不绑定pair_id与record.index，新的资格入口已用16份原字descriptor绑定pair/cohort/index/name，真实抽样独立性仍需另一个外部provenance门。27项after只涵盖运行实际输入，不表示协议列出的proof/diff/build_fixture等全部文档均在运行中重读。当前文案明确非模型调用、非原512重放、非生产adopt。

该结论不是实际运行回执，也没有替代root的执行授权和可信终态核验。
