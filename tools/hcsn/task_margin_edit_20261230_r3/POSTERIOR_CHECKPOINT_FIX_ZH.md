# 48 维探针的异常留存修补（科学执行之前）

独立审阅发现：旧 probe 的 info/candidate 只在函数成功返回后进入共享对象。若 LP 已返回，但精确对偶或后处理抛异常，局部求解状态和已生成字段可能丢失。

本次仅修改持久化顺序，不改变模型、公式、面板、预算、LP 参数或独立检查器：

- probe 进入时即挂共享 info，开始准备、尝试 LP、LP 返回状态/耗时及完整 beta 分别落盘；求解器异常也记录耗时与异常类型。
- 对偶计算前已保存 solver status、目标、beta、epigraph 与浮点残差。
- F32 candidate 一经生成即进入共享 fields，保存 NPZ、字段 SHA 与阶段，然后进行 guard/预测后处理。其后非 ValueError 异常不会丢掉已经生成的字段。
- 主程序 finally 再保存全部已知字段和结果。两个文件各自用临时文件替换；不宣称跨文件原子事务，也不把未完成检查记为通过。

`test_posterior_checkpoints.py` 使用固定人工零特征行与 stub solver，未使用任何真实 TRAIN 行。两项定点故障检查分别在 exact_dual_bound 与 materialize 之后的 certify 注入 RuntimeError。前者验证求解状态、耗时、beta 已持久化（candidate 尚未产生）；后者另验证实际 F32 candidate/字段摘要已存在于磁盘。两项均通过。

检查身份 `6e9b87b4-8554-4f71-bed1-abeb6f97d738`；0 真正 SciPy LP、2 次明确标注的 stub 调用、0 bank 回放、0 HX、0 新种子。结果见 [POSTERIOR_CHECKPOINT_TEST.json](results/POSTERIOR_CHECKPOINT_TEST.json)。

修补后 posterior_reachability.py SHA256 `a4a7791c3b4c03e94ca9e07e03d9ff7ad4d1155245442eb5c9aa04bb20f7064a`；协议 SHA256 `2890aa680dbfc78e90c576f8a7a2e8a73a49767b421fd6288a5877c3f3bb385d`。bank、guard 和独立整数参考代码均保持原样。此修补发生在唯一科学面板之前，原 25 维实验和结果没有改写。

复现故障留存检查：

    python -B -m tools.hcsn.task_margin_edit_20261230_r3.test_posterior_checkpoints \
      --output-directory /new/checkpoint-fixtures

这不是训练或推断资格，不替代后续预注册的两个真实 LP。
