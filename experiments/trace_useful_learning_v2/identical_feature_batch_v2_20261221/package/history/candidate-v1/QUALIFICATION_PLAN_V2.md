# 同feature批量V2：有界资格合同（源候选，未运行）

拟定唯一事件：online-identical-feature-batch-exact-qualification-d01ae8c518bc-v2。同一保存数据上的新算法资格，不是新训练样本、独立泛化试验或旧事件重命名。当前冻结V2核心与计划；driver、launcher、真实runtime与H请求另交root静审授权，本文件不允许自行执行。

## 输入与不变项

原223文件包保持原字：
/private/tmp/hepta-online-schur-qualification-results-d01ae8c518bc-v1/online-schur-qualification-v1/
PACKAGE_MANIFEST.json SHA d970a2a162d86164c659f0671a55deca2ad499e03dcb11c8662d63d9b04d0c19。
V1 kernel SHA24d0eda907ff0b02ffcbaa4f8dc6575a583077c30d3ea2e7b931a07620025164；原qualifier SHA43799bb40ed09d0d3ae1963e82a746d72c9d82fcf8661fb9632c046c403ad870。

只复用读取、精确比较、stage计量的明确白名单方法，禁止调用旧run重演171阶段。必须从冻结路径加载同一个online_schur_v1模块身份，避免两份类对象破坏type guard。

每Cell使用原FEATURES的X(2560,8)、Z(2560,15)、y(2560)，只拼接保存列，0新feature乘积/目标。X/y逐行对原COLLOCATION核同。Frame来自原INTEGER_MOMENTS，anchor来自原EMBEDDED226同一索引，零扩展60维核同。

固定Cell4/5/6/7；held行0/80/160/240/320/400/480/560，方向见证640。重新验证其原23维feature字节相同；不符即FAIL，不改选择。各Y/weight/key保留，不混Cell。输入与源码均前后复验。

## 固定比较矩阵

每Cell构造keep shard、held shard、base、full，初始化与moments构造单独计量，full对原矩/shared reference复验。从同一base分别做：V1八次single、V1 Woodbury、V2同feature批次。三者各对full逐字段精确核data/total、P/v/R/S/t/C、Problem/Frame与完整成员。full、V2各求四面，核原16面有理参数/损失/KKT和f64原字，预定选择3/3/2/3。四面成本另计。

仅Cell4增加三个控制域：

- 原分数权重(2/3,5/4,1/2,3/2,1,1,0,1)：重建full、single、V1 batch、V2全状态一致。用V1从V2结果逐条remove八成员回base，验证没有均值伪成员。full/V2两套完整FitResult相等。
- 原固定anchor、lambda=1：同原rows重新建对应Problem的shards/base/full，single/V1 batch/V2一致。base/full/single/V1 batch/V2的total-data逐项等于固定prior，只有一次。full/V2的完整FitResult相等。此控制不替换主lambda=0目标。
- 同八原行全部weight=0：V1 batch与V2全状态相等；V2数值字段等于base，但八成员保留。数值不变，不重复四面。

控制权重不代表生产来源授权；全部特征和目标原字不变。新函数严格拒绝不同原feature字节，调用者可以另行显式使用原V1 batch，但本接口不静默fallback，资格不以换算法掩盖拒绝。

## 固定拒绝与失效闭合

Cell4预定八个拒绝：list而非tuple、33成员、空tuple、非Observation元素、批内重复key、与base已有key重叠、两行feature不相同、Meter算术上限1。每次核输入base原身份不变，保留异常与完整Meter前缀。

错误feature只用原保存row1的完整原字、一个明确测试key与held0配对；先要求row1的feature确异，不符就FAIL，不换别的行。此拒绝fixture不进入成功拟合或数据成员，不生成新目标。算术上限1必须记录两次attempt、其中1次未执行，不能都称完成运算。

所有新输入是有界物化tuple，最多32成员/合并总数4096。正权总和每次预期4,087 attempts；全零权79；预算拒绝2。其余契约拒绝在算术前发生。任一真实计数不符即失败，不能运行后改预期。

完整覆盖预期：112 stage=104正常+8预期拒绝；21次全状态比较，每次1617个数值元素，加Problem/Frame/成员检查。四面12次，共48 exact与48 binary64面；4个原Cell全部完成。新V2共15次start、7次commit、6次rank update、1次零权numeric noop；检查64成员、保留56成员、7次共同feature缩放、56次目标缩放。新V2 attempts总24,603，含一次未执行的过限attempt。

V1参考路径预期：11 raw shards、12,920 row moments/scaled observations、11 full reductions、17 LDL（维数和278）、408 RHS、47正rank updates、7 downdates、2单行零权noop、6 Woodbury（47正权方向）、1零权batch、48 append、8 remove、7 batch commit、11 prior materializations。最终driver源码须逐项实现该矩阵并经root复核；不以旧事件计数替代新计数。

## 输出、计量与一次性资源边界

提议收紧到1 CPU、CPU45秒、wall60秒、AS/内存512MiB、外层75秒；单科学文件4MiB，总新增16MiB。该范围可与已知45/60私有CPU合同比较，但不提前宣称已获得Colab/Kaggle运行实例。实际执行位置须fresh准入、合法私有输入绑定、固定Python/库pins与独立目录；若没有适用cloud合同，可用已授权ROG新目录，不复用任何退休target。实际launcher未冻结前不启动。

每个成功数值stage保存加减乘除attempts、事件计数、最大分子/分母bits、CPU与wall。8次single成本逐项并累计；V1 batch/V2/full分解配对比较。事件总成本包括原输入读取、参考状态构造、所有重复求解/控制、精确比较、序列化与前后pin。不得把资格总成本当线上单步。16,384-bit Fraction上限和每调用8,000,000 attempts沿用V1，不加jitter/伪逆、不放宽预算。

保存所有实际输出与失败前缀：逐stage记录、逐项check事件、计数门entered/completed分别记录、终态/资源/退出/信号、源码与运行时前后pins、每case完整数值状态的有界exact编码及身份、全部原成员标识、W/m/q/精确scatter说明、原16面与控制面结果。均值只可在证明/检查中以Fraction表示，永不生成用于训练的mean Observation；q与原成员不被丢弃。

所有case即使出现科学失败也保留已完成前缀；可在同一预定事件内继续其他固定Cell以保存更多失败信息，但整体只能FAIL，不能扩大范围或发起自动retry。资源终止后不得自动接续。输出目录create-only；任何已有目录拒绝，不在异常路径追加文件。保存完整目录而非只按完成Cell列表选文件。

当前未实现/未执行完整driver或launcher；此次交付不能记作新算法PASS。后续唯一事件必须核全部冻结输入、源码、runtime及目录不存在；任何必要适配另立明确差分。原V1、原online171-stage事件与历史8行Woodbury负结果继续原字保留。
