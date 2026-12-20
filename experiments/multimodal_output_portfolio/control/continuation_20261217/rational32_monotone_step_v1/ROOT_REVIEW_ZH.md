# ROOT审阅与应用：Rational32 monotone局部接口

在当前研究分支b6178b6a7310b0b705a25d91adfe8a95ff7c997c上应用独立版本Rational32。ROOT完整阅读226行核心、383行测试、235行lib及合同；独立源码审阅45e79686612c6dc5ea95f00df0ce95365d94884e覆盖相同全字并给132项纯文本/整数/保存fixture核。没有发现此范围静态阻断。工程编译、测试、fix、fmt尚待实际新门；旧c55的194/55结果不扩张。

## 实际改动

新增rational32_monotone_step_shadow.rs（3710af4a00da94ec6e82fb9f435cf82a7f3f44fc）与独立tests（a4bb1d4f36a354197a411caf0ece7c8022fd5c4e）。lib的当前正常Git内容仍为d6da3ee19166cb794c66d77e8871badb8f54ed11，两个唯一文本替换正向恢复27c37e40095a78304653b75ba5ccb355280d40c6、逆向恢复完整前像。只新增一个私有mod与五个显式pub use。总Rust新增615行，两新模块各小于500行。旧Signed32、Monotone和Affine源未改；旧Signed32测试保留刚应用的纯格式bbf075后像。没有依赖或CLI/serde/owner变更。

## 核心算式与执行顺序

第一项求值为原native monotone evaluator；其错误完整作为Step返回，成功receipt原样嵌入。随后验证successor数及4096总字节、非零声明身份、每行1≤D≤2^96、父子[-D,D]分子和逐位置atom身份。同公共history的32个承诺及原continuation必须一致；借用切片，不复制请求。

计算E=Σp a、N=E−65536b、返回准确分母65536D。所有乘加减checked；域检查先于转换与运算；未abs(i128::MIN)，未舍回Q32。物理概率与效用tilt分开；Γ=0的正物理质量不消失，μ=0的未知费用仍先被native拒绝。外层DENY_ALL与原四个None保持。摘要绑定声明，不验证终端真值、公共可测性、全局可行或实际来源。

## 有意义的新增回归

十个新叶覆盖原receipt及输入不变、实际62/75位网格、真实P06质量边际等号、μ0/Γ0、公共别名、32行与2^96极值、非整格均值、shape/非法D/i128MIN/atom误配和身份。

P06 fixture是原保存73叶按有理quality/count聚为11组，再构造22个独立±1创新原子。它保持实际质量边际，未冒称原H2时钟。ROOT独立BigInt重算count1024、精确分子0、向下Q32的物理分子−11008。这个测试要求新Rational32通过、旧有损Q32输入拒绝，旧接口未修改。

ROOT还核8件载荷全字bytes/SHA、两个lib正逆替换、两个大分母对实际阈值/余量整除，以及最大request序列75444B/result序列1649B。18项机械核是保存数据/文本检查；不计为Rust测试，也不表示RSS上限。

## 后续实际验收

正常whole codex-hepta-ndu门将固定本次实际source commit/tree，重新取完整源码针，保留旧55必需叶并加入新10，共65；不预填总测试数。执行顺序保持test→fix→fmt，后处理差异另读且不在fmt后重跑测试。该新接口解决原有理底线的无损局部承诺表示；共享神经权重的全局求解、真实生成质量、HIA大整数后端与生产连接仍需各自证据。
