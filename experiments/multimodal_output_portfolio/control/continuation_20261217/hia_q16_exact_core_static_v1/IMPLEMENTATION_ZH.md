# Q16 精确核：Core 实现和独立有限验收

## 1. 本次实际完成了什么

本目录新增一个 primitive Core JSON、一个只构造 JSON 的 stdlib 生成器，以及两份尚未执行的独立 Fraction 参考/接收源码。ROOT 是 oracle、H、Core/native 和接收器的唯一 launcher。

得到明确授权后，只运行过一次 build_core.py 进行元数据构造：工具 chunk 837bc2，正常 exit 0。生成的 metadata_one/CORE.json 为100655字节，SHA256 bb265d3b7e4cf70a552f527059ca84949a60627ed2a061552052f2dfe4b59a0c；1个函数、3个块、284条指令、290个SSA定义、16个展开步骤。没有解释、编译或执行生成的 Core，也没有运行 Fraction 参考/接收器。生成器的 Python 循环只展开 JSON，不是 Core 的运行时循环。

当前原生 admission、encoding、正常运行和实际返回值均仍待 ROOT 执行。不能将 CORE_BUILD.json 中的符号名称/边检查称为 HIA verifier 通过。

## 2. 精确语义与固定输入域

函数 ndu_q16_exact(p:u32,a:u32,b:u32)->u32，effects=["trap"]。只有0≤p,a,b≤Q=65536进入算法。真实概率为p/Q、1−p/Q，payoff为a/Q、b/Q；固定alpha=1/4与F(u)=9u/8+u³/32。返回值是已证明算法的整数k，期望数学性质为：

- F(U)=E[X]−Var(X)/4；
- k=floor(Q U)，所以0≤U−k/Q<1/Q；
- 固定p时，k对a、b分别非减。

完整数学证明及旧反例保持在 hia_q16_exact_compare_static_review_v1/THEORY_ZH.md 与 OLD_SEPARATE_ROUNDING_COUNTEREXAMPLE_ZH.md，不在本目录改写历史证明。此处eta=1/32，并非原implicit profile的1/64；也不是一个F_h时间细分族。该编码误差不包括把任意实值输入量化为p,a,b的误差。

## 3. live 语法的具体落实

根据 hia_live_contracts_v1 中已保存的 primitive语言、backend、target、validation及workload合同：

- schema准确为hepta.hia.program.v1；比较指令是compare.le/lt/ge/eq。
- entry参数名、顺序和类型与函数签名完全一致。入口只做u32常数、三次≤Q比较和bool.and，然后真正branch到body或invalid。
- invalid块直接trap(code="bounds")。不能用eager select替代guard分支。
- 跨块只通过显式参数传递。body_p/body_a/body_b是不同的SSA名字，在任何乘法或Q−p之前checked cast为u64。
- body常数、商、余数、所有算术及k均为u64；最终结果checked cast为u32。
- max/min先select再减。对t−n的余数处理先计算e=max(t,n)−min(t,n)，再select(e,D−e)，所以即使两个候选都已求值也不会出现负的无符号减法。
- 16个bit从15到0完全展开，无Core loop、call、外部调用、浮点、buffer或新依赖。
- 未添加exports；原v1规则公开唯一的标量签名函数。也没有自造verify API或H请求。

固定常数包括4Q²=17179869184、D=2^50=1125899906842624、D_U=2^37=137438953472、36Q²=154618822656及D/D_U=8192。运行时不形成Q^4=2^64，也不做巨大交叉乘积。

Core的raw文件SHA不等于已观察到的canonical native subject身份。HIA会按自己的规则规范化键和分隔符；ROOT须保存实际返回的canonical subject、artifact及编码身份，不能用本地raw SHA冒充其receipt。

## 4. 独立参考源码 fraction_reference.py

此源码尚未运行。ROOT正常执行后只生成原14个有效案例的expected workload，不生成额外科学案例或guard的U。

计算顺序与Core分开：

1. 使用Fraction形成两点概率与payoff。
2. 用中心方差sum p_i(x_i−mean)²重建CE。
3. 直接计算有理F(k/Q)，在[0,Q]内做固定16次二分比较。
4. 再核最终相邻网格夹逼，验证原菜单已有的解析fixture、交换对、正U而k=0的两例和1024→1025单调修复。
5. 写出严格遵循已读取live schema的EXPECTED_WORKLOAD.json：schema=hepta.hia.agent.workload.v1，14 cases，warmup_iterations=0，repetitions=1，expected.status="returned"，每例一个整数values。

它不使用Core的商余数比较，不导入、解释或调用Core，也不把expected值记成native观察。正常菜单为14案例、224次二分比较、309次有理多项式求值；源码有独立计数核验。额外的多项式求值来自初末夹逼、保存的端点和一例精确根身份，不能只报224作为全部运算量。

每次源码只允许新建一个输出目录；已有目录不会覆盖。完整输出是ADMISSION、EXPECTED_WORKLOAD、ORACLE_CERTIFICATES、RESULT、MANIFEST。异常保留已完成前缀，并写FAILURE后非零退出。

## 5. 接收源码 receive_native.py 的独立性与界限

此源码尚未运行，不import producer、oracle、HIA或项目模块，也不求新的inverse。它从ROOT未来冻结的原始文件/JSON Pointer绑定中读取实际status和values：

- menu/Core raw文件须匹配已冻结SHA；
- 原14个案例的全部输入、顺序、function、warmup及repetition保持；
- 每个观察都指向完整保存原件的SHA和实际输出字段，不允许把expected字段当观察；
- 以独立的pairwise两点方差p(1−p)(A−B)²重建CE；
- 对实际返回的整数k，精确核F(k/Q)≤CE<F((k+1)/Q)；
- 同时核oracle expected、所有解析fixture及原件postimage；
- 原14例共28个多项式端点，再核一次已知精确根身份，共29次有理多项式求值，0次新inverse搜索。

RECEPTION_BINDINGS_TEMPLATE.json故意不可执行。实际原件产生后，ROOT必须完成以下语义审阅并冻结一个新bindings文件及SHA：

1. 将state置为FROZEN_ACTUAL_ROOT_BINDINGS，填入真实完整原件和SHA。
2. 把valid_cases中的status_pointer/values_pointer逐项绑定到原生执行的actual字段，不能指到workload.expected、producer自报参考值或后补合成结果。
3. 在authority_records中保留并核验实际正常receipt的原始字段，同时确认编译subject、实际artifact、执行workload与本包同一。脚本检查字段等值和原始字节，不能独立认证运行环境的权限或原件作者身份。
4. 若原API返回布局不含可直接绑定的JSON整数values，不得假装已有支持。应保留真实输出并由ROOT另行审一个明确的解码适配器；本脚本不猜返回格式。
5. 保留正常终态或失败前缀，不能仅靠bindings中的状态文字把未知作业变成正常执行。

这些原件绑定尚不存在，PROCESS.json不会预填一个成功native gate或可立即运行的receiver请求。

## 6. 单列的3个u32越域guard fixture

GUARD_FIXTURES.json和GUARD_WORKLOAD.json只包含：

- p=65537,a=0,b=0；
- p=0,a=4294967295,b=0；
- p=65536,a=0,b=65537。

它们不改变原14个理论案例，不运行Fraction oracle，也不定义非法输入的utility。根据live workload schema，期望只能写status="trapped"。Core的静态trap code为bounds，但若原生ABI仅报告abort/trapped，就不能宣称native观察区分了bounds与其他trap原因。

receiver允许guard_group为null，并明确记录NOT_OBSERVED。若提供guard_group，则必须全部3例及其固定输入和实际trap状态通过；不能只提供通过的一部分。ROOT选择执行guard时须单独保存原始workload与调用记录。

## 7. 预算、权限与不得扩大之处

oracle和receiver分别固定10 CPU秒软限、12秒硬限、20秒wall alarm、128 MiB地址空间、单文件1 MiB、输出总计2 MiB。均为stdlib单线程过程，无模型、GPU、训练、随机实验或重试搜索。具体一次性命令见PROCESS.json；native预算、调用数、baseline/candidate是否各运行一次仍由ROOT实际合同记录，不在这里猜成14次或17次。

live independent_native_refinement profile限制operations≤64。本核284条指令，因此不在该全域工具证明范围内。数学整数算法证明、有限native测试、Core admission、encoding_check以及全域lowering_refinement须分别报告。不得把部分小函数的资格或已通过的有限案例当成整个核的全域证明。

本目录不改变原32κ、24guard、原三个profile、已接收shared90/115实数下界、Torch index3结果或LP上界。两点CE不具有任意pair折叠结合律；本函数也不证明HIA自举、可微训练、连续时间收敛或全模态模型已经完成。
