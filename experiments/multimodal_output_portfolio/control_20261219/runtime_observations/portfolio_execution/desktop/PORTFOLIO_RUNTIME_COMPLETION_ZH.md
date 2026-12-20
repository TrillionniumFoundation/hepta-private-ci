# Portfolio 私有环境恢复与首次执行结果

本报告汇总原始回执，不执行新的科学计算。日期按 America/New_York 为 2026-12-19；原件中的 UTC 时间保持不变。

## 环境恢复

原 V1 环境任务 `desktop / 1a290f42cef-774e-a629` 已知失败：创建独立 venv 成功，pip 下载 NumPy 阶段达到 180 秒限额，helper 返回 1。该次没有启动 Portfolio 科学子进程。原回执、下载输出和独立目录均保留在 `environment_attempt_001/`，没有把失败改写为成功。

V2 使用运营冻结 `ab96da3219c1ff138423da61da8fda31ef1ae8ee` 的两件原源码。运营准备任务 `1a2913091d8-774e-a8ec` 成功并逐字节核对冻结 Git 对象；环境任务 `desktop / 1a29131b0f2-774e-a8fe` 正常终态 succeeded、exit 0、日志完整，无超时或自动重试。

| 完整 wheel | 字节数 | SHA256 |
| --- | ---: | --- |
| NumPy 2.3.5，cp312 Linux x86_64 | 16,606,086 | `0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28` |
| SciPy 1.16.3，cp312 Linux x86_64 | 35,676,692 | `72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1` |

两个完整文件在同一个 180 秒下载阶段内完成：各约 66.993 秒、110.303 秒。下载长度及 SHA 核对后，使用离线、要求固定哈希的 pip 安装；pip check 和只读 import probe 都返回 0。环境总墙时 202.507 秒，实际 Python 3.12.3 / pip 24.0 / NumPy 2.3.5 / SciPy 1.16.3。新独立 venv 的解释器 SHA 为 `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`。该 probe 原生线程为 1，solver 调用和模型 forward 均为 0。原 Torch 环境没有修改。

原始安装报告及五阶段全部 stdout/stderr、下载清单、请求和权威终态均在 `environment_attempt_002/`。日志内容同时收入 JSON，避免版本控制忽略 `.log` 后丢失原文。

## 首次科学执行

科学源码仍冻结于 `7ea0c36bad9d9b03d8369236a8f0a104df85f22c`；四件源码和七件输入均经过远端 Git 字节核同，以及本地独立 Git blob / 长度 / SHA 复核。准备任务为 `desktop / 1a29135fb23-774e-a931`。有界 launcher SHA 为 `c290d7447590fad399f3ba8b7299f611610d7ab6e4a5161b2547fdc3b730eeb5`，对应已审阅运营冻结 `7ae214aeb53d400efda7add9a4b41f041d3ac408`。

唯一首次科学任务为 `desktop / 1a29137a904-774e-a946`，稳定 key 为 `ndu-3179-portfolio-desktop-science-7ea0c36b-20261219-v1`，请求摘要为 `9276eb77b54a731f86ef3dc50b4aefc663166102f410c615a45f5512938084a3`。权威终态 succeeded / exit 0，科学子进程返回 0，没有超时、取消或自动重试。

科学子进程整体有独立 300 秒期限，外层 330 秒；实际 cgroup 为 2 GiB 与 `cpu.max = 100000 100000`。包含启动、导入和源码检查的子进程等待墙时 7.535 秒；runner 科学区间墙时 5.621943 秒、CPU 5.549368 秒。子进程原生线程 1→1，峰值 RSS 86,328 KiB。

| 原结果范围 | 实际记录 |
| --- | ---: |
| 完整上下文 × objective profile | 128 × 2 |
| 入选 / 拒绝组合 | 16 / 240 |
| 实际生成完整 episode | 131,072 |
| 由独立标量路径解释器逐条复核 | 131,072，全部一致 |
| 入选组合精确总体质量约束违例 | 0 |
| 实际抽样失败 episode | 10,924 |
| 出现严格正整数舍入代价的组合 | 12 |
| 预声明舍入 fixture | 180 |
| 含完整整数 oracle 的 fixture / 枚举整数计数 | 150 / 9,210 |

这里的“质量约束违例为 0”表示入选组合在固定有限模型的精确总体失败率没有超过 1/10。它不表示随机 episode 全部成功。16 个组合的精确总体失败率范围为 0.0593670059–0.0906885691；实际抽样失败率范围为 0.0539550781–0.0960693359。最大失败率绝对抽样误差约 0.0074543617。所有实际失败及误差都保留，没有因结果重新选择随机种子或重采样。

编译后校准失败界、精确总体失败率与实际抽样失败率是不同记录。`POST_RUN_OBSERVATIONS.json` 按 16 个组合分别列出三者，保留原结果摘要；没有重新执行模拟。

两个预声明反例均保留：同一根分量必须贯穿完整 episode；以及向最近整数舍入可使失败率达到 9/80 而超过 1/10，向低失败端点取 floor 的对应值为 3/40。

## 原件身份与范围

原结果保存为 `control_20261219/portfolio_execution/execution_attempt_001.json.gz`，34,408 字节，SHA `b60bf79225f537782aa95da72eb9ab7ab582b2b02dcace6a0df08477414f8eee`；解压后 247,570 字节，SHA `38f2b9179db75cf7c0bedabfeca1d1e94be71186005aaeaf2b027ce3009c628b`。`EXECUTION_ATTEMPTS.json` 保留原始完整字节，只有一次 complete 科学 attempt。所有资源与过程回执位于 `scientific_attempt_001/`。

这次验证固定有限模型中的整数根组合、风险保持的舍入、完整 episode 执行和独立重放。模型训练更新为 0，真实媒体生成为 false，Python sampler 实际 HIA 调用为 0。它没有证明全模态神经模型训练成功，也没有把其他 HIA 实验并入这次执行。

此前两次 ROG 源码准备的未来执行封锁及历史执行未知记录保持原状；本次明确使用独立 desktop 目录与身份。科学任务终态后已向 generation_design 交还 desktop 重计算窗口。没有为回收证据再次执行科学或测试。
