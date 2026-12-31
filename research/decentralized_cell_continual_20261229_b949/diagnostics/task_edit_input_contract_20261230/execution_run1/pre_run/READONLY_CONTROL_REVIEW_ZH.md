# 八项零拟合控制的只读复核

固定目标源 16bcf1e31a33f30b5ae42bd45c2b38d06881561e；本说明先于实际控制运行。

- 五个 complex 前验均在原 np.asarray(dtype=...) 或 SVD 前；F32 有限性门位于实际转换后、返回或归档前。
- 受检 frozen_field、score、field_hash、fit_candidates、exact_stored_rank_witness、retention_geometry 都调用真实生产函数，没有 mock 其返回值。
- mock 仅把已禁止的模型/拟合/SVD入口改成抛 AssertionError 的 sentinel，既不供应结果，也不返回成功。complex 断言只接受包含 real 的 ValueError；因此走到 sentinel 不会被当成期望拒绝。tearDown 又独立要求这些 sentinel 的 call count 为零。
- overflow 控制对真实转换后的拒绝作断言，archive writer 也是抛错的未调用门。测试内 errstate 只抑制预期 overflow warning，不替代 finite 检查。
- 正例使用真实 immutable F32 materialization、真实 np.savez/np.load 的内存编解码、真实 score 和 exact_stored_rank_witness；没有调用被禁止 primitive。
- import 链实际需要 Python>=3.10、NumPy、SciPy；SciPy来自 theta_memory.memory 的 scipy.special。DirectProgram只导入 upstream/config.py，没有导入含Torch的 upstream/model.py。相关 __init__.py 全为文档字符串；程序级 source_for 调用只取得冻结元数据。NPZ两原件用于完整pin核验，不被本组控制加载。
- 固定源恢复包含完整17项 SOURCE_DEPENDENCIES、三个额外 package __init__、全部10个 task_edit 文件，共30件。所有原 byte/Git blob和已声明SHA逐件核验。
- 这是有限输入边界控制，不证明模型/任务收益，也不重跑旧5项/58-call前检或注册科学面板。wrapper只记录/限时/核日志及源身份。

根已明确授权该固定源八项执行一次。执行命令、60秒子进程界和实际原件记录见相邻 runner；此文件本身不报告控制通过。
