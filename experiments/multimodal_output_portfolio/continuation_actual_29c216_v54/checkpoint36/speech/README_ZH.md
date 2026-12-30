# 语音初态终端弱信号：原件审阅与有界后继

固定 main：`2b59076f64d65e5068fddbbae5590b07c517368f`。本包独立审阅八项原语音 `WEAK_SIGNAL_UNRESOLVED`，保留原失败、固定输入和阈值。

先读 `REVIEW_ZH.md`；公式与范围在 `THEORY_ZH.md`；后继调用和资源合同在 `QUALIFICATION_DESIGN_ZH.md`。

## 已实际完成

- 固定目录全部 136 件公开原字、6,115,670 字节，Git SHA/长度/SHA256 全核。
- 299 项保存标量/原门/范数比检查；另核 16 complete 端点与八对原记录/私有 payload pin 的连接。没有模型、Tensor 解码、AD、根或新科学调用。
- 全部语音原终态仍 weak，原 scientific_passed=false。四项 bias numerical agreement 为真也不能跨过原分辨率门。

## 已冻结源码但未执行

- `source/saved_difference_bounds.py`：对原保存 y 词的新有理标量差包围。
- `source/verify_difference_bounds.py`：独立平方/区间关系验证，不导入构造器或 isqrt。
- `source/RUN_SAVED_DIAGNOSTIC.py`：固定八对、create-only、前后完整身份、资源与失败前缀。
- `source/renewal_partial.py`：未来完整 cache/外部 seed 输入的固定系数回传；本次 scalar runner 不调用它。

四文件均仅静读/AST，未 import 或调用。未来 normal 与 root review 在 `controls/`，全 flags=false、actual=null；CPU、review SHA、实际安装/输入位置尚待 root 审阅填入。不是已批准任务。

## 仍缺的原数据

完整53件语音Tensor合计65,648,546字节，原PCM/checkpoint正文也未在此公开副本中。`PRIVATE_DATA_READBACK_REQUEST.json`给固定pin及最小14件调查集合。没有把这些历史descriptor当成当前远端存在证明。原base输出未存完整逐帧rate/外部stackseed，所以某些递推归因需要未来明确的新捕获；不能伪装成旧保存读回。

`originals/`保留固定目录全文；`tools/`保留112个补取Git正文的完整工具回执；24件由已核main审计原字复用。`MISSING_PUBLIC_BLOBS.json`是恢复前缺件清单的历史原件；当前覆盖以`PUBLIC_ORIGINALS_FULL_READBACK.json`为准。`READSET.json`明确全文语义读取与纯字节/结构覆盖，不把136文件搬运称为全部语义审核。

这不是降低阈值的修复包，也不是生成质量或训练改善结果。当前选择是先分清保存标量消减、方向投影与长递推信号损失，再决定是否需要新模型profile。
