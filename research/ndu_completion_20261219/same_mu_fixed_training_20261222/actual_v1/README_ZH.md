# 同 μ 固定600步：实际训练完成，完整硬门另验

源码 3389aee84a4fcbbf8ce461062fad8fd63f4c3446。H 1a2ace61f47-d253-25ef5 退出0、完整持久终态、stdout131744 B/stderr0 B双EOF。Root全文核外RESULT618135 B、fit256211 B和清单；fit逐项相等、stdout工作账同外层、14critical首末相等、两份C512 baseline字节保持。

固定1103初值和原600×64抽样，600 backward/Adam/next_dual、602shape门、34次付费full_metrics。总forward线性MAC2651998592、model exp881920。601个dual共9846784 B、工作journal12028159 B按原manifest保留；Root尚未重读全部20个native原件。

| P1078均值 | 初始 | 最终 |
| --- | ---: | ---: |
| moment eta5 | 0.1802862628785541 | 0.16962308093506404 |
| CE-of-saved-mean（普通F64） | 0.34264186840658706 | 0.3548352948929571 |
| quality | 0.8180171960075455 | 0.8263008472168403 |
| pixel | 0.05197252082028729 | 0.05240169401851035 |
| expected path MAC | 7238.706693099558 | 7279.253814588996 |

P1078均值与C512全部同μ约束分别验收。根moment与quality改善，同时平均pixel/MAC增加；有限dual cap不提供硬可行性保证。caller按冻结计划保留hard_gate=not_evaluated，后继独立消费者读同初末表核512顶点、最大同μmoment比值及raw MAC归一化差，0新模型/更新/选参。外层21.373113724秒，fit15.860255491秒/CPU10.992324052秒，含初末评分/更新/保存，排除setup。单次测量不建立稳定提速、物理q+、外域或全局最优结论。
