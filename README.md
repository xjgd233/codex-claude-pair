# Codex × Claude 双代理协作

用任务单把工作交给 Claude Code，等它交回结果，再由 Codex 独立复测。仓库包含可复用的 Skill、项目模板和可选的项目级通知。

## 一张结果单会触发几次通知？

假设 Claude 写完任务后连续触发两次 Stop。结果单没写完时，Codex 应该收不到通知；补齐后，即使再次触发，也只应尝试投递一次。这是仓库里一个可单独运行的回归案例。

```sh
cd handoff
python3 -m unittest -v test_queue_handoff
```

两项测试分别检查重复触发和投递超时。前者断言通知命令只被调用一次；后者模拟超时，检查状态记为 `unconfirmed` 并保留待处理记录。这组测试模拟通知命令，可以离线复现。[查看测试输入与断言](handoff/test_queue_handoff.py)

## 为什么做这个项目

两个代理一起做项目，最费劲的是来回传话和对齐状态。谁负责改文件、跑过哪些测试、遇到问题要在哪里停，这些信息容易散在两个聊天窗口里。这里把交接记录留在项目里。两边使用相同的仓库和分支，同一时间由一个代理写文件，每次验收都能回到明确的任务和测试命令。

## 用一个小任务试一遍

| 阶段 | 谁来做 | 交付内容 |
| --- | --- | --- |
| 拆任务 | Codex | 复杂改动先填[项目计划](templates/PROJECT_PLAN.md)，当前阶段用[任务单](templates/TASK.md)写清工作区、分支、范围和验收命令。 |
| 完成改动 | Claude | 核对分支后动手，在[结果单](templates/RESULT.md)里留下文件、测试结果和遗留问题。 |
| 独立验收 | Codex | 检查完整 Git 状态和文件差异，再重跑关键检查，按证据给出 PASS、REWORK 或 BLOCKED。 |

比如让 Claude 给解析器增加一个空输入测试。任务单写明只改测试文件，把测试命令和预期结果固定下来。Claude 交回结果后，Codex 从文件差异和实际复测判断这项任务能否通过。第一轮可以完全手动交接。

## 安装与测试

将[技能目录](skills/codex-claude-pair)放入 Codex 的用户技能目录。在新的 Codex 聊天里显式调用 **$codex-claude-pair**，给出工作区和要做的事。模板也可以直接复制使用。

~~~sh
cd handoff
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
~~~

## 可选的异步交接

![从任务单到复测的交接顺序](docs/images/workflow.svg)

Claude 的项目级 Stop 钩子会校验任务编号、工作目录与结果状态，生成本地回执，再尝试通过 **codex queue** 通知登记的聊天。同一回执只尝试投递一次。超时或失败会保留状态，方便用户回到目标聊天核对。权限通知只提示人工处理。

[查看配置字段、安装命令和排障步骤](docs/async-handoff.md)。自动通知曾在本机单仓库完成验证。长期运行、不同桌面版本和跨仓库并发仍待验证。手动交接只需要模板。

## 文档参考

[工程文档：架构、数据格式、故障恢复与验证](docs/architecture.md)
