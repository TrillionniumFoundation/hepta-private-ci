# 让 Android 测试端从权重自己算库存并撤回

这次送入受控 Android 的是 1,017 行 × 27 个 K 分区权重数位、三个地址的替换行、26 个城市查询 ID 与名称、345 个类型及代码。没有下发各城市答案或目标库存。设备的 SQLite 3.50.6 在新建私有目录里执行行校验、城市到国家再到地区与币种的两跳查询、分组及库存计算。未安装应用，未触碰真实账户或用户文档，测试目录已清除。**设备回报 SDK 37、x86_64。这个结果只表明 Android 测试环境能消费实体分区。** 24 层前向、HIA 和格式解包在宿主执行，尚未在实体手机上跑完整权重或证明自主视觉操作。

|设备阶段|有效城市|六区依次 AF AS EU NA OC SA|库存合计|
|---|---:|---|---:|
|原始|23|2 5 10 1 2 3|830|
|补三座城市|26|5 5 10 1 2 3|860|
|从设备日志撤回|23|2 5 10 1 2 3|830|

[先前任务](regional_zh.md)以空白库存开始，合计从 600 开始。此处从原模型的 23 条查询开始，只有新增三条的影响被撤回。两次更新后的 26 行正文摘要和计划都与先前桌面及 Android 测量一致。

## 证据链

1. [导出器](kroute_physical.py)只读绑定 [520ed306 权重](star_isolated_zh.md)。按已留存的三条关系逆向构造实际前版，仅改块 1 权重中的 15 个数位，再逐一复原。三个状态各有 1,017 次 HIA 校验，物理权重转置和冷读整数转回 F32 逐位相同。分区以外 1,013,949 个冷读值逐位不变，ACT 同步检查。一个带错的连续请求流经实体 24 层、HIA 修复后产生 26 个城市地址。紧凑包是可逆的十一进制表示，原矩阵为 109,836 字节。
2. [本地 SQLite](kroute_sqlite_zh.md)独立关库重开及数位损坏测试通过。[设备执行器](kroute_android.py)用已固定包的数字和词典构造 SQL，开发机的内存 SQLite 产生建表语句，仅作为序列化。设备一侧重新建表和复算，状态更换用事务，旧行日志留在该端。查询回传完整的行数位，以显式小端 F32 重算三个权重摘要，新建进程读回共 6 次。单点损坏、陈旧再提交和重复撤回共三次被该端拒绝，拒绝后重读保持原值。[终端输出摘要](kroute_android.json)用于核对本次记录，不充当独立远程证明。
3. [独立 JS 核验](kroute_verify.cjs)将两套 SQLite 测量与 BigInt 解码、实体前向读出的权重和先前的库存任务对齐。没有由预测概率决定任何真实操作。

## 复验

工作目录同[装载说明](star_stage_zh.md)，需完整研究树和固定的 HIA 依赖。依次执行以下离线复验。OUT 为独立目录，重建的 packet.json 不得已存在。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c kroute_physical.sha256
node meta_routes.cjs | python3 -IB kroute_physical.py "$OUT/star_isolated.bin" "$OUT/packet.json" | cmp - kroute_physical.json
cmp "$OUT/packet.json" kroute_packet.json
python3 -IB kroute_sqlite.py < kroute_packet.json | cmp - kroute_local.json
node kroute_verify.cjs
```

单独重做设备实验需要相同版本且唯一已获授权的测试端和 adb。命令为 `python3 -IB kroute_android.py < kroute_packet.json`。设备调用前验证包摘要以及运行环境。脚本中的建表文本摘要与宿主 SQLite 格式有关，业务结果由行数据单独核验。临时目录的检查没有涵盖突然断电。
