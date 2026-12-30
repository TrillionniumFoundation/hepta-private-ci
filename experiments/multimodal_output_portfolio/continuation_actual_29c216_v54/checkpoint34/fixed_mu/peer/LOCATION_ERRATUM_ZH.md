# 473a 同行报告源码定位勘误

本附注明确保留已冻结 `REVIEW_ZH.md` 原字与完整同行 ZIP，不替换原报告或修改 473a 源。

原报告：22,359 B，SHA256 `8d7267cd2eb15c07e397187acc8bace6e17cd99e3a2e7d973558c7eae5867d8c`；Git blob `81091b85e84f2f8758c6b01623dbdbab8ea50405`。审阅对象 manifest 仍为 `473a905213f93e0a7ba8ba12ca5b03360eda74fab61cf4e6169e030954e16904`。

根复核指出、本人重新按冻结原字确认：§3.3 有两处文件定位笔误。

1. 删除旧 `embedding[0,0,0] += initial_direct` 并复制 `through_origin` 的实际位置是 **`source/jw_adjoint.py::reverse_row`**，第164–167行；不是原报告写的 `jw_projection_bridge.py`。该处创建 `np.array(through_origin, dtype='<f8', order='C', copy=True)`，不作正零加法。
2. 全 embedding 原字、包括 signed-zero 的独立核查，是 **`saved/jwr_adjoint.py` 第207–209行调用 `saved/fmr_initial.py::through_origin` 第73–77行**；后者比较 `embedding.raw == embedding_through_origin.raw`。不是原报告写的 `jwr_mixed.py`。`jwr_mixed` 的职责仍是后续 J+U mixed-seed/W-return 关系。

源码和数学结论均不变：固定 μ 重新求 q，删除直接 dν 项且不以 `+= +0` 替代，原 current-parent/kernel/reset 路径保留。原报告 `ADMIT_CONDITIONAL_SOURCE_ONLY` 及未闭合实际/primitive误差/资源范围不变。本次只重读冻结源码并保存勘误；0项目函数、0H、0科学、0refs。
