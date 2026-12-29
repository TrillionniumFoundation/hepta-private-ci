# NDU-only V1 资源说明的独立范围更正 C01

本页绑定冻结源 MF `718f80d7be5caf9564dc1ff820f90e7c1f15c74c76d8151c19688e5f92d49081`；不修改其源码、协议、原件或执行规则。该包尚无候选实际结果。

冻结包中 `RESOURCE_BOUNDS_ZH.md`（3696 B，SHA256 `ddfe8a3d857e2262a8db81259940968db9091f5528eae30a5aa7936ce583573b`）逐字继承 J-priority 父包。它的五 proxy、15N Gram、16-face QP，以及第 4 节“新增词资格／改 key”等叙述，属于父版本的历史说明；不能据此调度 NDU-only 的新 QP 或新词资格。

## 当前矩阵的唯一含义

| 项目 | NDU-only V1 的固定定义 |
|---|---|
| 原始全局列 | 仍完整消费 J、H_T、H_I、H_A、H_V 的十份同点 R 原返回 |
| 用于提案的代理 | 仅 J 的一列 dyadic20；同一个 1/16 步长和实际 F32 落点 |
| Gram / QP | 0 / 0；不构造代理 Gram，不调用方向 QP |
| 精确词斜率 | 五列完整计算并保全；仅原 J 列与实际位移的点积参与过滤 |
| 新词核资格 | 0；已有三同字词核的有限实际资格只作为历史证据 |
| 新提案记录上界 | 393；仍保留原独立硬门 896，不把宽硬门说成实际调用数 |
| 新完整 trial | 过滤通过后至多一个完整 N2；18 bundles / 72 payloads；8 LINEARIZE / 0 VJP |

当前科学矩阵以 `PROTOCOL_ZH.md`、`metadata/FIXED_COUNTS.json`、`metadata/RESOURCES.json` 及实际四变化模块为准。这三份正文／元数据的 SHA256 分别为：

- `37fe2e53eccdee6b7404497af7eefb3614d6b7d59a94030001d00fc36d170742`
- `ba869abe062af1b5eda5dd8828a37137385a61be300e35657db4f7abbbcdca7c`
- `b733858765381674d406d5e3b0c5dec506887793c37fc3e2ca60854e953a32c3`

旧文的五代理／Gram／QP 数量只可作未收紧的保守算术上界，不是新臂的必执行项、实际计数或额外授权。其大数组出现次数等旧小计也不是当前完整保全体积的等号，更不是 RSS 保证。整体 project / trial 时间、CPU、AS、磁盘、保全和绝对终结硬门没有调整。

本更正关闭文案适用范围歧义，不追认科学执行，不改变 J-only 采用条件，也不删除旧 equal-five / J-priority 两臂的四质量下限。
