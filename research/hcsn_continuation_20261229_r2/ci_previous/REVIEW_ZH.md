# 先前八模块 CI 的终态与输入身份回读

2026-12-29 20:55（America/New_York）完成原 artifact 与输入身份核对。
先前仍在排队的 [GitHub Actions 52490923799](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52490923799)
现已读取到 **completed/success**，job `162388571644` 与 artifact 上传均成功。
这是对原作业的只读收集，没有重新启动相同科学网格。

## 原始身份

| 项目 | 固定值 |
|---|---|
| 源提交 | `67d1d8a964d60d55c5470eb892e291830b723748` |
| artifact ID | `18131757996` |
| artifact 名称 | `hcsn-numerical-results` |
| 原 ZIP 长度 | 376,327 字节 |
| 原 ZIP SHA256 | `cdd597014bdb47855e67074d812c00deca55f6b679a3fcc3bb30d0b3e7b319e5` |
| 科学汇总 schema | `hepta.hcsn.cpu-qualification.20261229.v3` |

GitHub 返回的下载对象已保存为同目录
`hcsn_eight_module_ci_52490923799.zip`；其摘要与提供方摘要相同。
原 `SUMMARY.json` 在 ZIP 中保留，不在仓库另存一份相同的大型 JSON。
`SOURCE_READBACK.json` 记录从固定源提交逐项取回的 26 个输入；
每项重新计算 Git blob SHA1 与文件 SHA256，**26/26 与执行汇总一致**。

## 实际环境与范围

实际为 CPU，Python 3.12.16、NumPy 2.2.6、SciPy 1.15.3、
Torch 2.7.1+cpu、mpmath 1.3.0，`cuda_available=false`。
八个 section 的 `passed` 均为 true；汇总科学主体耗时 12.821651761 秒。

| section | 原始结果 |
|---|---|
| Torch 长 duration | 4 项通过 |
| 静态 HX → renewal | 通过，保留值、Jacobian、状态与域检查 |
| theta 正谱记忆 R5 | 42 项通过 |
| 固定 HX readout | 通过，含可达编辑与拒绝例 |
| opposed call/put 极性 | 通过，含独立矩阵参考及负对照 |
| 正权重解析编译 R2 | 41 项通过 |
| 分段 renewal count risk | 1,550 项通过 |
| 正权重 Q48 聚合 | 195 项通过 |

该终态关闭了上一轮“八模块集成尚未收集”的 blocker。它没有包含
本轮新增的四状态联合反馈、逆稳定时钟、真实 HX/theta 文本训练或
HIA mac32 native；这些工作分别记录其源码与执行身份。旧失败 CI、
跨环境修复和原排队观察仍保留，不能用本次成功覆盖其历史。
