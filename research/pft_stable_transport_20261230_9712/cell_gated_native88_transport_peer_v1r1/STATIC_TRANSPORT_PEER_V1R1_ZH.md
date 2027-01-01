# Gated-native88 运输入口：独立静态审阅与 R1 字节终核

## 结论

R1 未发现剩余必须修改项。准入对象为 PUBLIC 仓库 TrillionniumFoundation/hepta-private-ci 的未引用树 `bf1db49e7ba62bc296ac3ee60cb0c938028dd64f`；入口 `1d6a92f62031740cabb5cb06c0781674d9fb7fa7`，221170 B，SHA256 `642433d7d48be5e528770c66ac2bf8b47b9339c1ac0e329daec9db3e15239cdf`。原模板、154899 B source ZIP 和全部16份科学原件保持原字节。执行准入和唯一正常 Colab 调用仍由 Root 决定。

本审阅只执行了文本、哈希、base85、ZIP 头和 CRC 元数据检查；没有编译或运行 Python，没有执行入口、NPZ 数值解码、门查询、模型、云计划或科学任务。原科学源码的独立全文审阅另见树 `d8a2ee3ff60e4f66bfd78ee7d3946f057f551c46`。

## V1 的真实阻断及保留方式

原运输树 `966295d69c8897ece33fc2b1b23f83534d7491fe` 的入口是225154 B / SHA256 `8c42cb72222f76d52d9a42f023060ed36d0d05190c562858e3175c516baf56c4`。独立检查发现两处 ZIP_PIN、两处 PAYLOAD 和两份模板文档串；ZIP_PIN 起点为833、88991，PAYLOAD 起点为3682、91840。base85 中的 JavaScript 替换元字符经字符串形式 replace 被解释，模板前缀被插入 payload。原“用同一个 builder 重建后相等”不能检出这个共同错误。

初次元数据解析的宽正则选中第二份109450字符 PAYLOAD，独立 base85 解码在偏移885处拒绝；该失败保留，不能算科学执行。作者和 Root 在科学派发前确认了阻断，V1 原件及无效验证记录保留。R1 改用函数式 replacement，并给出独立 index/slice 组成的交叉证据。

## R1 的独立字节核查

本审阅直接读取最终入口，独立确认：

- 恰好一个 ZIP_PIN 和一个 PAYLOAD；入口与模板都是469行。
- PAYLOAD 恰为193624个base85字符。将两条赋值替回占位符，结果逐字等于已完整阅读的27486 B模板，SHA256 `23adab89e57005be96975fcfd6b0c47d1908196d42fb47b044f65dc748b7bb74`。
- 独立base85字节解码得到154899 B / SHA256 `adb5c3c5dfe73cc26f9e91e0d30fc4f7e78299b49b07e9d206011b84b34b2189`，与冻结ZIP一致。
- 完整检查16个local header、16个central header和EOCD：名称、偏移、长度、STORED方式、零flags/extra/comment、regular属性和精确文件结尾一致。
- 对每个成员独立核CRC32与SHA256，并将原始字节直接与此前完整读取的16份冻结科学源码比较，全部相等；源码原始UTF8总量152853 B。

该结论不是仅采信作者 R1_BUILD_VALIDATION。详细逐成员布尔结果与原件身份保存在本包 JSON。

## 模板全文与跨文件接线

已完整阅读原模板469行、原运输协议/变更表、public inputs/资源/阶段/请求元数据，结合已审科学outer核对接口。11个资产的bytes/SHA全部等于科学协议固定身份，URL全部与模板一致；总HTTP body 59645120 B。固定11逻辑获取，最多15次HTTP open，额外4次仅用于固定HF域的有界重定向；Git源固定commit，无重试、断点续取、安装或凭据读取。长度、SHA和本地完整重读均先于科学导入；失败保留已返回/已写字节及前缀身份，不把部分资产当已准入。

准备阶段30秒含源展开、获取、验证和导入，结束前另查deadline。之后同PID仅调用原outer.main一次；科学子进程仍由原outer的唯一Popen拥有。软件锁和配置绑定保持不变。gated-native科学对象仍是原full-scan router，没有替换为新early-exit实现。

## 资源、终态和保全的限定

正常profile保持600秒/32 MiB；入口221170 B低于262144 B cap，source ZIP也低于同cap。父进程CPU500/510秒、AS8 GiB、FSIZE32 MiB、NOFILE128、单CPU和nice15；科学子进程450/460 CPU、480秒wall，outer550秒alarm与5秒cleanup，收包10秒，最终写回前要求观察elapsed小于595秒。

收包只读白名单原文件，18个最终条目，ZIP_STORED上限26 MiB，加OP512 KiB后最多27787264 B，小于32 MiB。native receipt限128 KiB且canonical UTF8方式与原writer一致；运输OP512 KiB。source ZIP和全部原始科学输出纳入归档；失败或部分inventory不被当成完整native完成。archive_completed只表示归档建立，不独立证明所有科学原输出齐全。

负科学门属于正常完成的negative结果：完整性、生命周期和执行已完成时保留结果，不要求所有科学门true才收包。unknown成本保留null，子进程wait4与父self计时不重复相加。进程被强杀、解释器无法写回等情形不能保证最终receipt落盘；stdout回退与正常宿主权威终态仍需按原协议收齐。静态审阅不替代实际软件、下载、宿主和模型结果。

## 来源与权限

固定science树 `42a2f8bc277c7f7ce74e346c7b389720867f2db3`，原source freeze `ae6a050024272c2f7383faec48cf3f9c313c2b78`；R1运输freeze `2a89294c530ccc5bbeb23b446231859019a83329`。本包未修改任何原件、未创建commit或更新ref，也不授予生产Cell/NDU adopt权限。
