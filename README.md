# StickyTodo

一款常驻 Windows 桌面的待办便签：内容集中在一张有颜色的“纸”上，项目作为醒目标题，待办按优先级缩进排列。主便签默认鼠标穿透，不会挡住桌面操作；添加、管理和设置窗口仍可正常点击。

![StickyTodo 主便签](docs/images/stickytodo-main.png)

## 2.1 本地预览版

单击托盘图标进入待办管理。右键可打开周报、外观和快捷键设置，或选「找回便签」将便签移回主屏并显示。有多个显示器时可切换到下一屏。全局热键在应用的编辑窗口打开时暂停响应，避免误移动或重复弹窗。

- 通过「今天」查看今天到期和已逾期的待办。「星标」收集未完成的重点事项。分类按钮上的数字是分类总数，搜索框在当前分类中筛选，列表每页最多 60 项。
- 项目内按星标、截止日、优先级、创建时间排序。长文只在桌面显示摘要，管理窗口可查看全文。
- 托盘里的「每日到期提醒」默认关闭。打开后，在程序运行且未打开编辑窗口时，每天最多向 Windows 发送一次数量提示，实际显示受系统通知设置影响。
- 管理窗口内用 Ctrl+N 新建、Ctrl+F 搜索、Ctrl+S 保存、F5 刷新。切换记录会临时保留草稿，关闭前请保存。「标记完成」同时保存当前编辑。
- 误删的待办可在回收站还原，永久删除不可撤销。回收站内容仍在本地数据文件中。周报删除不进入待办回收站。
- 选择已完成待办后可手动「记入周报」，按完成日期预填周次。周报管理可复制所选周已保存的全部内容。

![每周回顾](docs/images/stickytodo-weekly.png)

## 功能亮点

- 单张连续便签只显示未完成事项，全部完成后自动隐藏
- 按项目归类待办，项目名称以大标题显示
- 低、中、高三级优先级，并以不同颜色标识
- 支持新增、编辑、删除、完成和恢复待办
- 全局快捷键控制显示、移动、添加、管理和透明度
- 可实时调整配色、背景与字体颜色、透明度、条目间距、宽度和最小高度
- 设置窗口取消或关闭后，自动恢复修改前的外观
- 托盘常驻，可切换当前 Windows 用户的开机自启
- 便携目录可直接复制到其他 Windows 计算机
- 提供命令行接口，方便 Codex、Claude Code 或脚本直接写入

## 管理待办

在管理窗口中可以修改待办所属项目、优先级和内容，也可以切换完成状态。删除待办只删除当前条目，不会连带删除项目。

![StickyTodo 备忘管理](docs/images/stickytodo-manage.png)

## 自定义外观

外观设置会实时反映到桌面便签。可以使用内置配色，也可以分别调整背景色、字体色、整体透明度、背景透明度、字体透明度、条目间距、便签宽度和最小高度。

![StickyTodo 外观设置](docs/images/stickytodo-settings.png)

## 下载与运行

1. 打开 [Releases](https://github.com/EnCounTernG/StickyTodo/releases)。
2. 下载相应版本的 Windows ZIP 便携包。
3. 解压整个压缩包，双击 `StickyTodo.exe`。
4. 如需开机启动，在系统托盘右键 StickyTodo，勾选“开机自启”。

程序无需单独安装 Python。请保留解压后的完整目录，不要只复制 EXE。

## 默认快捷键

| 功能 | 快捷键 |
| --- | --- |
| 添加待办 | `Ctrl + Alt + N` |
| 管理待办 | `Ctrl + Alt + M` |
| 新增周报内容 | `Ctrl + Alt + W` |
| 显示或隐藏 | `Ctrl + Alt + H` |
| 移动便签 | `Ctrl + 方向键` |
| 更不透明 | `Ctrl + Alt + Page Up` |
| 更透明 | `Ctrl + Alt + Page Down` |

所有全局快捷键均可在托盘菜单的“快捷键管理”中修改。点击“录入”后直接按组合键；`Esc` 取消本次录入，`Delete` 或 `Backspace` 清空。重复组合键或不带修饰键的普通按键不会被保存。

Windows 版由系统直接注册全局快捷键。托盘菜单显示不可用的数量，打开「快捷键管理」可查看具体原因；某一项被占用时，其他可用的组合仍会生效。全局快捷键会优先于其他应用的同名快捷键，例如 Ctrl+方向键。若影响编辑器操作，请重新录入或清空该项。打开 StickyTodo 的编辑或设置窗口会暂时释放全局快捷键，关闭窗口后自动恢复。桌面上没有未完成事项时，便签保持隐藏，但仍可用快捷键添加待办或进入管理窗口。

## 周报管理

- 托盘菜单“新增周报内容”或 `Ctrl + Alt + W`：记录一条已完成内容。
- 周次按周一至周日计算，默认当前周，也可以选择历史周补录。
- 托盘菜单“周报管理”：左侧选择周次，右侧按项目查看、修改、移动或删除条目。
- 周报用于工作回顾，不会显示在桌面便利贴中，也不会导致主便签刷新闪烁。

周报项目与备忘项目共享。重命名项目会同步更新历史周报；删除项目会把相关备忘和周报内容迁移到“未分类”。

## 数据与迁移

升级前退出旧版并备份整个旧目录。将三份数据复制到新版目录，不要让两版同时写入。新版会增加 `due_date`、`starred` 和 `deleted_at` 字段，旧程序可能无法读取新版写过的数据。如需回退，请使用升级前的备份。换目录后需要重新勾选开机自启。

待办保存在程序目录下的 `data/memos.json`，周报保存在 `data/weekly_reports.json`，外观、位置、项目和快捷键设置保存在 `config.json`。

迁移到另一台 Windows 计算机时，退出 StickyTodo 后复制整个程序目录即可。不同版本需要共享内容时，也可以把旧版本的 `data/memos.json`、`data/weekly_reports.json` 和 `config.json` 复制到新版本目录。旧版本没有周报文件时无需处理，新版本会在第一次写入时自动创建。仓库和官方便携包只包含空白数据模板，不包含开发者的个人待办或周报。

程序关闭时，可以直接用 UTF-8 文本编辑器修改 `data/weekly_reports.json`，也可以由 Codex 或 Claude Code 按以下 JSON 数组格式写入：

```json
[
  {
    "id": "唯一 ID",
    "project": "项目名称",
    "text": "本周完成的内容",
    "week_start": "2026-08-03",
    "created_at": "2026-08-04T10:00:00+08:00",
    "updated_at": "2026-08-04T10:00:00+08:00"
  }
]
```

`week_start` 使用周一日期。`id` 在文件内必须唯一，时间字段使用 ISO 8601 格式。

## 供 Codex / Claude Code 写入

在源码目录中执行：

```powershell
python memoctl.py add --project "桌面应用" --text "测试桌面待办便签"
python memoctl.py add --project "桌面应用" --text "处理高优先级事项" --priority high
python memoctl.py add --project "阅读" --text "归还图书" --star --due 2027-01-05
python memoctl.py trash
python memoctl.py list
python memoctl.py resolve --id "粘贴 list 输出的 id"
```

可在子命令之前传入 `--data-root` 指向实际便携目录。用 `undelete --id` 从回收站还原，用 `restore --id` 取消完成。优先级可使用 `low`、`medium` 或 `high`。程序会检测数据文件变化并刷新主便签。

## 从源码运行

需要 Windows、Python 3.10 或更高版本：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## 测试与打包

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

打包结果位于 `dist\StickyTodo`。如果目录已有本地内容，构建脚本会备份和恢复数据，切勿直接分发个人目录。首次构建使用空白的 `data/memos.example.json` 和 `data/weekly_reports.example.json` 初始化数据。

