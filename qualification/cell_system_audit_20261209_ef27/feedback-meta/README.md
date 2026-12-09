# 新反馈预算元改进：冻结输入、负结果与事后诊断

本目录保存一次实际 Kaggle 研究的完整压缩原件、冻结源和协议、两份事前只读核验器及结果，以及明确标为事后的诊断。结论是按事前门关闭当前候选：`M0=M1=M2=(0,0,0)`，M2 在三个登记 family 的全部有限轨迹上都与普通七候选 grid 相同。核验通过证明结果与原件一致，不表示候选取得了元改进。

## 原件与复核入口

`kaggle-evidence.tar.gz`：639050 字节，SHA256
`c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d`。
原 tar 保留 1513 个成员、894 个常规文件。这里只额外展开少量 `original-records`，没有重新复制所有 vendor、fixture Git 仓库或收集到的 895 个 payload。

可在新的临时目录解包原件，然后只读复核。下列命令不启动 owner 或原 scientific job：

```sh
mkdir /tmp/hepta-feedback-original-review
tar -xzf kaggle-evidence.tar.gz -C /tmp/hepta-feedback-original-review
python3 verify_feedback_evidence.py /tmp/hepta-feedback-original-review/feedback_budget_output
python3 verify_feedback_bindings.py /tmp/hepta-feedback-original-review/feedback_budget_output
```

第一核验器完成 35410 项，第二核验器完成 9810 项，合计 45220 项、零失败。实际 source job SHA 为 `8bfa8f25d53cbf7762240905ac8d0394afcfc51f74e8538b9a33531eb7d1a0b0`，launcher SHA 为 `3a7910c8cb27aa40ba3550280f4d877eb84ae3599c10c50d3f6206a22aae1278`。
冻结 `feedback_protocol.json` 的原始字节 SHA 为 `f86ce37262ef5320b59756a35799c671ee50b5f5ac45268646ae026086a3175c`；规范 JSON SHA `dd8ca728f42897639617e05fef7623f06f3f9b77de1d5e797115a225d20ed583` 指相同对象的另一种编码。

实际执行为 450 次 owner 操作、90 次 Git fixture setup；1934 次已有 receipt 回放没有新增 owner 操作。每个策略的 120 个 permutation 属完整有限枚举，不是 120 个新真实任务。独立确认性科学样本、关闭候选后的确认任务/owner 调用均为 **0**。原件保持该负结果。

## 版本与结论边界

- `unexecuted_v1_feedback` 是首跑前被替换的版本。其 `STATUS.json` 明确 transferred=false、executed=false；该版本的研究执行数为 **0**，不能加入实测次数。
- 冻结 v2 protocol、build revision、原件 `REGISTRATION.json` 与事前核验器 build 记录互相绑定。此前未执行版本的规则修订没有看过研究结果。
- `posthoc/` 中的 plateau 诊断、脚本及下一轮必要条件是在看到结果后产生的，只对已存记录作有理数运算。**posthoc 不是预注册，也不是新确认集或已执行的新研究。** 后续候选尚未执行，新增任务数为 **0**。
- `KAGGLE-INDEPENDENT-REVIEW.zh-CN.md` 是本次观测的结果分析；`THEORY_LIMITS.zh-CN.md` 限定有限信息/行动/horizon 下的理论范围。不能把有限 Bellman 界解释为一般 RSI 不可能。
- 三个 family 都等价于普通 grid；不能进一步声称它们都等价于同一个固定 VOI/zero/full/Bayes 策略。

最终 provider 日志将同一 job、launcher 与 tar 绑定，含压包 launcher+子进程 CPU 为 20.357339195 秒、wall 为 22.418076893 秒。嵌套 worker/owner CPU 不应再次相加；平台准备、后续 HTML 转换、collect 和传输不在该范围内。

## 收集失败与恢复

同一原任务的 collect 曾超时，随后通过已发布的完整 manifest 缓存恢复接口完成官方验证；科学代码没有重跑。恢复原件和明确的阶段边界在相邻 `../kaggle-collection/`。两次外层 collect runner 的原始失败日志尚未定位；现有诊断和 partial manifest 明确保留这一缺口，不把转述写成原始 stdout。

`COPY_MANIFEST.json` 逐路径记录本目录所有文件的长度、SHA256 和来源。完整原始 tar 与复制源均未修改。目录内容不授予 CI、merge、adoption 或 RSI 成立权限。
