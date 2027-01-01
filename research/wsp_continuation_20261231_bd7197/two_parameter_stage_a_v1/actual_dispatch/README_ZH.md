# 两参数 Stage A：已封源，正常云执行被所有权检查拒绝

9 份原始输入与 15 份任务私有输入完成逐字封存，独立源审阅通过。正常 qiqian 计划预检因已有运行环境而拒绝；该次没有创建 frozen plan、分配 runtime 或执行分析。随后基于正常 inventory 的零 assignment 观察，Root 显式初次选择 sunfo，冻结相同科学代码、输入与预算。

正常 execute 调用返回 provider state `REJECTED`，原因为 `COLAB_RUNTIME_NOT_TASK_OWNED`：分配回执的 runtime 与 kernel 均非任务所有，提交次数均为 0。正常 inspect 与 collect 均保留同一拒绝状态，预约已经按正常入口释放。各控制命令自身 exit 0 不能写作实验成功。完整原始控制回执的身份见本目录；Stage A 数值分析尚未执行。

源码表明 Manager.create 可选择计划之后出现的 assignment；本次观察与这种竞态或其间 inventory 改变相容，未确认具体创建者。原拒绝身份保留，不重放、不绕过所有权、不释放非本任务运行环境。下一份独立请求将使用新执行身份，并把正常 plan 与经过核验的 execute 紧接起来；算法、数据、计算预算保持不变。
