# 交接协议与故障恢复

## 状态与证据

这个项目把任务登记、结果、通知和验收落在不同文件里。排障时先定位已完成到哪一步。

| 记录 | 写入时机 | 能证明什么 |
| --- | --- | --- |
| task.json、TASK.md | Codex 登记任务时 | 预期工作区、任务编号、分支、目标聊天及验收命令 |
| RESULT.md、RESULT.json | Claude 完成并标记 ready_for_review 后 | 有一份可提交验收的结果，内容仍需复核 |
| pending.json | Stop 事件与登记、结果都匹配后 | 本地回执已落盘 |
| queue-attempt.json | 调用 Codex 之前先写 attempted，随后更新结果 | 本次投递尝试的状态；CLI 返回成功仅代表接受请求 |
| 验收记录 | Codex 核对实际改动并运行验收命令后 | PASS、REWORK 或 BLOCKED 及可复现证据 |

项目钩子安装前会检查 Git 根目录和分支。通知脚本将回执与目标聊天绑定，通过 POSIX 文件锁串行检查投递标记。先落盘 attempted 再调用外部进程，避免两个 Stop 事件分别发出通知。进程若在写标记后退出，系统可能发送零次。若进程调用后失联，系统也可能已发送。遇到两种情况都应先查看目标聊天，再用已有回执手动继续。

## 恢复顺序

1. **没有回执。** 对照登记的 workspace、任务编号和两个结果文件。检查 Stop 事件的 cwd 与结果状态。
2. **回执存在且没有投递标记。** 先确认 Claude 已结束并保存结果，然后检查项目钩子和 CLI。回执落盘与投递是独立步骤。
3. **标记为 attempted 或 unconfirmed。** 到登记的聊天查看有没有回执。保留原有状态文件，手动验收时把结果关联到原任务。
4. **标记为 queued。** 看目标聊天是否实际接收，并检查验收是否跑完。收尾时用 project_hook.py remove 移除本任务钩子。
5. **出现权限通知。** 用户在 Claude 界面检查；通知脚本只传递提醒。

## 验证矩阵

| 场景 | 仓库内的证据 |
| --- | --- |
| 并发 Stop 事件只产生一个有效回执 | [回执测试](../handoff/test_receipt.py) |
| 结果缺失、格式不完整、任务或工作区不符 | [回执测试](../handoff/test_receipt.py) |
| 回执跨进程保留，投递结果不确定时不再自动发送 | [投递测试](../handoff/test_queue_handoff.py) |
| 移除钩子保留已有设置及后续编辑 | [安装与清理测试](../handoff/test_project_hook.py) |
| 收到桌面确认但未确认有效完成 | [桌面实验测试](../handoff/test_desktop.py) · [CLI 续接实验测试](../handoff/test_dispatch.py) |

desktop.py、dispatch.py 属于对照实验。常规集成走 [项目钩子配置](async-handoff.md) 的队列路径。测试使用受控事件和替身，真实桌面复测需要目标机器上的 Codex 与 Claude Code。

文档组织参考了 Temporal 将历史记录、执行结果和重试策略分别说明的做法。这里的执行模型以本仓库的回执文件为准。[Temporal 的事件历史](https://docs.temporal.io/encyclopedia/event-history) · [Temporal 的重试策略](https://docs.temporal.io/encyclopedia/retry-policies)
