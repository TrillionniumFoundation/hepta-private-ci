# 数学核复算与跨引擎的差别

在同一 CPU 主机上用 Node 22.24.0 重算，再用 Python 3.12.3 检查。先按原 [R2/R3 材料](route_belief_ZH.md)准备 ROOT。窗口的 SOURCE 为[固定的 RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/tools/hcsn/window_task_edit_20261230_r3/RESULTS.json)，摘要为 32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5。[复算数据](route_window_cpu.json)中子进程五元组依次为退出码、标准输出字节数、摘要、错误尾部和短输出。检查器三元组为退出码、输出、错误。逐字段差异比较 JS 数值，不能把两次复算当新增独立样本。

## 浮点重放

* [分位传播](route_quant_ZH.md)的 12 条路径共 384 个前缀。V8 与 Node 在 6,644 个数中有 2,271 个不同，最大差约 5.33×10⁻¹⁵。两者均通过 Python 独立核复算。
* [势函数压缩](route_pot_ZH.md)的 40 条路径共 1,664 个前缀。前五个实数统计的跨引擎最大差约 1.45×10⁻¹³，分别复核时最大差约 1.93×10⁻¹²。正漂移的八格仍全部由 P 同时降低 M 和 X 的最大误差。保留同样多的状态，实际核查询可能更多。仅一处前缀的计数发生变化，μ=0.3、N=32 的 P 总 CDF 从 10,915,960 到 10,900,612，exp 从 11,357,841 到 11,341,645。浮点差异能改变查询路径。
* [完整联合律](route_law_ZH.md)在两种实现中通过 66,560 条历史的精确分组和 16 个子集核查。328 个显示数仅一处差约 9.84×10⁻¹⁷。确定翻转可用校正计数，随机或未公开机制保留完整后继分布所需的指数状态数限于这两档长度的已验证结果。
* [稀疏字段](route_refit_ZH.md)的 12 个重解与 V8 逐字节相同。Python 不调用新 LP 即核验 16 个证书。两个表示只保留模型 0 的一对后验系数即足够，前提是原读取规则和费用上限。对[11 和 15 步](route_novel_ZH.md)的 34,816 个串重放也逐字节一致。主判据失败，HCSN 69.0112% 低于原先验 69.2176%，EWMA 68.9104% 低于原先验 69.1732%。这个结果不能支持无条件晋级。
 
## 双目标、代价和失败样本

[主线首事件检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45441a2417dfdabac4acd086cc708d1e2d2f9c19/tools/hcsn/window_task_edit_20261230_r3/check_first_event_bound.py)的 19 项复核全部通过。固定初次漂移时仅改重置距离和等待，上层首事件概率已超过 1351/3000，严格大于原计数目标。允许[共享漂移映射](route_shift_ZH.md)后 32 字节候选通过锚点与四个控制，属于扩大参数集合。五点重放、逐位撤销和五项无效输入检查通过。加入微小位置扰动仍有锚点超限反例。全链金融重算与外部迁移均未验收。

[Node 重解](route_shift_node.json)对比[存档](route_shift.json)的漂移为 0.33514452545488926 和 0.33514452545488915，相差两个 binary64 间隔。求值数为 2,931 和 2,933。首次差异脚本错误假设所有字符串相同，遇到字段十六进制变化时退出。修订后分别记录数值和字符串。294 处字符串差异含区间端点、权重字节等，文件同时保留完整两个版本。两份都独立通过同一 Python 验证，结果为六种组合中仅主候选过线。为复现权重身份，安装时固定存档四个数，不能使用在任意主机上重新搜索的近似结果替代。

## 从冻结制备切换到连续反馈

[初始化漂移相同的反馈试验](route_feedback_ZH.md)在 Node 输出 12,400 字节，与 V8 相同。10 行、每行 126 项的 Python 独立算术验证通过。切换后即使初始漂移不变，原常漂移编辑对应的反馈结果在锚点约为 (0.434604,0.141939)。四个控制任务仍改进，双目标精度失败。固定该重置距离且仅调反馈混合参数，计数达标时的瞬时率区间严格排除 0.16。

```sh
sha256sum -c route_window_cpu.sha256
for k in quant pot
do
  node "route_$k.cjs" > "$TEMP/$k.json"
  python3 -B "route_$k.py" --check "$TEMP/$k.json"
done
for k in law refit novel
do
  node "route_$k.cjs" "$ROOT" > "$TEMP/$k.json"
  python3 -B "route_$k.py" --root "$ROOT" --check "$TEMP/$k.json"
done
python3 -B route_shift.py --source "$SOURCE"
python3 -B route_shift.py --source "$SOURCE" --check route_shift_node.json
python3 -B route_shift_field.py
node route_feedback.cjs "$SOURCE" > "$TEMP/feedback.json"
python3 -B route_feedback.py --source "$SOURCE" --check "$TEMP/feedback.json"
```

TEMP 使用空目录，输入文件和代码保持只读。在另一个存有原窗口结果的 tools/hcsn 目录 WROOT 下，可用 `node route_shift.cjs "$WROOT"` 生成新的近似解，另作比较。
