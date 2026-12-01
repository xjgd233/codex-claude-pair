# Codex × Claude 双代理协作

Codex 负责规划和复测，Claude Code 按任务单实施。两边使用同一工作区，每次只让一个代理写文件。

1. 用 `templates/PROJECT_PLAN.md` 记录里程碑和验收标准。
2. 用 `templates/TASK.md` 说明允许修改的范围、分支、复测命令和停止条件。
3. Claude 用 `templates/RESULT.md` 交回结果，Codex 重新运行关键检查后给出 PASS、REWORK 或 BLOCKED。
4. 可将 `skills/codex-claude-pair` 放到 Codex 的用户技能目录，再显式调用该技能。

`handoff/` 包含 Python 交接实验和测试。`project_hook.py --help` 列出项目钩子命令。`queue_handoff.py --help` 列出可用的回执投递参数。使用自动投递前，请在独立测试仓库里确认本机 CLI 支持 `codex queue`，并核对回执是否实际出现在目标聊天中。本机单仓库曾完成端到端验证，长期运行及跨仓库并发尚未验证。手动交接可以直接使用上述模板。

```sh
cd handoff
python3 -m pip install -r requirements.txt
python3 -m unittest discover -v
```
