# 在既有 Android 测试目录核对桌面库存回执

本试验允许的效果限于新建测试目录里的合成数据。JApp 桌面工作簿已经撤回，这里的申请是独立的历史回放。输入只有仓库中已冻结的工具、数据和收据。既不传递工作簿正文，也不依据旧回执签发真实业务许可。入口默认离线。设备端路径须由操作者另行核实并明确选用。

## 接口复核

- Hepta 主线 `c197bf88fb319804d5faa0f804e1b600bed9008e` 的 [hia_android_arm64_scalar.py](https://github.com/TrillionniumFoundation/Hepta/blob/c197bf88fb319804d5faa0f804e1b600bed9008e/hepta/hia_android_arm64_scalar.py) 提供指定标量配置的 ARM64 对象生成，未覆盖 Android 应用接收。hepta-runtime 主线 `aa477e92f51562b90824619d19287f32532156f4` 的本地文档进程已在 [JApp](japp_zh.md) 使用，已核对的运行时和部署目录未见可直接承接库存的已授权移动入口。hepta-private-ci 主线 `448f622f5164e899a06e49f0906378ed197f6f1f` 的应用目录和此前审查的任务接口没有提供本实验可直接调用的手机业务接收者。
- [实体机 GLES 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf0fdd608375511b4d2f4e6dfbc46d5684adb2e0/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_phone_gles/README.zh.md)第 3、22、36 行报告 Adreno 830 上的数值执行，控件实际输入为零，28 个读出中只训练三行。早先 Notes 的真实写入限定在原业务、模型和所有者路径，不能外推给 K 分区。
- [近期合成草稿路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6eed3902d104c1757015d6d708c7f8ff57ab8d8/tools/hcsn/renewal_organ_20261229/results/large/pizza/phone/ANDROID_DRAFT_ZH.md)第 3、23 行在 SDK 37 专用模拟器使用新构建的 testOnly APK。当前无需安装的限制排除了这一路。以上为指定提交的定点核查，未据此断言其他分支绝无应用入口。

因此本次沿用 [已验证的 SQLite 通道](kroute_android.py)和 [区域回执](regional_hosts.json)。Android 模式实际消费位置是目标系统自带 SQLite 进程。它不启动应用、不截取界面、不录音、不读取用户文件、不配置权限、不配对新目标。SDK 与 ABI 只用于核对测试平台，不能代替设备身份或人类授权。

## 数据和原子性

1. 固定 [JApp 现场结果](japp_cpu.json)的工作簿三个摘要、三次四列读回摘要、桌面来源和 [K 数据](kroute_packet.json)。宿主用其绑定值和一次合成标识向独立进程登记测试操作。原 K 工具的 `scripts` 生成 1,017 行建库及三行变更的 SQL。新程序保留 K 更新的内部语句，扩大外层事务，加入库存、撤回日志和第二个 SQLite 文件。设备只收本次固定的 SQL，不接收任何可选查询、命令或路径。
2. 每次打开两个同目录数据库，强制 DELETE 日志与 FULL 同步。主库保存 K、库存和恢复所需前像。附库保存代号、输入绑定、工作簿摘要、四列摘要和分区摘要。首次保存目标数量由设备上的 `hits` 视图逐区计数得到，规则是初值加每城 10。桌面六行只用作目标约束。初始和终态均有 23 个可达城市，实际库存均为 600，不能把当时可计算的 830 误作已保存数值。只有中间代 26 城总量为 860。
3. 同一个立即事务将 K 和六行变更写入主库并追加附库回执，之后才执行最后的值域约束。负控交换欧洲与北美库存，先要求总额仍为 860，随后必须按行拒绝，进程结束后重新打开两库检查完整回退。实际提交后再对旧请求和撤销后的旧请求各做一次 SQL 拒绝。该试验检验 SQL 事务与正常进程结束，不检验断电和底层存储失效。
4. 每次检查独立重开，回读 27,459 个数位、解码的全部可达城市、六行库存与附库历史。控制端重新按小端 F32 序列化数位，核对旧物理分区导出记录和四列数据的原始摘要。设备执行的是已有权重记录上的整数关系运算。没有重新执行整网，也未在手机上运行 HIA VM、Swing 或电子表格应用。
5. 宿主沿用 [JGuard 单行索引](jguard_index.py) 的 A 侧，阶段 0、1、2 对应见证值 0、1、3。第一次保存决定已提交但故意不立即写入目标。演练失配停答和同步。撤销完成后，用两个库各自预存的初始副本同时恢复。见证仍处于终代，旧申请与普通读出都必须被拒绝。显式同步只把初始状态直接封到撤销终态，不重做中间保存。修复后附库只保留 0、2 两项，终项标为 repair，绝不伪造丢失的第 1 项原始收据。
6. 仅离线模式把见证也回退到初态，要求观察到旧申请再次被见证接受，不再实际做第二次库存更新。设备模式此字段为 null。见证与设备若一起丢失历史，初次执行和重复执行对于本协议不可区分。见证运行在控制宿主的独立进程中，未证明物理故障独立、可信传输、强身份认证或跨任务永久保留。两个数据库组成设备端事务，见证与设备之间没有分布式原子承诺。程序按已知试验顺序协调，无权推广为面向任意请求的服务。

## 运行与复算

在 `70171fa8c1e106bf1f41df532e9728f4df08a0eb` 的同一工具目录读取以下九件文件。以文件名为键，保存末尾换行的原始 UTF-8 文本为值，构造单个 JSON 对象。按所列顺序紧凑序列化为 57,807 字节，SHA256 为 `b9f1f6fe70bce67b8b53b9f660d6a5f062b539acb006306f3ecc7a4ef362a04f`。启动器逐件核对摘要，拒绝缺件、额外项和重复键。无需安装 Python 依赖。

1. `japp_cpu.json`
2. `pcast_cpu.json`
3. `regional_hosts.json`
4. `kroute_sqlite.py`
5. `kroute_android.py`
6. `kroute_packet.json`
7. `kroute_android.json`
8. `jguard_index.py`
9. `jhandoff_owner.py`

先在本机测试离线版本并保留任何异常。V8 已执行独立数值复算，[参考结果](jphone_ref.json)来自大整数解包和逐行计算。它不代表 Python 或 Android 的实际执行。

```sh
sha256sum -c jphone.sha256
python3 -IB jphone.py --offline < "$PACKET" > "$OFFLINE"
node jphone_check.cjs < "$PACKET" | cmp - jphone_ref.json
node jphone_check.cjs "$OFFLINE" < "$PACKET"
```

设备路径仅用于此前已授权、操作者已核对的原控制宿主和唯一在线的 SDK 37 x86_64 专用测试目标。目标必须已有 SQLite 3.50.6，不满足即停止。操作者须确认既有 adb 服务与连接已经就绪。该环境不用于个人手机。脚本只在目标新建的随机私有测试目录内放置本组固定名字的文件，完成后验证移除。实际主机实测结果单列。若需比对，可将汇总传回本地运行最后一条。

```sh
python3 -IB jphone.py --android-test < "$PACKET" > "$OBSERVED"
node jphone_check.cjs "$OBSERVED" < "$PACKET"
```
