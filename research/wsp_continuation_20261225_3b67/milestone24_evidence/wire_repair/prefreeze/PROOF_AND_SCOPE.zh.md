# E6事件适配器的legal索引列表恢复

## 已观察的首败与来源

原local event q1在world0000、adapter_join的FULL_SIX_ACTION_MASK处失败，completed_worlds=0。原source ZIP、旧14方法64次tiny与失败RESULT/可信终态均保持，不将其改写成已通过。READ_ONLY_WIRE_DIAGNOSIS记录对原1386行做的序列化字段/原mask对应检查：全部row.legal是严格整数索引列表，均与源world的6bool mask投影一致。此读取没有导入计算源或运行graph/PMF/阈值/模型。

原producer和既有FullActor消费者使用同一索引语义。旧adapter和旧tiny却把row.legal都写成6bool mask，因此tiny同源自洽不能证明它与真实wire相容。修复必须在消费者解析边界，不得把原真实输入重写为假bool。

## 最小语义修复

从完整源graph取6bool tuple，先严格核其类型和长度。对row.legal要求list、每个元素严格int而非bool、范围0..5、sorted unique，并精确等于该mask的真索引集合。之后所有原行动比较、legal_q投影及阈值/alias/rank逻辑仍使用已验证graph mask。

因此接受的row集合恰好是原合法mask的唯一标准索引表示。不会允许重复、无序、缺失、额外、浮点或bool别名。原7个其他计算模块全字节保持，事件、收益、fee、CVaR、选择及参数门均未改变。后续完整128world扫描仍需独立新协议和执行授权。

## 固定资格菜单（尚未执行）

合成部分保留原14方法/64次API的数学菜单与4次独立合成root-forward，只把rows_for合法wire改为真实索引表示，并相应改原两个畸形legal构造。新增一个方法8次拒绝：tuple、重复、无序、负数、越界、float、旧6bool表示、与源mask不等。总15方法/72API=17返回+55拒绝；4合成PMF仅为原tiny菜单，不是实际TRAIN评估。

结构部分固定原首败world0000，不换world：一次原graph恢复554 physical/569 augmented，读取9个保存occupancy和9个原threshold记录，调用修复join一次，应完整返回9row/9alias/6continuation/3terminal、无未证rank。另把原行的legal在独立内存副本改成旧bool表示，调用join一次并要求精确拒绝。2次join=1返回+1拒绝。原rows及输入字节不变。

结构资格不运行events、scan、pool、threshold、RN、模型、NPZ其他成员或PMF。baseline的root_joint_pmf仅作为原JSON字段被解析，不解码为PMF、不传播、不重算指标。原e6_actions.npy是原已导出动作成员，未打开NPZ。

## 资源、失败与后续源包

计划单次资格入口：1CPU，256MiB AS，CPU10/12秒，alarm20秒，外层30秒并保留可信终态，单文件4MiB。源码/协议/实际6个原字输入均在before/after门；只在全部tiny、结构与after通过后passed。失败保留实际阶段及计数，不自动改门/换world/扩预算重跑。

新源包必须绑定新的join和新的15/72资格结果。不能把旧14/64通过原件当新wire资格，也不能继续宣称“原8模块全字相同”；正确范围为7模块原字不变、join一处解析修复。完整事件v2的TASK、source ZIP、manifest和inherited_menu_gate需由根统一重新冻结。此修复不授予candidate、owned、质量或生产采纳权限。
