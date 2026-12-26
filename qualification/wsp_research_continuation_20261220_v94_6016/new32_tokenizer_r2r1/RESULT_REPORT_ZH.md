# 新 32 实体：R2R1 tokenizer 资格完成

## 实际结果与边界

独立 CPU 环境的唯一恢复作业已权威 exit 0，PIP、PIP_CHECK、TOKENIZER 三个子进程均 exit 0，完整输出耐久。Qwen2TokenizerFast 实际完成 **462 started / 462 returned**，覆盖固定 32 个实体、33 个接受答案别名和六种格式。没有丢行、改变提示或别名，也没有修改评分、E3 或 Adam 端点。目标模型、编辑器、候选生成与训练调用均为 0。[实际结果](ACTUAL_TOKENIZER_QUALIFICATION.json)

这是 tokenizer 输入合同资格。新 32 实体的 parent / E3 / Adam_C82 三臂质量实验尚未执行；成功的 CPU 资格不能证明 GPU producer 等同或端点质量提高。GPU worker 必须在第一次目标 forward 之前重现这份完整 tokenizer view。科学预算仍为固定 224 forward、600 秒云预算、30 个产物。

## 固定六格式

| 格式 | 最短 prompt tokens | 最长 prompt tokens | 实体数 |
|---|---:|---:|---:|
| train | 6 | 14 | 32 |
| qa | 6 | 14 | 32 |
| arrow | 2 | 11 | 32 |
| word_answer | 6 | 14 | 32 |
| capital_field | 7 | 15 | 32 |
| capital_instruction | 9 | 17 | 32 |

462 次调用由 192 次 prompt encode、66 次答案 encode（33 个答案分别无空格/前置空格）、198 次 prompt＋answer 边界 encode 和 6 次左侧 padding 的批量 encode 组成。198 项边界全部保持原 prompt token 前缀；答案 suffix 最长 6 tokens，未超过冻结的 8-token 上界。所有批量 left padding、attention mask 和末位 mask 通过原合同。

实体选择仍使用冻结的条件修订池，按 M49 顺序取前 32，排除已记录的完整 160 实体曝光集合。“新”只表示不在这份记录到的曝光集合；不证明模型预训练未见，也不证明所有未记录人类/agent 历史未见。没有通过此次资格重新选行、选格式或选候选。

## 只恢复缺少后缀

本次复用 23 个完整对象，共 39,010,997 字节；复制两个保留的 partial 前缀，共 8,388,608 字节。固定官方对象的强 ETag、If-Match 与条件 Range 全部验证，只有缺失后缀被下载：实际 **2 HEAD、2 GET、2 redirect、6,381,688 字节 body**，最终全文件 SHA 匹配原冻结对象。

| 对象 | 保留前缀 | 新后缀 | 完整字节 |
|---|---:|---:|---:|
| Transformers 4.57.3 wheel | 6,291,456 | 5,702,007 | 11,993,463 |
| 固定 Qwen revision vocab.json | 2,097,152 | 679,681 | 2,776,833 |

19 个 wheel 的精确归档 SHA、版本、无目标框架依赖闭包和实际 pip 报告一致；6 个 tokenizer 对象仍绑定原 Qwen revision。没有下载或加载模型权重。实际加载模块清单含 514 个文件、37,765,979 字节哈希输入。stderr 中关于该 tokenizer-only 环境未发现 PyTorch/TF/Flax 的提示原样保留。

专属 stage 的 8 文件、199,919 字节全部 create-only 提交并逐字读回。13 个原始工件、512,498 字节与控制器完整 549 字节 stdout、空 stderr 全部保留。两笔只读 SSH 断连回执也保留；缺失区间经原 immutable version 串行取回，没有重跑 setup 或 tokenizer。[完整性投影](RETENTION_PUBLIC_PROJECTION.json)

## 失败没有被成功覆盖

首轮环境准备在单对象合作式时间门失败，已下载 24,657,488 字节，15 GET started、13 completed；venv、pip、tokenizer 均未启动。原失败 namespace、partial、日志和 controller 终态保留。

第一版本地导入保护夹具是 7 pass / 1 error：它在缩窄 sys.path 后触发标准库缓存清理的懒导入，csv 因此不可见。修订只把缓存清理移到路径隔离前，并使用新输出身份；八个 test 方法的 AST 完全不变，生产 worker/spec/运输请求/科学源不变。第二版唯一执行 8/8 pass。[夹具最小差分](FIXTURE_R2_ONLY.diff)

| 阶段 | 实际 CPU 记录 | 实际 wall 记录 | 结果 |
|---|---:|---:|---|
| 首次下载准备 | parent 1.862434 s，child 0 s | 153.119136 s through fsync | exit 2；0 tokenizer |
| 第一次有限夹具 | 0.071784 s | 0.080828 s through fsync | 7 pass / 1 error |
| 第二次有限夹具 | 0.060566 s | 0.064264 s through fsync | 8 pass |
| R2R1 恢复及资格 | parent 2.052364 s，waited children 7.944815 s | 24.023652 s through fsync | exit 0；462/462 |

tokenizer 子进程自身报告 CPU 2.909204 秒、through-fsync wall 3.044445 秒；其 CPU 已包括在 waited-child CPU 中，不再重复相加。两次准备累计 **17 GET started / 15 completed、2 HEAD、8 redirect、31,039,176 字节 body**。两次 setup 与两次夹具的记录进程 CPU 分项之和为 **11.991962569 秒**。[完整累计成本](CUMULATIVE_PREPARATION_COSTS.json)

这些是所列进程的计数和活动时间和，不是研究总历时，亦不覆盖外部控制/SSH、工件回收或更早元数据发现。没有把传输、安装或资格准备冒充 GPU 模型实验，没有据此声称等总发现成本优势。

## 后继数据绑定

新 binder 已在根审后唯一执行成功，固定实际成功 admission（84,231 字节）、controller、R2R1 spec 与来源，同时绑定首下载失败和两次夹具成本；旧失败 V1 binder 原字保留。实际生成 CLOUD 520,624 字节、SHA a98401ce11401011210bc5c19afa53cf792d13f987aae126ea21e706bc9e9e99；CONFIG 397,700 字节、SHA c8736e09ab85cde4c3be10d5886693086c89dd84ec05bc084b5bee7318088743。13 输入、8 科学模块、30 产物与原协议逐字/对象核对通过，绑定过程 0 target / tokenizer 调用。

正常资源评估与实际计划是下一道门。这里没有声称 GPU 已分配、三臂质量已完成或任何 blocker 全部闭合。不得沿用旧 ready 快照，亦不得占用其他任务的 runtime/lease。完整第三方文档、pip 元数据、端点参数、原 token 数组、账户路径与控制请求留在私有证据；公开投影仅给身份、范围和实际验证结果。
