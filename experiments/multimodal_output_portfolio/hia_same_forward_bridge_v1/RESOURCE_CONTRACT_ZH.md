# 固定新菜单、工作与保留合同

**当前 SOURCE_ONLY，所有新用例 UNRUN。** 八节点固定于 `FIXED_MENU.json`，27 个 contract 函数固定于 `contract_cases.py::CASES`。不按结果删例、换 seed、改 law、择优输出或调阈值。

## 可执行次数

- 5 个已有实际 ELF image load：MXCSR helper、residual、slope、scale7、checked division；新 compile/assemble/emit/verify/catalog 写入均为0。
- 8 个新 mixed-native root，每个最多65 residual、64 Newton updates。
- 8 个同 forward backward，每个恰1 slope、1 checked division，scale7 次数为 `3*ceil(n/7)+n+3`。
- 原 Python root 对照8次、局部 moment helper 对照8次；不执行其原科学菜单，不做FD/整数oracle/模型/Torch。
- 全部完成时 scale7 恰71；令 I 为八根实际 update 总数，四叶实际调用为 residual `8+I`、slope `8+I`、division `8+I`、scale7 `71`，总 `95+3I`。每次 intent 与 entered/returned 分别记，异常不能把已开始次数藏掉。
- 单根的有限分支理论上界给总1631调用；本次全局实际 native cap 固定1024，耗尽即失败并保留前缀，不承诺所有 admissible 输入都在此资源内收敛，不扩 cap 来完成菜单。
- MXCSR get/set/mask、mprotect 和 image loads 是独立实际 counters，不冒称包含在95公式中。根对照与host witnesses的 libm 调用明确属于 host，不计作 HIA实现。

## 同一个工作端口

实际 NodeOwner 预费公式（结构费率，不是 CPU/指令证明）为：

`forward(n) = 128+64*n+64*65+65536+(n+2)*524288`。

`backward(n) = 128+64*n+2*524288+16*(2+3*ceil(n/7)+n+3)`。

资格的原 root 对照另在同 meter 预收 `128+64*65`，局部 VJP 对照另预收 `128+128*n`，不能只计算 native 一边。八个固定 n 为1,2,2,8,2,2,1,2；全部成功的 node 费为27,826,544，对照费37,888，总27,864,432，低于固定200,000,000。成功 charge 后立即镜像；失败依共享 reject，其他 owner 不能从同端口继续。

contract-only mock 用它自己的显式内存 test port 验规则，没有 native/root/model；不把这27例称为额外真实 NDU 节点或 Rust EpisodeCounter 资格。真实 Python 资格总时间/IO仍受同一个外层 Evidence deadline。

## 不变物理帽

H timeout600s、CPU100%、memory2GiB、nice15；同一起点 work500s；finalization 为 `min(begin+550, now+45)`；H 60s之类旧任务不移来作为本任务预算。512MiB counted reads、16MiB counted writes、journal4096events/8MiB、stdin1MiB、源1.5MiB。所有父目录只读，新 root create-only。计数包括实际bootstrap/输出回读/retained memfd writes；不是 OS/supervisor 全存储审计。

直接系统调用的不可中断时间受外层H限制；Python cooperative deadline不保证硬件 fault 后能保存完整收尾。new owner/source/runtimes 采用原完整前后 pins，不把 memfd maps变化伪成原 maps 字节相等。

## 失败前缀和产物

每个真正调用前先 fsync intent；native完整 status、caller before/after pages、MXCSR 在后验比较之前进入 receipt。`NATIVE_ROWS.json`、`NODE_ATTEMPTS.json`、`INTEGRATION.json`、`CONTRACTS.json`、`JOURNAL.jsonl` 与 `RESULT.json` 保存全部已完成与未完成行。bootstrap自己的源、stdin、freeze、Root acceptance和创建receipt另存。正常 output 回读记录 self-append snapshot 边界与父 Evidence 相同。

普通拒绝不能改输出页；进程截断不保证 row 返回。any first error 停依赖；cleanup继续、later errors不覆盖首错。若source/runtime/image后核拒绝，即使数值已返回仍整体complete=false，不把它改称通过。未知H只观察原job，不新key重放，不将官方未支持结论换标签。
