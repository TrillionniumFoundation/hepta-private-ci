# Private V2：同一事件正常新 attempt 的静态兼容性

本次仅逐字读取实际失败事件 b8ed08e6391c7ab893523d3fba9639a4af8be088 的 workflow、RUN 和完整 helper；没有重发、取消、运行候选或改变 refs。
结论：当前冻结 helper 明确只接受 attempt 1，正常 GitHub attempt 2 不满足原合同。

## 精确来源

- helper：4465495754912bb02e97d955691465f0600c58b6；421行，30625B，SHA256 5d8b8d4f040f6438005b1cc7d27d00989e6897a392b3e992e4b1dede3ca5fa33。
- workflow：effe7f0f4e00f0afb3732b0f427280df1867e559；114行，4741B，SHA256 55008e1f2e96c7497fcbdaea06e1fb52d7b8fcc9624b4660000c799c91a60be9。
- RUN：1c585622367e103bdf8d948a1ebd194a09355ae3；21941B，SHA256 4c351af752483ac7da9c0587e2d0801220ec79c690ed0308a99bf8e16915a5cc。
- 产品 source 仍为 8c4bc467385f24206fce64d2c05f9e4b4758f16b，tree 14ce29df470d5c07352d0cdb875ffe1744d0fd5b；base 2bc2d45fb1d138c76a51160e2e8d8b911242f66b。

## 实际硬门

helper 的环境准入同时要求 repository、push event、research branch 和 `GITHUB_RUN_ATTEMPT == "1"`，失败错误为 `single original push event`。
此检查位于实际 helper/config/源针逐件读取之后、工具版本命令与产品 build/test/fix/fmt之前。
因此即使 attempt 2 的两次 checkout 都成功，且产品、68针、工具链和资源完全相同，该 helper 仍会拒绝；不能把旧 ZIP 只有 checkout 失败解释成新 attempt 自动可行。

workflow 自身没有 attempt==1 的 if 条件。
它按 github.sha 取得工程事件，固定产品 source，artifact 名含 run_id 和 run_attempt，并使用 overwrite:false。
这些设计能区分未来平台原件，但不取消 helper 中的 attempt 硬门。
workflow 的 90 分钟 job、79 分钟 gate、helper 的4500秒命令窗以及1800/1800/600/120秒四阶段预算均未改。

本轮只核静态兼容性，不调用 GitHub rerun API，不尝试环境变量覆盖，不改 helper、RUN 或 self-pins。
当前结果不能通过对原 attempt 的重新命名、改写原 receipt 或绕开环境检查获得成功。
若 ROOT 决定另建明确的工程执行合同，应保留新工程身份与原 attempt 1 的完整失败历史，产品 source/测试范围与资源是否保持仍需按新合同独立审核。
当前 source 没有因这次网络失败取得编译、测试或格式化资格。

## 原 attempt 的依据

原 run 50367523849 / job 155385454837 / attempt 1 的三次 checkout action 内部 fetch 全为 github.com:443 连接失败、exit128。
完整原880B ZIP、21166B log 与全部三个成员已保存并核CRC/SHA；与上述静态结论分账。
本次检查不推断网络失败持续，也不预测未来新合同的编译或测试结果。
