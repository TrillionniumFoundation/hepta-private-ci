# EPIC16 V10 graph／driver 独立静态审阅

结论：**PASS_STATIC_V10_UNDER_FROZEN_INPUTS**。已核实际 V9 失败、限定历史身份适配、完整精确差分、请求及输出预算；本范围没有剩余静态阻断，可供 ROOT 正常 staged 原字核对后按新 V10 请求派发。本审没有启动或运行装配，不能代替实际媒体完整性、环境存续或成功终态。

## 1. 最终绑定与审阅范围

- 完整包：c3b68320ffb2e4d93aeff6149ca8581430d956ab。
- graph：b52f6bf55ac10d7b5944a970f6bfd664b8da8a53，64,673 B／767行，SHA256 bc5384c5336db9467340eab0fbf42958a7f8a99046228a70f11c93e1c939ddcf。
- driver：2768978936ee14e425d77380a8da92866c7c62ef，19,233 B／344行，SHA256 2331b47dcf6bcfe579f6e2f19fa7c3af55b68503a85dd986e004c5241a91921e。
- graph 精确差分：2f7bb85e8d14ee695219b56ab5c8c932a86b2e75；级联差分：70dfb66434985ca94d63093a613fee053b100e34。
- binding：7441ec29a3a91d7650d2ee5a3e5d2d5eaaf6ffd0；PROCESS：a7d690d057de48c1f56236c481535166ccf63dfe。
- 协议：cd6893882de31a7103d1977a76dbbab18b381ffd；预算：e4ec78a162145d58e3dd974699715c9c4082c84f。

本次沿已全文审过的 V9 graph／driver及七份固定定义，完整审最终差分和受影响函数，重新核最终 driver 资源与失败出版出口；不把 P／closure／shim 的另行独审计入自己的覆盖。
独立检查原件：a451cff4ae312ebd1033aec6a531b841be80c4a8；前置21份历史形状扫描：b9a59f006e18354f47a4b5fe5aace40f5a5e1c8b。
所有上述新输入原字的 Git、SHA256、字节数均独算相同；没有依据文件名推断身份。

## 2. 实际失败与修复的因果链

完整读取 receipt80691ea0f8664bad57d2e5bc1beb7574cb0cf1a5、status638fa44df0715585e996a3e273ad1731a776c2c4及正常 read665f510aecb37b72f5cf4cc65e1ea78368e40640。
read 的 stdout text／hex／offset／eof 与4271 B原receipt逐字相同，stderr为零；原job1a28c476652-774e-71b3确为failed／exit1／0objects。
错误 EXTERNALLY_BOUND_COMPLETE_ORIGINAL_REQUIRED 发生在已读16 metadata／335841 B后；输出当时仅预留136993 B，因此不能将该失败写成1 MiB预算不足。
旧V9静审未闭合这个历史字段形状与精确pin门的交叉条件；此次以真实失败收口，不改旧源、旧失败或旧peer。

21份完整producer receipt的1085个指定header／record identity字段中，只有phase10、phase11_successor_01、phase12的prefix_receipt含额外stat；其他1082项严格三字段。
48个transfer、147个extent、743个part原record身份的字节数／hash语法／对应读取cap也全部满足固定门。
全树另有1612个带md5/stat的payload观测identity；它们不是本次局部投影的适用对象。

新增copy_original只在三个固定TASK完整子路径及prefix_receipt.original.json接受精确四键。
stat要求七个真整数、前五非负、inode正、size等于bytes、regular类型、nlink=1；三份实际记录均满足，mode为0100600。
原helper fingerprint的顺序确为dev/ino/size/mtime_ns/ctime_ns/mode/nlink；历史stat留在原receipt，不与新复制文件的inode/ctime混同。
局部新字典随后仍进入原字不变的pin_required及正文SHA/Git/bytes校验，ASM仍对冻结prefix正文逐字比较。原receipt/stat均不被就地修改。

## 3. 精确差分、导入和请求

graph全部60处正反替换均逐字恢复：58处仅括号续行空白，逐处非空白内容及所有字符串完全相同；另两处是上述局部适配和binding v10。
driver五处只有schema、source路径、graph pin与独立输出路径变化；完整正反恢复V9原字。全局pin_required没有放宽。
binding唯一变化为schema v9→v10；21份原receipt tuple与所有原H字符串完整不变。1934个三字段identity与原完整payload域未被泛化为任意附加字段。
Graph差分中64051 B／758行明确只是压行中间态；最终64673 B／767行距65536 B尚余863 B。

沿原审阅范围，七份固定来源在非main namespace下的顶层为原标准库import、函数／常量定义与时钟等初始化；源码未调用其transport main／网络。
本轮没有增加导入来源或可调用函数，原configure共享时钟与只读metadata回调保持；这里是源码性质判断，不是新的执行证据。
24项独立PROCESS／CREATE数据核对全过：stdin等于完整26498 B binding，两个argv SHA准确；host、解释器、cwd、环境和900 s／1 GiB／CPU100／nice5均不变。
新idempotency key、driver源路径和assembly_epic16_10与旧事件分离。两CREATE精确四支持字段，expected_version=absent，base64逐字等最终源；没有发送这些请求。
ROOT仍须正常确认实际staged源、解释器和原件可读性，本审不从哈希生成新的owner权限或持续只读lease。

## 4. 输出预算重新复算

以先前已补齐五条history entry的完整V9成功形状为基准，本次只改变graph −862 B、driver ＋2 B、binding ＋1 B及最终schema ＋1 B。
68个已知文件逐一与新预算表一致，合858694 B；最终已知receipt115586 B，总974280 B。
保留40668 B预留：两resource对象16384、64个final stat增长3804、数值宽度4096、形状余量16384。
因此成功输出上界为1014948 B，距1048576 B余33628 B；最终receipt保守上界156254 B，小于262144 B。
最大的已知单件objects/29.json为98553 B。完整173 canonical／708 parts／18 contexts／22成本记录／5条history且4个unique来源没有删减。

两resource JSON各8192 B和final stat每项160 B的成功门逐字保留；逐文件262144 B与总1048576 B的save门仍独立执行。
两完整sidecar继续落盘，最终envelope只是typed reference；不把它们当已删去的事实或仅凭reference恢复正文。
上述是声明成功域下的纯JSON大小上界，不是已运行观察值；原字段宽度、resource门、stat门和完整冻结输入是条件。
P输入8 MiB与ASM输出1 MiB是不同门；本结论不自动准入P/E或科学环境。

## 5. 失败与结果边界

源码会保已有metadata／对象前缀并尝试失败receipt。save在实际写前累计预留、最终encode/save仍可失败；资源门可在OUT创建前拒绝，OS强杀可无最后JSON。
因此不承诺所有失败均有完整耐久回执，也不将publication_error或unknown费用补零。旧failed／unknown历史与完整原字符串保持。
本轮没有读取或重哈希大媒体、没有重新下载，也没有运行candidate、AST/import、根求解、oracle、RNG、H请求或Git ref修改。
本结论只支持该新装配候选的静态范围；实际完整16视频MD5/SHA、运行成本、终态与后续P/E仍须各自正常验收。
