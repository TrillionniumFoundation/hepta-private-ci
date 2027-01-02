# Poll23 原始运行与保存件复核

固定源父提交 1cfbaa6df01ff3dab9c51d14e79efe372c623959；唯一 marker 提交 2e79f8cad6d62affbb1c4f23e4dc02b9dcc209d7。
原 GitHub run=53263857037，attempt=1，job=164948726050。原 owner 与 worker 均返回0，四个原始输出流均观察到EOF且长度/摘要一致，外层观察到所属过程结束。

| 固定菜单中的原始调用 | 实际计数 |
|---|---:|
| 测试方法 | 23 |
| 控制器构造尝试 | 33 |
| 适配器进入 | 48 |
| 核心完整返回 | 45 |
| UNKNOWN 保留 | 1 |
| 适配器预期拒绝 | 2 |
| 合成 owner CAS | 5 |
| 合成只读 reconciliation | 1 |
| 物理 owner CAS | 0 |

所有方法各进入一次，qualification.status=COMPLETE，retention_errors为空。这些是控制资格结果，模型、HIA、生产权重写入没有在这个菜单中执行。

## 完整原件

原 artifact=18452087911。ZIP长度14,149,989B，SHA256=e98ddd7118611a2786f6a5daafd9ad899a725b98e6ca2bcaefde2ed620b955cd。
ZIP的300成员全部取回，展开14,102,925B，其中task/actual/下254原始文件。全部CRC、逐件长度/SHA256及原归档摘要均核对通过。
ORIGINAL_MEMBERS.csv逐行转写完整原census；完整原ZIP、census和所有核对条目由ORIGINAL_ARTIFACTS.json给出持久Library身份。

controller00的FINAL=730,901B；controller32的FINAL=2,838,501B，超过旧1MiB上限、位于已审4MiB上限内。33个FINAL均完整保存，证明本次留存上限修正解决了实际菜单的留存缺口。
14件运行源码及Python文件before/after一致；8件CI控制源码before/after一致。原解释器为CPython3.12.16，实际身份在ZIP中保存。

## 独立读取与范围

verify_saved_poll23.py只读原ZIP，不导入候选源码。原一次读取返回0，1,265项检查全部通过，包括冻结请求/marker、写入回执、两层census、23方法、48调用、33FINAL及owner观察。
1,265是核对条目数，不是新增实验数；此次读取没有重跑qualification、模型、HIA或owner CAS。先前对原目录结构的错误猜测留在POLL23_READONLY_INSPECTION_HISTORY.json，正确路径是calls/。

执行环境后来重连、临时目录清空；以上原件在断线前已全部进入Library，并核完原字节及全部返回xattr。后续只取回census及原join报告制作索引，没有重启任务。
本项闭合固定Poll23菜单的实际控制资格与完整留存。真实模型law、实际结算费用、独立evaluator及生产CURRENT/next-use接线继续各自验证，合成CAS结果不替代这些事实。

## 原始来源

- [原运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53263857037)
- [原job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53263857037/job/164948726050)
- [原marker](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2e79f8cad6d62affbb1c4f23e4dc02b9dcc209d7)
- 原ZIP、job log、census、join、工具读回、读取历史和reader的完整版本：ORIGINAL_ARTIFACTS.json。
