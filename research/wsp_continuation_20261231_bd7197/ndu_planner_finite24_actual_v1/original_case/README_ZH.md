# NDU planner 24-case 有限组件包

这是可供下一次独立审查与正常资源准入的完整源包，目前没有实际病例结果。

## 文件角色

- source/planner_bounds.py：原18,020 B接口，完全原字。
- FIXED_INPUTS.json：24病例、25完整请求；无运行时随机构造或动态候选选择。
- EXPECTED_OUTCOMES.json：预先解析所得字段/错误预期，明确不是测量结果。
- source/fixture_checks.py：固定调用、严格typed JSON相等、原样结果记录与权限边界检查。
- source/run_once.py：一个进程、create-only、8秒信号trigger与独立10秒外层要求，5/6CPU、256MiB、1MiB输出、失败原始前缀。
- source/prepare_environment.py：未来独立metadata入口，只核源/解释器/stdlib文件身份，不加载planner或checks。
- ANALYTIC_EXPECTATIONS_ZH.md：全部预期的人工推导、D内覆盖论证及固定64 magnitude bits保守界。
- PROTOCOL_ZH.md / COMPONENT_LIMITS.json：计数、资源、失败收集与解释边界。
- references/：原证明/接口冻结与r2概率量词修订、独立数学审查。
- *.template.json：默认false/空实际身份，仅供Root后续形成新的真实控制文件。

## 准备与执行顺序

1. Root或其已授权运输器把本完整源包create-only物化到新的正常任务目录，逐SHA核对；ZIP成员全部为普通0600文件。
2. 独立审查完整源与固定预期。审查的source eligible不等于实际dispatch。
3. 按正常Colab资源合同，用独立10秒外层运行metadata入口，保全实际环境、stdout/stderr和authoritative exit。资源状态、账号/owned runtime按实际plan决定，不复用旧READY结论。
4. Root核实际环境、10秒外限额、失败目录收集和独审，create-only填 ROOT_ADMISSION.json。绑定名义解释器、真实regular文件、source freeze与所有输入。
5. Root唯一启动固定24-case进程。所有API调用仅一次既定顺序，无重试。
6. 无论成功失败，收整个actual_once、原始日志和真实外层终态。worker不打结果ZIP，缺RESULT/FAILURE/TERMINAL也要收原前缀。

当前并未执行第3、5步，也没有提供已分配的账号、runtime或进程。若正常路由暂不能提供独立10秒期限与失败原目录收集，保持未执行，不静默扩大预算或换用旧UNKNOWN。

## 成功口径

预期成功为24/24病例、25调用、19返回+6预期拒绝、100原始JSONL记录，97字段+1关系+61权限检查。只有实际输出、完整collect与authoritative外部exit0齐全才是本组件一次成功。预先写在JSON里的expected数字不是实验观察。

通过不意味着真实ε/η/实现gap已有保证，不产生NDU收益接受权、原生资格或生产部署。原AlwaysRestore保持；固定正gain与最优性gap的区别是本次被检查的内容。

原19文件证明包及Library原ZIP保留。唯一数学增量是将非负概率上界先clip到[0,1]再乘生存概率；新正文与原字差异均独立保存。新的有限runner并不篡改原接口，也不混用原83-case数学组件的案例或资源。
