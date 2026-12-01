# 异步交接配置

先准备一个小 Git 仓库，并切到测试分支。任务目录必须位于该仓库中，包含 TASK.md 和 task.json。下面是 task.json 的格式，路径、分支和聊天 ID 请使用自己的测试值。

~~~json
{
  "task_id": "demo-001",
  "workspace": "/path/to/test-repo",
  "branch": "demo-handoff",
  "thread_id": "00000000-0000-4000-8000-000000000001"
}
~~~

在本仓库根目录运行下列命令。把示例参数换成任务目录和 Codex CLI 的绝对路径。

~~~sh
python3 handoff/project_hook.py check /path/to/test-repo/.codex-handoff/demo-001 /path/to/codex
python3 handoff/project_hook.py install /path/to/test-repo/.codex-handoff/demo-001 /path/to/codex
~~~

Claude 结束前，写入 RESULT.md，并在任务目录写入 RESULT.json。使用与任务登记相同的编号。

~~~json
{"task_id":"demo-001","status":"ready_for_review"}
~~~

| 结果 | 检查方法 |
| --- | --- |
| 没有 pending.json | 检查 Stop 事件所属工作区、任务编号和结果文件。 |
| 投递标记为 queued | 回到登记的聊天确认回执，并执行任务单上的独立复测。 |
| 投递标记为 unconfirmed | 检查目标聊天和本地记录，必要时手动交接。脚本不会再次自动发送。 |
| 结束测试 | 确认 Claude 停止后，将上面的 install 改为 remove，清理本任务钩子。 |
