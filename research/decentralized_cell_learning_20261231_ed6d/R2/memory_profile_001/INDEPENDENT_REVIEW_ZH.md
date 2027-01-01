# Q12 profile001 独立静态审阅

输入为 hepta-private-ci blob 10095f9373579e4d5af438c15dd2835ee8c301c2；固定baseline 2448f2b538120938a0441955357dc4666dc6ae40。本次全文阅读新增preflight159行、四方法237行、THEORY/DESIGN、完整materializer及增量注册；补读固定FixedQ32、V3、mutation policy、HMCELL3 decoder。0执行、0编译、0修改。

## 结论

在声明的合成数值与来源一致性范围内，没有发现阻断性算法、边界或接线错误。这不是Rust已编译或四方法已通过，也不是live LedgerWriter、签名、evaluator、当前owner或线上采用资格。

## 固定源码对应

- 新preflight a980f3dd8c8af2d87e8a2d7424a3768c4f485c92，7125 B，SHA256 cb7df8b8e487f04de30fe9cd85cde7b1420b1cbd37e2c760ed18807242b3dde7。
- 新测试0f667aaaf7bf2a575d7c8dbecb103d4eb9756a56，13277 B，SHA256 50d31ecc7a3e7d4fa633e12fa086feb5c3e638ce54cf55fe81412b78c16580c0。
- 原FixedQ32 3c2674dce405fd20f254f5f1816654aae99d7c13：每次i128积/2^32向零截断并独立i64检查，原div也向零。
- 原V3 dd301003fe18a0ccc7df2e946193eb47d5f50879：e*m→*lr→*scale→clamp。原生成器允许NoChange并过滤不合格scale；新preflight只是更窄的、每scale非空且全部可写输入条件，没有改写原生成器。
- 原policy 36f1052b2618202890188e4b49d4ddd859a1b6d6：authorize先verify完整规则/非零window，再核artifact/window/layer/surface/bounds。preflight经此函数没有漏掉window header要求。clamp上界比原policy窄，允许到达格点拒绝。
- 原decoder c56f0e472acdc7568bbb7776a7c528cddbc29997：输入512、hidden1024、bits32上限；最多558112个参数<2^20。hidden用div_euclid的floor规则，与Q32 toward-zero确实不同。

## 数值审阅（手工推导，不是新执行）

v2充分条件a+b≥32、a+b+c≥64、a+b+c+d≥116使前两次无截断，第三次结果含至少2^20因子。原文保留逐步i64范围、zero单列、clamp端点在格点或不触发、充分非必要边界，正确。

Q12步长t对应Q32 raw=t*2^20，两边精确约分得到层门40000Σt²≤N_l、全局160000Σt²≤N。i16起终点保证|t|≤65535；4096项限制下原未约分左侧<2^124、右侧<2^115，u128不会因本次约分被悄悄豁免。norm包括两矩阵全部bias行。

48 B模型独立算术核对：
- N_input=38802432，N_output=34870272，总73672704。
- offsets26、32、40、46对应四个普通/bias地址。
- half步骤(1,-1,2,-1)，full步骤(2,-2,4,-2)。
- 输入[2048,-1024]下hidden：原(2624,-544)、half(2623,-543)、full(2622,-543)。
- logits：原(11436032,-1146880)、half(11429826,-1147392)、full(11424644,-1152000)，与测试一致。
- full层平方和8/20，总28，两个门都满足。
- global负控每层步20：各层400*40000=16000000仍满足层门；全局800*160000=128000000超过73672704，准确命中global拒绝。
- layer负控步40：1600*40000=64000000超过input层38802432，准确命中layer拒绝。
- i16::MAX坐标加正步先在字范围拒绝；i64::MAX*i64::MAX第一次Q32乘法先溢出，后续learning-rate=0不能消除。

## 四方法的覆盖

1. 直接调用原FixedQ32检查负数toward-zero、div及非结合顺序。
2. preflight→原V3 generate/verify→原V2 propose/verify→每个完整Update materializer→实际decoder→exact inverse；核原source/profile不变及deny-all authority。候选ID来自原生成器，norm来自真实bytes。
3. half-grid案例确实保留原V3/Q32接受、V2验证及真实materializer的NonRepresentableDelta拒绝。non-grid clamp分支仅调用preflight并预期错误，没有再次生成原候选或调用materializer。报告需保留这一非阻断覆盖差异，不能把后两阶段同时记给clamp。
4. 分别命中layer/global/empty/i16字溢出/早期Q32乘法溢出，错误顺序与构造对应。

## 接线与未验证部分

source完整解码后，offset已核canonical地址、维数、十进制无前导零和去重。两层norm排序一致，layer索引在参数身份校验之后建立。模组parent/child可见性与pub re-export对应；无新增依赖或默认生产调用。增量只注册新模块和API，materializer计算主体保持原件。

未运行rustfmt、Clippy或just test，不能以静审推断编译通过。原materializer前件、positive002及UNKNOWN任务没有转记成本片结果。所有实际native资格仍须owner按冻结来源另行取得。
