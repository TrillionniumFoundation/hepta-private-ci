# 一次固定严格值评估协议（作者阶段未执行）

1. 固定输入为 `metadata/INPUT_PINS.json` 的8个完整旧原件；只允许同字路径 relocation。SOURCE_MANIFEST 同时 pin 原 model/protocol/records/experiment/solver、smooth reference两篇原文。实际 normal/host身份由root在运行binding另填，不预造。
2. 惰性读取旧22,294,597-byte RETURNS.bin，核11084帧全SHA/EOF、5537请求返回闭合、全typed-word分区及原concatenated raw SHA。不要导入原model或读取新目标。
3. 只选 raw_aware、原48 training identity、初始owner真正receipt、step15更新的after真正receipt。FD的phase也叫initial，所以必须以owner receipt排除。保存492个选定完整原frame的实际列表与字节、原INDEX和其它6小原件。未选定祖先receipt仍指向完整已pin旧stream，不宣称输出包复制了全部旧祖先图。
4. 固定一份coefficient definition：a=RN64(1+rho_word)，有理源值/word差分列，不得执行后换定义。逐行核公共可达域、21节点布局、原特征词、原gross和hard-net Fraction/word关系；两owner的state/terminal/fee输入必须完全相同。
5. 初始化同源ln2一次。48行的21项hard-net exp table各计算一次、两owner共用。按原行序评估initial48行及after48行，再各做J/H等权context CE。每个完整返回先持久化，后做外部计数检查。
6. 固定192bit dyadic，exp 128terms、scale64/6squares，log128terms、同源ln2，cubic每rhs端192steps。exp域±64、log域[2^-128,2^128]；不调整项数/precision，不借libm给误差假设。
7. 预声明成功计数：96row、2016node、480decision、1920cubic interval、737280exact cubic steps、8400exp interval/16800endpoints、1160log interval/2320endpoints、1ln2、4contexts。完整顶层151calls、302 request/return文件。它们是一项有限评估的分项计数，不是独立实验数量。
8. 原before/after机器J/H以保存词作点比较。严格新J/H上下端、每行值、每节点值、全部endpoint/根证据、负结果和inconclusive均保存。旧F64值不作为区间中心，不从旧结果预测本次gate。
9. 接受层仅报告 `J_after.lo > J_initial.hi` 与 `H_after.lo >= H_initial.hi` 的充分门；不自动采用，不求梯度，不认证Armijo。evaluation_completed可为true而gate为false。范围是训练上下文，不是holdout或泛化。
10. 资源：480s数学wall；closing绝对min(entry+540,math_end+60)；CPUsoft/hard500/540；AS512MiB；instrumented Math cap24,000,000；endpoint384bit/整数4096bit；records80MiB/evidence96MiB/archive112MiB；起跑free512MiB。超出即失败，不缩减原件、不改矩阵、不自动retry。
11. 112MiB归档上限不符合现有art32/art96原profile，不能靠预期压缩率宣称直接适配。root须选合法host/资源契约后唯一启动，或另版改变真正必要的输出；本片未指定/调用云端。
12. 启动：`python source/run_once.py --package ABS_PACKAGE --binding ACTUAL_BINDING.json --output NEW_ACTUAL_DIR`。schema/key/MF/8路径/execution_authorized必须完整；模板false即拒绝。所有actual目录create-only。后续`verify_saved.py`仅全字/结构/计数只读，不重算区间。

## 耐久与失败

内部primitive trace在有界row/table/context内累计，没有内部返回已独立落盘的谎称。完整返回及trace先写/fsync/readback，才返回call receipt。在途call被CPU/AS/磁盘/绝对截止中止，只保已有durable prefix和未闭合request，不保证凭空补齐当前返回。正常可捕获失败保存完成trace、pending进度和exception；已计算返回写入失败时尝试保存完整未ACK返回，仍受原资源门。

数学alarm先安装不可捕获entry+540后备timer，再抛数学截止异常，因此失败捕获不能消耗最后一个alarm而无界工作。finally所有重阶段与轻receipt使用同一closing deadline；closing信号os._exit(124)，不经ZIP关闭/重I/O异常展开。关闭不重试第二个archive，不把preserve失败字段当成功。

作者检查仅完整字节hash、文件清单、AST和compile-only。本片没有interval/model/owner/FD函数返回，没有预测任何数值门passed。
