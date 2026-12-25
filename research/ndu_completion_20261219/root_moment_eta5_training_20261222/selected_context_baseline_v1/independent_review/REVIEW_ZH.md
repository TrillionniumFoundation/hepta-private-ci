# Selected context baseline：两核、十例与薄入口独立静审

## 结论与范围

本轮限定原文审阅未发现确定执行或数学阻断。没有运行候选、测试、Torch、反向传播、训练或 H。
完整首末读取12件，共116422 B；逐件 blob、字节数和SHA见 READ_IDENTITIES.json。
这包含新包装器/测试、未改 selected_leaf/model、预算、入口/父入口/精确patch、绑定、freeze、manifest及总索引。
没有重读四个已复用运行库的整个正文或14个本机critical文件，也没有重审历史fit或整篇 CV_THEORY_ZH。
因此结论是这组新增接线的静态结论，不是新十例通过、完整安装准入或方差获益证据。

主要对象：selected_context_baseline.py b778681f2a473067db7d1d59bf22da03552f3ef1；
test_selected_context_baseline.py 4c3f546facbd56c5accdce6e4153316e8ab5bc0b；
run_tests.py 9c8922c324bd38920e133b1475825ed536cf77d0。
总索引6a7f96e1000f6a785e75fecb4b2052d2ffba41fe，源清单c9a9b6e30425ac7e30345e6a3edc12c653bd98b6。

## 包装器与梯度

包装器19–29行先核每context一个CPU F64普通Tensor、形状[B]、无requires_grad且有限落在[0,2]；
没有在内部构造或选择baseline。85–106行在原selected调用之前置门，外层work在调用前由测试保存。
被消费的 selected_leaf.py 为已修完整theta/alpha/beta形状及操作身份的4ed97942…，本次逐字相同。
不同源码或任意外换模型不在这一固定来源结论内。

44–82行逐路先计算mass/q，再构造centered_importance和五路均值概率质量；
最终 estimate = raw_estimated_moment + b * (1 - estimated_total_mass)。
在固定context、固定参数点、完整归一叶概率、各路proposal全支持，且b/q在本次抽样前固定的条件下，
该式的条件期望为完整moment。对theta求导保留mass与reward图，
proposal和b均不求导；修正项的期望梯度为 -b * sum_l grad p_l = 0。
这里的sum覆盖全部五路，不对每一路错误地假设总质量导数为零。
代码没有新增exp、full tree调用或优化器；没有log或“loss必须为正”门，负估计允许保留。
同一b须用于全部路由；数据来源、历史可预测性、无并发修改和抽样独立性是调用合同，
仅凭本API检查tensor类型不能证明这些外部事实。SOURCE_BINDINGS已明确这一范围。

零baseline仍完成并计量全部scalar计算，随后74–76行返回原raw对象的estimate/loss，
因而保留原值及AD图；不是把这些已发生的额外操作报为零。
F64归一化残差不等于数学上的精确sum p=1，测试只作固定容差对照，不宣称bitwise实数无偏。

## 十项独立预期

- C01 对独立相同初始化模型检查零b的值、loss和全部18梯度逐位相同。
- C02 用完整320叶的实际非均匀proposal逐叶重新加权centered_importance；
  加回一个b后，与独立全树objective的moment及18梯度对比。它没有直接使用本次抽样均值当期望。
  同时记录sum mass残差，固定rtol3e-10/atol3e-12，不把它当全参数域误差证明。
- C03 的内部构造明确允许loss=-1/2；另有一次已返操作、一次实际进入后抛错、
  一次预算预拒，attempted/returned=2/1且未进入超额回调。
- C04 两叶有理数反例分别核scalar和gradient，二者没有混成同一个例子：
  scalar原方差1/100000000，b=M后96059601/250000000000；
  gradient另例从0增到4。这直接反驳“取均值baseline必然更优”。
- C05 六个错误baseline在selected_started之前拒绝，不能以模拟前向充当物理费用。
- C06 重复同一word检查均值归约和32768/59744的费用；正文明确这不是独立采样的方差减半实验。
- C07 4-context与1+3按样本数加权，在同一参数点比较；中间无更新，不套用逐batch更新后的错误恒等式。
- C08 static/greedy/32767预算拒绝沿原公共shape固定core，预期零linear attempted。
- C09 临时封住full-tree接口仍可调用新API，前后比较model/RNG/baseline和原mean默认输出。
- C10 用同16组固定words配对比较raw/CV的全部18梯度，trace sample variance除15；
  只要求有限和非负，不以有利排序决定通过。统计行在抽样/反向/运算前分别登记，
  未返回项在finally保留，未记录的物理部分不补造为0。

C04的有理数预期可直接手算；C02的全树比较仍共享固定模型基本算子，
所以本报告把它称完整路径对照，而不是整个Torch/模型的独立形式证明。

## 工作量与有限费用

以下均为源码计划和手算预期，没有实际测量；与CASE预算及入口EXPECTED_WORK逐字段相同：

| 范围 | linear MAC | moment exp |
|---|---:|---:|
| 新CV预期完成24调用 | 3126592 | 465 |
| 单独原core对照 | 32768 | 5 |
| 四次全树reference，其中两次root | 2585728 | 640 |
| 合计 | 5745088 | 1110 |

计划新包装调用33次=24预期完成+9指定拒绝；selected_started27，其中3个原core预拒。
反向40次；CV scalar attempted/returned=2092/2092；
内部两个单元合计30/29，失败未返的一次仍记attempted。
16组两端梯度为463072个值，两个样本方差归约的计数各64*14471，共1852288。
这些是声明的linear/exp/选定scalar记账，未冒称所有ATen、比较、拷贝、反向MAC或硬件指令计数。
数值比较是否在原时限内实际完成，必须由Root未来H原件决定。

## 薄入口与保存

ENTRY_DELTA.patch相对固定shape runner 8cc75437…，4hunk、+49/−35，
本轮已用字面差分正向及反向逐字重构；没有执行Python解析/AST。
改动是10名、三本地模块、work聚合和路径/freeze字段；原14critical门、
固定physical解释器、2/1线程、FE_TONEAREST、150工作/170收尾/180 H边界均保持。
完整9 payload+freeze的来源集合逐字段接清单，新同名模块从已校验字节装载。
finally仍尝试保存所有已登记work及首末来源/critical结果；
成功还需真实testsRun=10、无skip/expectedFailure/unexpectedSuccess和完整工作向量。

原12及shape8实际成功只保留其历史范围，新包装和新十例没有继承actual pass。
本轮没有发现要求改动冻结候选的确定问题。
