# alpha 机器域桥接接口合同

状态 SOURCE_ONLY。此文件是下一版 capture / cover 的接口；不声称旧包已保存全部字段。原 evaluator、Profile、log门与费用未修改。根节点负责二次系数/cover；本包仅提供精确输入 cell 与目标联接合同。

## 1. 不可混用的状态

- GEOMETRY_ONLY：只完成两独立 RNE 与 exact-zero cell；相邻模块唯一可返回的成功状态。
- WAIT_BINDING：缺转换语义、算子确定性、完整输入/参数/源码身份；不转移代表点到cell。
- NUMERICALLY_ADMITTED_AT_REPRESENTATIVE：未来真实原调用完整通过；包含原数值门与最终setup，不等于严格值带。
- CELL_ADMISSION_CONDITIONAL：由前一事实及同输入确定性+完整cell key推得；只覆盖固定数值环境，不含未来资源可用。
- ALL_INVALID：须有全叶必要门失败的证明或一个已绑定exact cell的稳定数值拒绝；系统资源/Trace耗尽/表已消费的错误不能删除数学动作。
- UNKNOWN：其余全部；不得补零、改STOP、忽略剩余cell或标空可行域。

每个“已证明”字段须绑定其原始输入与来源，不能由接口调用者单设bool当真实观察。

## 2. 推荐完整输出记录

顶层 schema=hepta.alpha_machine_domain_bridge.v1，必须包括：

binding:
  source_public_blob + bytes/SHA256；
  当前 composite_training / composite_refinement / composite_costs / implicit核 identities；
  Python/torch/平台/线程/确定性设置，独立 Fraction->binary64 RNE 绑定；
  context split/ordinal/input身份，完整table节点身份，generation/fence与门参数身份；
  exact state、完整fixed_policy或本stage固定continuation绑定；
  profile_target，全部原binary64参数words及其exact lift；
  费用scope、参考setup或原支持计数setup规则、rate和clock。

control:
  x和1-x的精确 numerator/denominator；
  两个独立conversion输出hex words；
  两个舍入前exact-zero flags；
  geometry source pin、cell endpoints/open flags、representative；
  单state变动还是全策略共享x，子控制的完整绑定。

state_support:
  image/speech prefix，hard budget，ticks，active；
  原MASKS次序；各mask被保留或删除的真实原因；
  直接STOP与FixedMask/Fraction动作的类型，不能互相改名。

gate_and_law:
  gate feature身份、6logit words；
  latent weights 2 words、rates 2x2 words；
  按原先后顺序的raw words、raw.sum normalizer word；
  retained p words、actual log_p words、actual backup_p words；
  每次求和/softmax的固定维度与顺序；
  exact normalized target与实际sum不同的记录。
原 joint/composite_training.py 的 law_rows 已给 p、backup_p、masks、children、costs、payoffs、signed_density；它没有直接保存 weights、rates、raw、normalizer、log_p。若无这些实际原件，字段必须 MISSING，不能从理论反推称已观察。
新 capture 若以后实现，应只保留同次已计算值，不额外 gate/forward，不detach原计算链；必须独立版本和根审，当前冻结源不改。

payoff_and_backup:
  同次 child值 words/目标及策略身份；
  每mask完整确定/随机费用，Fraction费用及实际转换word；
  subtraction后joint_payoff words；
  同一次 rate word、profile；
  实际mean/variance/scale/RHS words若有原件；否则MISSING，不由外部有理计算回填；
  scalar输出word、原Trace记录、最终setup输入/输出、完整调用完成身份。
旧Trace只给迭代计数/机器残差，不是80次严格H包围，也不能据其标 H_inverse_interval_proof=true。

admission:
  gate6logits、p finite/positive、abs(log_p)<=32；
  backup_p/values/signed-density、原_inputs域、H bracket/residual；
  原table COMPLETE/fence/gate versions/Trace容量/setup/最终返回；
  每门 PENDING/PASS/FAIL/UNKNOWN 与观测来源；
  primary failure + 完成前缀 + 资源失败单列。
只有完整原调用通过才给deploy witness；裸log门成功不够。

strict_bridge:
  target必须为 REAL_COEFFICIENT_EXTENSION /
      NORMALIZED_BACKUP_WORD_LAW / OBSERVED_MACHINE_VALUE之一；
  每个输入法则的精确归一方式、同事件索引；
  epsilon_pre、epsilon_log、epsilon_sm，或直接精确TV来源；
  epsilon_Y、epsilon_P、delta*epsilon_r、epsilon_H、m和共同逆域；
  原参数family、费用已付次数、两端root/STOP/setup传播；
  strict bands与原机器值是否在带内作为独立事实；
  不需要的误差写 NOT_NEEDED_WITH_REASON，缺失写 UNKNOWN，不填0。

cover_link:
  根侧leaf id、完整interval及开闭端点；
  numeric domain依赖的child box/固定W；
  lower witness的整条可拼接策略和原admission；
  upper的数学来源、target与跨目标误差；
  UNKNOWN leaf保留，预算耗尽不得宣称原域为空或最优已达。

所有 binary64 words 与超过2^53的整数以hex/十进制字符串保存；有理数用已约分 numerator/denominator 字符串。不以JSON decimal近似值代替word身份。

## 3. 可用但尚未运行的参考入口

alpha_control_cells.control_cell(Fraction, fresh_dict)。
只生成 exact RNE geometry journal；两次word二分各<=62步、总<=124。
外部2048bits，工作4096bits；结果与trace完全在内存，不创建文件/进程/网络。无Torch、float()、log、softmax、risk、H或状态读取。
helper不是原生产入口；超出本helper资源门不能推断原生产动作非法。所有非空word类至少有一个2048位内代表，是覆盖数值类的依据。

GEOMETRY_SPEC.json预声明8个Fraction正常例、1个不可能word-pair、4个精确拒绝；不是原evaluator资格菜单，不必自动运行。它不验证Torch conversion/log/softmax，也不证明环境确定性。

若未来执行此几何规格，只需标准库、独立目录、CPU<=30秒/墙<=45秒/AS<=256MiB/单产物<=1MiB的单次有限入口即可；这只是建议资源，不是已分配或已执行。不得为了该算术源启动原模型。
原模型代表点capture另需完整既有科学合同；本文不新增或重放该调用授权。

## 4. 一条可直接接根侧cover的拒绝原则

log门只依赖固定gate/控制/pipeline，可以在同一cell转移；完整原H数值门依赖continuation。
若一个cell只在incumbent W失败，不能据此删掉优化后另一个W中的动作。上界可使用完整continuation盒的数学松弛，部署lower必须真实整体通过。
对无uniform舍入桥的粗叶，不把实数驻点完备性扩成机器合法域完备性。保留全域upper、合法lower、UNKNOWN及其未决gap。
