# gSCAN 小型四向移动的取卷前注册

本轮检验同一属性选择槽能否从三箱真值任务迁移到另一来源的目标绑定，再接一张新写的离散动作表。它使用结构化地图和英文命令。没有视觉输入、障碍物规避、真实机械执行或任意语句规划。

## 出处及范围

Laura Ruis 等，2020，[Grounded SCAN 仓库](https://github.com/LauraRuis/groundedSCAN/tree/29d2247dff8f060f81910092a3bc01eef6874ff7)，[MIT 许可](https://github.com/LauraRuis/groundedSCAN/blob/29d2247dff8f060f81910092a3bc01eef6874ff7/LICENSE)。取 `data/demo_dataset/dataset.txt` 全文件。作者 README 说明它是 4×4、两个形状、简单不及物动词的小型演示。不能把成绩当成完整基准或未见复杂指令的泛化。与此前 NLVR 的图形和颜色词存在部分语义交集，出处和任务不同。

获取数据前查阅了仓库说明、许可和通用生成与移动逻辑，尤其是 [world.py](https://github.com/LauraRuis/groundedSCAN/blob/29d2247dff8f060f81910092a3bc01eef6874ff7/GroundedScan/world.py)、[dataset.py](https://github.com/LauraRuis/groundedSCAN/blob/29d2247dff8f060f81910092a3bc01eef6874ff7/GroundedScan/dataset.py) 和英文语法。未读取演示包、分拆统计或生成的题面。私仓默认分支代码和提交消息检索 gscan、groundedscan 均无命中，不能排除其他历史接触。运动约定已知，复现标准路线的知识来自作者规则。

## 哪些知识在哪里

- 旧选择表逐值沿用 [nx 的终表](nx_fit.json)。物体类型匹配构成 A，未指定颜色或颜色相同构成 B。只读行 7 列 12 的 4 和对应合取掩码 8。先前端点槽的新作用域语义在这里没有启用。无需旧表其他能力就能作此选择。
- 新 [动作表](sg_motor.json) 为 8×16 四位表，前四行仍为两次状态复合可寻址到 16 列的原映射。方向 0 东、1 南、2 西、3 北。动作 0 前进、1 左转、2 右转、3 停。行 5、6 分别以 4 倍当前坐标加目标坐标为列读方向，4 表示该轴齐平。行 4 以 4 倍当前朝向加期望朝向读下一动作。反向的第一步选左，下一步再选左。行 7 以 4 倍当前朝向加动作读下一朝向。
- 宿主约定先水平再垂直，到齐平时停。逐动作更新坐标，再按当前观测查询。步进器独立旋转单位向量复算动作和终态。只处理英文 walk to a 或 the，后接可选颜色和 circle 或 square。颜色限定 red、green、yellow、blue。逗号分词、词义映射、唯一目标选择、先水平、循环检查与坐标更新由宿主执行。电机表本身不发出外部调用。

## 盲测与判据

提交并回读本协议、两张表及依赖后首次取包。原 JSON 在内存解析，逐条只投影 command、grid_size、agent_position、agent_direction 及所有物体的形状、颜色、尺寸和行列。按物体位置排序，不接受原列表顺序、编号、物体向量、含义解析、目标对象、目标方向距离、目标动作或拆分名。封存完整预测及纳入索引摘要并回读后才读取目标对象位置与动作。只上传自写程序与聚合，不能证明系统级隔离。

按拆分名升序取全部行。报告每个拆分及全卷，包含空集合、拒答、语法范围外输入、推拉、尺寸、复合命令、歧义、无目标、已到达零步、空转、越界和参考轨迹不一致。主面板去除 train、dev、val、valid、validation 本身，排除与它们完全相同的命令及场景组合，其他重复组合仅留首次。另报整张含朝向地图均未在上述开发拆分中出现的压力面板。独立查重使用七份算术和 BBH 的完整及数字掩码文本，以及三份 NLVR 完整文本。不给程序任何本轮训练行作为反馈。

成功要求接受命令、目标对象坐标正确、动作列表逐项相同、独立步进与报告终态一致且到达目标。另报各部分指标。空动作若恰好已在目标可计入主方法，但主动拒答或禁用动作不能作为联合成功。

|方法|定义|
|---|---|
|transfer|旧表合取与新动作表。没有唯一候选就拒答|
|lex|只换回最早的编号选择 3，仅按颜色|
|noColor|只按类型|
|shift|场景颜色按红、绿、黄、蓝循环移位|
|vertical|改成先垂直，检验终点一致而动作不同的情形|
|idle|绑定后不移动|
|direct|相同语义用普通判断和方向差直接计算|

前三种属性干预出现多个候选时，按曼哈顿距离及横纵坐标选最近，避免用强制拒答制造差距。**主判据**为查重通过，主面板非空、无循环、越界、无效动作、步进错误或与 direct 不同的输出。transfer 联合成功数须分别严格超过 lex、noColor、idle，完整动作匹配数须严格超过 vertical。盲测时冻结所有规则，不因结果变更基线。

## 已见合成测试与复算

枚举 4×4 上 1,024 个起点、朝向和目标，全部到达且前进数恰为曼哈顿距离。64 个已到达场景零步，最长 9 步。先垂直改变 576 条动作，仍到达。另有 7 个超范围或无目标控制、歧义、坏地图、空转、越界、访问目标字段即报错和承诺篡改控制。只作开发验证。

Y 为本次演示原包，N、T、H 及其余七份文件依照[先前协议](nx_protocol_zh.md)。Q、M、P、B 为私有临时路径，使用 Node 22。

```sh
sha256sum -c sg_frozen.sha256
node sg_motor.cjs | cmp - sg_motor.json
node sg_check.cjs | cmp - sg_check.json
node sg_strip.cjs strip "$Y" "$Q" "$M"
node sg_model.cjs "$Q" > "$P"
node sg_strip.cjs seal "$Q" "$M" "$P" "$N" "$T" "$H" "$G" "$S" "$A" "$EN" "$ZH" "$C" "$R" > "$B"
# Verify the commitment before decoding targets.
node sg_score.cjs "$Y" "$P" "$B" "$N" "$T" "$H" "$G" "$S" "$A" "$EN" "$ZH" "$C" "$R"
python3 -IB sg_hia.py
```

`sg_hia.payload("motor")` 与 `payload("selector")` 给两张 8×16 表，`verify(motor=读回,selector=读回)` 使用 89 次 HIA 复合核验原有合取掩码和新表，并核对 1,024 个状态。`step(x,y,h,gx,gy,motor)` 返回动作和新朝向。回放逐题可调用 `sg_model.cjs` 的 `infer(obs,selector,motor)`，输入字段见 `sg_strip.cjs` 的 project。物理同驻与得分另行记录。
