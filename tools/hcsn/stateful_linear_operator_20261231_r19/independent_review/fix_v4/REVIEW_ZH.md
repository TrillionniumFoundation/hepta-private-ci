# R19 两项准入修复的独立复验

结论：固定修复源码的20项定点检查全部通过：4项安全拒绝、6项合法原子/续接检查、10项临界 normal 扩散 CDF 对照。原两项反例现均在发布非法输出前抛出 ArithmeticError，没有提前释放或概率裁切。

被审 `transient_reference.py` 的 SHA-256：`06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363`。完整候选、资格脚本、主协议、理论、R18依赖及本复验源码/协议的运行前后身份都记录在 `RESULTS.json`，7项哈希未变。

## 原反例与相邻域

| 检查 | 实际结果 |
|---|---|
| h=1，age=nextafter(1,0)，t=0.75*(1−age) | 拒绝：remaining refractory age is not representable |
| β=−1e−162，D=5e−324，s=1 | 拒绝：subnormal physical diffusion is outside this binary64 reference |
| D为min normal的前一个F64，s=1 | 安全拒绝 |
| D=min normal，s=2，使D/s进入subnormal | 安全拒绝 |
| age=1−2⁻⁵²，推进2⁻⁵³ | 返回合法年龄1−2⁻⁵³、质量1 |
| 上述原子再推进2⁻⁵³ | 恰好返回活动reset原子0.5、质量1 |
| 普通0.5→0.75年龄、普通续接、恰好释放、零时间 | 原子完全匹配，质量1，新增事件一阶/二阶矩均为0 |

## CDF 检查

以100位的原始双正态CDF公式作独立参照，采用与候选完全相同的F64输入值。固定10项包括：物理扩散恰为最小normal、其上一个相邻值、两倍最小normal；正/零/负漂移；非单位s；两个合法但中间乘积为subnormal的案例。

最大绝对误差为 **7.329533334378058e−17**，低于原3e−14门，没有放宽阈值。此结果只覆盖这10项，不把“D/s为normal”提升为所有参数的浮点精度证明。

复验读取到root的 `local_review_v4.json` 状态为passed、前后源码哈希一致；该原件是root的运行，不计入本次20项独立检查。本次 `cost` 仅计导入后的检查循环，不代表完整进程启动费用。

## 复现

```bash
python -B verify_fixes.py --source /path/to/transient_reference.py --output /tmp/r19-fix-review-new.json
```

`PROTOCOL.json` 先于执行保存；输出路径必须不存在。`MANIFEST.json` 记录补件身份及与root v4原件的关联。本次没有修改root源码、冻结旧结果或GitHub分支。
