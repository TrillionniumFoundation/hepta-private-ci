# 精确整数中点组件：固定有限资格

状态：SOURCE ONLY，尚未 import 或执行组件/资格。旧 helper、99 候选及三个 c_accept=0 不变。本资格只检新 P*→整数 cell 表，不证明旧 P / 旧 q 或实际 selected 路径已兼容。
P* 是原 binary64 概率作为精确有理数后的归一化；本组件不重算 logits、加 floor 或恢复上游下溢。select_cell 只接收同一 compiler 未修改的返回表，不测试任意不可信缓存表。

## 1．固定输入

Q=(1,2,4,8,16,256,2^52)。17 个向量按下表顺序；源码用明确 binary64 hex 构造 thirds/tenths、极小数及 complement，保存每个实际 input_hex。minsub=2^-1074。

| 名称 | 向量 |
|---|---|
| unit | (1.0) |
| leading_zero | (0.0,1.0) |
| trailing_zero | (1.0,0.0) |
| halves | (0.5,0.5) |
| float_thirds | 三个 binary64 1/3（hex 0x1.5555555555555p-2） |
| float_tenths | 十个 binary64 0.1（hex 0x1.999999999999ap-4） |
| tiny_last / tiny_first | (1,2^-80) / (2^-80,1) |
| subnormal_last / subnormal_first | (1,minsub) / (minsub,1) |
| internal_zeros | (0,.25,0,.75) |
| tiny_middle | (.5,2^-80,.5) |
| boundary_tie | (.125,.375,.5) |
| mass_low / mass_high | (.5,.5−2^-44) / (.5,.5+2^-44) |
| mixed_extremes | (2^-1022,minsub,1) |
| complement | (nextafter(1,0),2^-53) |

float 容器固定 tuple；tiny/subnormal/step 的 Fraction 值另作输入前提核验。没有抽样或按结果改向量。所有小 Q 的中点直接用 Fraction(2j+1,2Q) 比较，不先转float。
大 Q 对每个精确累积 P*，在整数区间[0,Q]以谓词 (2j+1)/(2Q)<F_i 二分得到计数；不能调用 compiler 的 ceil、整数权重累计或编译边界作为参照。

## 2．固定检查与记录

119 profiles；类别数合计329。每 profile 11项：schema/grid、独立 counts、sum Q、边界、input_hex与整数权重解码、精确输入总质量、零概率支持、positive-p-zero-q标记、float mass精确、CDF界及TV界。
CDF误差和TV由Fraction保存，阈值分别1/(2Q)、(K−1)/(2Q)；无浮点容差。正p而零cell是保留事实，不是失败或被删除的物理支持。
六个小 Q 全部 cell：17×(1+2+4+8+16+256)=4,879次选择。大 Q 从独立边界B对每个类别测试B−1、B，再加0、Q−1，重复请求保留，共2×47+2×17=128次。
大 Q 的−1或Q是明确的越界请求，实际期望ValueError('cell_range')，不clamp、不把不存在外侧算作正常选择；合法请求另由Fraction直接查首个严格大于中点的CDF。全部5,007 cell请求逐条记录。
指定编译拒绝17项：empty、11类、scalar容器、int p、bool p、NaN、Inf、负p、p>1、全0、总质量约.8/1.2、Q=0/3/2^53/bool/float。各预先固定ValueError代码，输入类型和float.hex完整保存。
专门cell拒绝4项用已编译的halves/Q=4表：−1、Q、True、0.0；不另编译新表。大Q自然出现的越界边界请求仍在cell组记录，不混入这4个指定类型/范围案例。
命名检查总数119×11+5,007+17+4=6,337。共136次compile调用（119接受、17预期拒绝）、5,011次selector调用（含边界域拒绝和4指定拒绝）。
大Q参考二分47次、最多2,491次谓词；直接查类最多50,070次Fraction比较。记录实际次数，重复端点不是额外独立随机样本。

## 3．来源、退出与费用

源码目录执行时严格为THEORY_ZH.md、exact_midpoint.py、qualify.py、PROTOCOL_ZH.md、SOURCE_BINDINGS.json及正式SOURCE_FREEZE.json。review/草案不能混入执行目录，迁移用普通文件独占复制。
入口-I -S -B、optimize=0；绑定选定Python普通文件及选定runtime文件，导入 exact_midpoint 前核五源/runtime/PLAN，末尾再次核；失败后能读的身份同样记录。选定runtime不是完整stdlib或恶意解释器证明。
H直接拥有一个进程；本代码不创建子进程，不虚构Popen/Owner/ECHILD。实际H终态、完整stdout/stderr和EOF另由root保存。publication字符串仅记录已发布身份，真正发布/readback是外部收据。
输出与源分离并create-only。成功产物：START.json、profiles.jsonl(119)、nodes.jsonl(329)、cells.jsonl(5007)、rejections.jsonl(21)、checks.jsonl(6337)、RESULT.json、MANIFEST.json；manifest排除自身。
首次非预期异常另存FAILED.json与部分记录，不改源/阈值自动重跑。参数解析/目录创建前失败只有调用者证据；不声称这些失败一定生成科学FAILED.json。
所有期望拒绝保留真实异常类型、代码和堆栈；整个资格stderr仅用于非预期失败。先记录actual/expected再断言，不筛去零支持、极小概率或负例。
记录实际wall/CPU、compiler/selector调用及独立参照比较数；编译器返回的accepted工作字段随profile原样保留，不冒称它覆盖拒绝路径或全部CPU操作。
main到RESULT计时含来源哈希、Fraction参照、组件和日志，排除解释器启动及最终RESULT/MANIFEST写出；不能当作生产推理benchmark。0 RNG、0模型、0 Torch、0训练、0网络。

## 4．不自动继承的结论

本轮只验证固定17向量和Q集合的新整数中点组件；没有运行旧99网格、生成器或端到端路径，也没有新的接受偏移。
后续真实接线仍须逐条件核绑定P*/原P/原q的区别、全部费用、LHS相关性、参数变更和实际路径行为；有限TV界不能替代缺支持时的梯度无偏性。
