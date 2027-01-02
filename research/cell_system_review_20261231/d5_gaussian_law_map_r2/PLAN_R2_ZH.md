# D5→Gaussian R2 冻结资格计划

## 目标与接口

核原完整五步 law，构造新全字节模型，建立连续积分→精确有限网格→源级 RNE 的条件界。无新观察、拟合、过滤、HIA/native、owner 或运行 worker 修改。

model_recipe.build_model(base_bytes, lambda_q24_word) 返回1712B与完整descriptor。基底必须全SHA相同；word必须exact int，范围[4194304,12582912]。仅tag和h权重可变。verify_model完整重建、逐字节及递归exact-type/value的完整descriptor相等。没有接受旧frame的迁移接口。

law_projection使用两个原规则的有理数区间。精确有限网格law用真正补数；原stored RN补数在源级RNE层计入。qualify_mapping先核全部源和输入，再从指定路径加载两个新模块；原oracle/packer/Core/证明只读，不导入。

## 固定输入和输出

inputs/共八件：原model、两个完整规则、SUPPORT、原path oracle、原packer、原Core、原正值证明。SOURCE_INDEX_R0.json给来源/长度/SHA。

source/三文件、计划和理论全部由协议pin。输出仅新建attempt_r0，必须先前不存在。保存7模型+7descriptor、完整RESULT/CLOSED，失败保留FAILURE；逐文件fsync、读回、最终源/时间/字节复检。CLOSED不能替代outer0。

## 固定面板

Q=2²⁴，七word为4194304、4194305、8388607、8388608、8388609、12582911、12582912。它们是数值fixture，非原门实际采用参数；不读取96拟合结果来选择word。

| 检查 | 固定数量 |
|---|---:|
| 原规则行/节点和权重字/补数字 | 66/132/66 |
| 全λ权重端点 | 66 |
| 模型/新h权重RNE | 7/231 |
| 原D5词/分量概率/隐路径 | 32/64/1024 |
| 高位到低位历史前缀 | 63 |
| T5证据、latent+、p、h、ph | 1120 |
| 前缀证据/因果观察边 | 441/434 |
| 全λ、t0..64解析包络 | 65 |
| 各模型T5包络 | 7 |
| 域/绑定/次数/历史拒绝 | 42 |
| F64同分取偶 | 4 |
| 另列源RNE阈值不等式 | 195 |
| 过滤/native/拟合/新观察 | 全0 |

新增三例拒绝布尔字段用1/0、整数word用float。拒绝组成：10λ、4基底、14payload分区、7descriptor、3degree、4history。独立积分用正项binomial-tail；新节点T5 law用精确dyadic和完整W，经两个一维积分表与隐路径计数结合。舍入另用CPython Fraction→float独立对照，不复用候选整数商循环。

## 执行预算

拟沿当前已停止旧任务的官方 HeptaRuntime Colab allocation 做一次独立数学资格，不重放任何 UNKNOWN。实际 Python/stdlib/平台与原资源身份在独立环境 probe 后冻结，取得前不执行候选。本地 CPython3.12.16 仅用于写源和 AST。

worker以-I -S -B启动；CPU60/65秒，墙钟90秒，AS512MiB。outer120秒；日志合计2MiB、输出总16MiB、单件8MiB。原qhex≤32768bit，中间Fraction≤131072bit，外向dyadic128bit。

worker无subprocess/网络/owner。外围仅启动一个已冻结Python子进程；不把它宣称为任意fork后代隔离。失败不自动扩预算或重跑。源文档本身不授权执行；依据原任务授权及主审最终封套。

## 范围与后续接线

验收需outer0+child0+无FAILURE+完整RESULT/CLOSED+全计数、输入前后和最终资源门。当前只有作者写入/AST，候选执行0，没有预写PASS。

通过也只证明数学/字节及条件解析界，不继承旧native/worker资格，不证明业务权限、迁移或收益。正式selection bundle还须单独绑定真实fit/gate/dataset-current证据、精确a/c/b及原 selection.shrink_word；alternate_word 仅为候选，不能替代原门选中的收缩参数。完整1712B SHA、opaque tag、basis-rule、recipe/profile、原决策证据identity必须分列；owner只能依其真实授权合同采用，不能只核opaque32B。
