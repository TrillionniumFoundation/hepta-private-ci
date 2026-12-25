# H12 → 真实 MEM → 下一 H12：已完成的有限闭环资格

本片已完成一次真实资格及独立原件复核。公开 HIA 规划输出进入原 CJ04 MEM owner，下一阶段从前一次实际提交的 first/latest 状态形成 H12 输入。完整结果见 `RESULTS_ZH.md`；执行前合同和预登记案例保留原字节，其计划次数不构成另一轮执行。

普通 Rust example 单元门为4/4通过；唯一科学执行 job `1a2a3a00847-d253-14129` 实际耗时60.333492607秒，完成40次f0、2次Core VM。H12是2次slot激活加8次episode规划；MEM原始完成30次，父进程正常收到29次。六个独立冷读进程均为0新native，完整state/receipt/journal/witness一致，slot最终0 active lease。

正向路径实际执行 WRITE→HOLD→RESET，三次决策提交，决策MEM调用为5/2/4；每个独立owner的两次setup READ另计。声明折扣目标7/500不包含setup、H12、激活、IPC等全部成本。超时保留父回复未知，没有重派；提交后过期保留revision2、receipt与成本，并拒绝及时成功声明。超时不会回滚真实提交。

## 实现和来源

普通入口是 `codex-rs/hepta-neuron/examples/mem_horizon_loop.rs`，共七个Rust文件；独立helper为 `scripts/hepta_cells/hia_mem_horizon_bridge.py`。本研究分支的 `FINAL_SOURCE.tar.gz` 保存完整29文件，包含宿主实现。实际宿主源码进入fix分支的提交与研究证据发布分开记录，压缩包发布不等于默认产品安装。

H12使用公开direct compiler三借用完整u64返回接口；MEM保留原B3产物独立u32和68/88/68 ABI。来源、完整编译产物和旧回执见 `REFERENCE_PINS.json`、`reference_evidence/`。默认scalar服务和生产Agentd/scorer未由此研究例子改变。

执行前27源清单是 `b482b7236fd64e5bf858102f8feef21914589ddc5403a1c1f78a7d8a8e152da6`；普通ELF为18,183,000 B，SHA-256 `8c8e8973cfee6171b94be84be1c9d3807e17545cdaef9a4f3b9b54a00d1d563a`。483个执行期源身份条目前后一致。

## 完整原件

原包 `ORIGINAL_EVIDENCE_V1.tar.gz` 为12,421,199 B、2,051成员，SHA-256 `9219b656c268c8419ac245f1977dc5ec7efd4e7742a12f6a54f75fe2052c6d51`。Git保存24个连续原字节片 `ORIGINAL_EVIDENCE_V1.part000.bin` 至 `part023.bin`。按 `ORIGINAL_EVIDENCE_PARTS_V1.json` 的顺序、offset和长度直接拼接，并核每片及整包SHA-256即可还原；未重新打包原tar或产生新实验。

| 文件 | 内容与完整身份 |
| --- | --- |
| 原包24片 | 原ELF、27源、22引用、431个compiler源/资源、全部命令/lease/IPC/journal/witness/material/receipt |
| `FORMATTING_EVIDENCE.tar.gz` | 996,013 B、207成员；SHA-256 `ca45c93ed37c9c774d59de6abaa7e7a7d343482db88faf0f47a4081134c0d572` |
| `FINAL_SOURCE.tar.gz` | 完整29文件最终格式快照；SHA-256 `fab75727f61fed69a2e4e478800196ddf3767c4f202801104717efd0baecda2b` |
| `FORMATTED_SOURCE_SNAPSHOT.json` | 上述29文件逐项身份；SHA-256 `463474dcaa48506c6b5e5bc2e7f8042eda7766064e6947b4c092de017c4ecec2` |
| `ROOT_ARTIFACT_REVIEW_V1.json` | 完整包、483源项、帧、状态、成本及冷读的独立原件复核；0新科学执行 |
| `ROOT_REVIEW_EVIDENCE.tar.gz` | 原checker、root结果、原交付记录及执行前README |

格式原包同样按 `FORMATTING_EVIDENCE_PARTS_V1.json` 保存为两个连续字节片，拼接后得到表中原始 `FORMATTING_EVIDENCE.tar.gz`。分片没有改变完整归档身份。

本README是资格完成后的导航更新。原29文件快照里的README仍为执行前说明，原清单不被导航更新覆盖；其余最终可执行源码和科学记录不变。

## 格式与剩余工作

原scoped `just fix`、`just fmt`、`git diff --check` 均实际退出0。fix未改文件，fmt改七个Rust与bridge，相关四个Python AST相同；没有格式后测试或科学重跑。三个research Python未被仓库formatter选中，不能另称它们lint通过。保留新例子完整96B帧检查后固定8B解码的 `expect_used` 警告，以及原CJ04的 `large_enum_variant` 警告。

首次收尾在sparse cone的intent-to-add处失败，尚未运行fix/fmt；原错误和随后显式 `--sparse` 修正均保存。此片证明有限案例的实际因果连接、拒绝、未知结果保留与冷恢复。仍需独立任务全成本优势、生产scorer/provider、规划记录与owner提交的跨域完成合同及联合分化采用流程；尚无自主RSI结论。
