# 两个精确 JavaScript 验证程序

scan.js 与 qualify_closed_form.js 是显式带参数的 JavaScript 函数体；原执行通过工具的 JavaScript 运行时调用，不是模型、HIA 或原生执行。全部源和协议在首次运行前已写入不可变 Git blob 并完整读回。源只使用标准 JavaScript、BigInt 与 Date.now，不使用网络、文件系统或模型 API。

公开原 RESULT 保留原一次运行的汇总与计时；再次执行产生新的运行，不能改写原报告，也不产生新的独立统计样本。

## 有限网格阈值扫描

在 net_return_finite_grid_r0 目录，可用本机 Node 读取固定文件后显式调用：

```js
const fs = require("fs");
const source = fs.readFileSync("scan.js", "utf8");
const protocol = JSON.parse(fs.readFileSync("PROTOCOL.json", "utf8"));
console.log(JSON.stringify(new Function("protocol", source)(protocol), null, 2));
```

原执行完整覆盖645125个父动作／费率组合与1290240个有效有向邻格，4515845项检查通过，记录wall_ms=1921。所有d方向是否可行以及冻结父动作数按协议中的10个分母逐档汇总。未写每格重复日志；该程序不声称已保存645125份独立科学样本。

## 无二分端点验证

在 net_return_closed_form_r0 目录：

```js
const fs = require("fs");
const source = fs.readFileSync("qualify_closed_form.js", "utf8");
const protocol = JSON.parse(fs.readFileSync("PROTOCOL.json", "utf8"));
const expected = JSON.parse(fs.readFileSync("ORIGINAL_INTERVALS.json", "utf8"));
console.log(JSON.stringify(new Function("protocol", "expected", source)(protocol, expected), null, 2));
```

原225行来自先前精确Python参考的实际INTERVALS原件，未重算或回填原数据。新验证逐项比较这225行；另外在每个父动作／费率的最大非平凡d及下一个d上，直接用原dN保持不等式、相邻不满足点验证闭式边界。原总计1290475个区间、6452273项检查，wall_ms=2717。

JavaScript记录的墙时包含各自验证函数；没有隔离CPU测量，也不应与HIA循环或其它机器的墙时做性能比较。两个脚本的运行预算均在各自PROTOCOL中固定为20秒；原失败将由函数异常显式报告。本公开原运行均返回passed，没有自动重试。
