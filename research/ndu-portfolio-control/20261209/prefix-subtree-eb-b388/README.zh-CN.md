# 新首层子树 EB 值 reader

`subtree_eb.qualify_forest(trees, common_specification, plan, stratum)` 接受原prefix树格式，输出对相同固定输入的 population harmonic W/U 区间。源码无神经调用。

优先执行用途是 `PLAN_N64.json`：每输入8棵即将生成的新8×4×4梯度资格树，聚合64个首层子树；每输入α1/60，三输入总α1/20。不包含旧parity/历史树，不改变原每树梯度目标。原 reader/source/result 均保持冻结。

未来独立128/256计划单列，未派发。`PROOF.zh-CN.md`给出EB定理引用、深层单边偏差、Q64方向、样本方差数值包络、alpha和工作量。`python components.py`复算全部确定性组件；已保存结果 `COMPONENT_RESULT.json`。
