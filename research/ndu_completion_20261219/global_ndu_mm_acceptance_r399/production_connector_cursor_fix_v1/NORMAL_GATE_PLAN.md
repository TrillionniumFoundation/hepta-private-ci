# Normal gate — NOT EXECUTED
被测源码：完整生产21fc32c5031e17e8f54ac6ea32c5393d0c583869 + 本包2个after源，或Root正式提交后的精确等价完整tree。Root发布时须再次旧before/newabsent守卫；历史其它crate通过不代替本补丁。
1. 在正常可执行环境，以仓库固定Rust1.96.0、当前Cargo.lock和默认features/profile/retries/sandbox运行 just test --locked -p codex-connectors。保完整stdout/stderr、JUnit和前后源码身份；所有新4函数及全部原crate测试均须进入正常门。
2. 若与已授权其它改动合并，先完成同一完整源码目标所需全部TEST；涉及core的安装器已另有full just test合同，不得在先行FIX/FMT后借其它快照的测试闭合。
3. 全部所需TEST通过后才 just fix -p codex-connectors（及该组合合同确实变动的其它scope），最后正常 just fmt；提交后的clean tree格式覆盖应使用已审format.py的--base接口绑定真实变化父21fc，或Root组合合同的真实前像，不改HEAD/index伪造dirty。保全部后处理原件，fix/fmt后不重测。
当前SOURCE_ONLY不执行任何步骤；前门失败保原错误并停止后继门，UNKNOWN只对原身份协调，不新key重放。CI/full suite由Root统一，不再向用户索取已具授权。
