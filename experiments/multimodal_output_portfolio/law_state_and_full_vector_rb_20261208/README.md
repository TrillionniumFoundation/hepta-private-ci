# 联合分布控制与完整梯度向量 RB：独立复核研究包

本分支保留两组已经完成证明与实际精确参考的研究结果，不合并主线、不执行神经实验。

- `law_state`：学生跨样本耦合反例、固定有限生成核的分布状态 Bellman 与凸占用流证书；包含独立 peer 的连续政策证明、精确反例与预算可行域限制。
- `full_vector_rb`：完整参数梯度向量的 target／text／combined Rao–Blackwell 条件化，1,024 完整事件、四种负对照及协方差参考。理想实数结论与真实浮点／Hepta 链式梯度的范围分开。

## 复算

Python 标准库即可。请在包目录运行，下列输出路径必须原先不存在；脚本使用 create-only 写入，保留证据不会被覆盖。

```sh
python -B law_state/reference/verify_law_control.py
python -B law_state/independent/verify_law_state_independently.py --document law_state/LAW_STATE_AND_PARTICLE_INDEPENDENCE.zh-CN.md --output law_state/independent/REPRODUCED.json
python -B full_vector_rb/reference/verify_full_vector_rb.py --output full_vector_rb/reference/REPRODUCED.json
```

第一条输出 `law_state/reference/EXACT_RESULT_V1.json`；三份预先留存的实际结果在各自 `results` 目录。发布源码逐字节采用已经通过实际格式门的版本，原 AST 不变及复算记录在 `evidence` 目录。文件 SHA256、Git blob 与原工作来源在 `PUBLICATION_MANIFEST.json`。

这些证据不声明真实高维 Hepta 的统一抽象误差、一般神经训练全局最优、自然语义全模态能力或稳定控制收益已解决。此包也不包含后续尚在独立 peer 的 soft-law 求解器与新的神经 RB 资格候选；已有正式神经研究的负结果没有改变。
