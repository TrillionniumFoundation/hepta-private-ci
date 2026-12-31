# 完整首层与读出联合编辑：严格比较结果

一次有界标准库计算已完成。两个真实父均排除了原物理预算内、完整首层任意矩阵与读出行联合变化在captured-feature-anchored连续实数模型中实现所选必要margin目标的可能；相同预算内的rank-two子族也被排除。

| 父 | 必需margin增量 | 联合向外上界 | 严格正gap |
|---|---:|---:|---:|
| configured_parent | 3.441580020656586 | 1.2984349919969669 | 2.1431450286596188 |
| latest_retained | 3.4288887612724306 | 1.2986108694574166 | 2.130277891815014 |

表格只作显示。最终判断采用PUBLIC_RESULT.json保存的有理分子/分母；两个gap分子都严格为正。

上界包括三项。configured的首层项1.2177368699210176、读出项0.07460943773720848、交叉项0.006088684338740937；latest依次为1.2179011955791965、0.07462016789319664、0.0060895059850235。完整768维父读出范数上界约0.41643757632937195/0.41649396740831435；并未把四行旧端口结论直接外推。

原预算向外半径R₁约0.04900116063072346/0.04900113762505498；R₃约0.002082187877931574/0.0020824698394790175。它们只包围原参考实数预算，不修改profile接受门。

## 方法与身份

源码和协议执行前冻结。原三个NPZ加terminal全字节SHA检查；两个父的feature/head/terminal binding一致，candidate、adapter、base、source、data、extractor、原admission receipt及norm_reference均保留绑定。

按冻结规则，每父精确扫描192对，选择最大required gap及首个字典序tie；总384对扫描、两个最终上界、两次最终整数比较。未读protection/development标签。所有范数及半径通过Fraction/isqrt向外包围，网格分母2⁴⁰，并核对平方及前一网格值。

L=113/100有自含证明及有限有理核验：Mills ODE多项式残差−720、Machin/交错级数π下界与e的正项级数，给出导数上界1879741/1663741<113/100。没有数值erf、SVD、优化器或先前Jacobian秩参与比较。

## 范围与成本

完整矩阵是rank-two家族的放松。严格正gap只排除原球内、要求所选必要margin通过的anchored连续目标。更大预算、其他port或目标、未经anchoring的理想后缀与FP32程序不在此自动排除范围；外推所需误差界见THEORY_AND_SCOPE_ZH.md。

实际CPU0.240425196s、wall0.25829991699720267s、RSS23,134,208B；外部supervisor wall0.30643322299874853s。资源门CPU30s、wall60s、AS512MiB、一线程/一核。source成本在terminal序列化前记录，不含外部归档。NumPy/Torch导入、模型加载、模型forward均0；未重跑98次encoder或Jacobian。

完整源码、协议、理论、预检查、stdout/stderr、进程状态和私有结果同OS调用归档：18,962B，SHA cc75116681ac3bfe912d8480d887c275830ff5f2d91ab0da6471c9709b61cb4c。结果SHA a0d31d7ec22ca9825252b8c7dd274cef78fef6f4503c42fcd8b4f6b372e582c1。两者已保全到V8与持久目录。
