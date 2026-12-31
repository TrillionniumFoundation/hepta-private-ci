# 异步物理下界与参数适配器实际验证

本批接续 `85d6a81a6492a6e1e0e85cdde28909c9d535770c` 已发布的整数 LayerNorm 核与参数适配器。新增实际执行只是一轮参数适配器合成验证；数学审阅、未来 operator 源码和运行时状态观察分别记录。

## 1. 参数适配器：本轮已执行

`parameter_qualification_v1r1/ROOT_ACTUAL_SUMMARY_V1R1.json` 及其原始 `qualification_v1/` 给出实际结果：9 组、64 个显式入口观察，7 次返回、57 次预期拒绝，全部通过；单个 owned child 终态为 exit 0，源码前后 bytes/SHA 相同。

| 测量 | 实际值 | 范围 |
|---|---:|---|
| 完整 child CPU | 0.881474 秒 | wait4 user + system |
| child wall | 0.934439109 秒 | 包含有界收尾等待 |
| child 峰值 RSS | 23100 KiB | wait4 返回 |
| parent CPU | 0.237088282 秒 | 最终 receipt 序列化、写入前取样 |
| parent wall | 0.961844859 秒 | 同上，含 child 等待，不能与 child wall 相加 |

控制覆盖 F16 手算位模式、F32 位保留、非有限拒绝、76 项 header 布局、三成员 ZIP/NPY、来源 pin、错误文件、EOF/close 注入与非空 trace。7 个返回是 helper 正例；完整 `extract_layernorm` 与 `acquire_new_kl_parameters` 的真实成功覆盖仍为 0。模型调用、真实参数读取、旧 NPZ 解码及旧 suite 重放均为 0。

独立审阅发现 V1 包装器在 Popen 已尝试但未返回句柄时的完整成本误记。V1 保留且从未执行。V1R1 在该分支保留 unknown/null，并明确 parent cleanup CPU 的归属。该补丁经过独立静态审阅；本次成功运行没有注入 Popen 启动失败，因此不把正常通过冒充该异常路径的实测。

## 2. 异步 Hepta Neuron 物理下界

`async_physical_bound/ASYNC_PHYSICAL_BOUND_V1_ZH.md` 对固定同版强凸二次目标、仿射保护及可选物理球推导

\[
L=J(x)+\nu^\top(K^\top x-b)-\sum_j\epsilon_j|\nu_j|
  -\frac{\|\nabla J(x)+K\nu\|^2}{2\mu}.
\]

它给全局目标下界；只有实际可行候选才能由差距给出最优性和距离上界。跨节点残差必须先求和再平方；稿中保留两个节点的精确反例，说明直接累加本地平方会产生错误下界。陈旧消息的梯度、目标和配对误差均有显式包围位置。

独立 peer 审阅原稿后，已补明约束列必须唯一且完整分片、`sum K_i nu_i = K nu`，以及受约束最优点的变分条件。原稿、修订差异和 peer 身份均保留。本批没有把该推导声明为分布式运行、通信压缩或性能测量。

## 3. a37 独立复核与未来生命周期提案

`a37_source_dual_peer/` 审阅固定提交 `a37ba1f7efaf38a2def20e82a9307803f1d27209`，本批没有重放其 472 对控制。其小问题结果不能等同于 768 维实际模型编辑。

`lambda_prob = 0` 的概率投影，与固定 D 后最小范数提升的强凸二次目标，是不同优化问题。澄清稿保留这一对象区别，不能据概率正则为零否定后续提升的强凸性。

`source_dual_future_operator_source_only/` 修订迟到终态与 Popen 后清理覆盖问题；它只提供未来生命周期 API，没有 driver、实际请求或资格执行。它没有重跑旧入口，也不改变既有实际回执。

## 4. 运行时观察与仍待闭合项

PR 766 的两项 Rust 验证、原生路径、完整流水线路径及两者汇总门均报告 success。原 Worker custody gate 仍报告 failure；本批没有合并、部署或修改 guard。时间戳保留提供方原始 UTC，不将其改写为用户本地日期。

Colab 两项直接导入已成功，25 条适用基础依赖声明与已观察发行包清单相符；正常 Backend 构造的缺失模块名仍未知。新增只读观察确定 Python 3.14 的 stdlib、dynload、sysconfig 与 tarfile 定位路径；没有验证对应内容或执行 tarfile。正常计划入口的进一步诊断另行准备，本批没有执行新的科学模型任务。

仍待实际闭合：正常 Colab Backend；新 KL 科学执行与独立数组审计；真实新 KL 行和原 checkpoint 的参数取得；实际全前缀包络及 native 数值误差；多运营商分布式执行与端到端成本。旧 HIA source job 保持 UNKNOWN，未重放、取消、释放或探测。

`PUBLIC_SOURCE_MANIFEST_V1.json` 绑定本批所有公开文件的字节、SHA256 与 Git blob 身份。完整私有运行记录保存在 Library，不包含在此公开目录。
