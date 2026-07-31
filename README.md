# StickyTodo

一款常驻 Windows 桌面的待办便签：内容集中在一张有颜色的“纸”上，项目作为醒目标题，待办按优先级缩进排列。主便签默认鼠标穿透，不会挡住桌面操作；添加、管理和设置窗口仍可正常点击。

![StickyTodo 主便签](docs/images/stickytodo-main.png)

## 功能亮点

- 单张连续便签背景，未完成内容在上，已完成内容在下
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
2. 下载最新的 `StickyTodo-*-windows-x64.zip`。
3. 解压整个压缩包，双击 `StickyTodo.exe`。
4. 如需开机启动，在系统托盘右键 StickyTodo，勾选“开机自启”。

程序无需单独安装 Python。请保留解压后的完整目录，不要只复制 EXE。

## 默认快捷键

| 功能 | 快捷键 |
| --- | --- |
| 添加待办 | `Ctrl + Alt + N` |
| 管理待办 | `Ctrl + Alt + M` |
| 显示或隐藏 | `Ctrl + Alt + H` |
| 移动便签 | `Ctrl + 方向键` |
| 增加透明度 | `Ctrl + Alt + Page Up` |
| 降低透明度 | `Ctrl + Alt + Page Down` |

所有全局快捷键均可在托盘菜单的“快捷键管理”中修改。

## 数据与迁移

待办保存在程序目录下的 `data/memos.json`，外观、位置、项目和快捷键设置保存在 `config.json`。

迁移到另一台 Windows 计算机时，退出 StickyTodo 后复制整个程序目录即可。不同版本需要共享内容时，也可以把旧版本的 `data/memos.json` 和 `config.json` 复制到新版本目录。仓库和官方便携包只包含空白数据模板，不包含开发者的个人待办。

## 供 Codex / Claude Code 写入

在源码目录中执行：

```powershell
python memoctl.py add --project "桌面应用" --text "测试桌面待办便签"
python memoctl.py add --project "桌面应用" --text "处理高优先级事项" --priority high
python memoctl.py list
python memoctl.py resolve --id "粘贴 list 输出的 id"
```

优先级可使用 `low`、`medium` 或 `high`。程序会检测数据文件变化并刷新主便签。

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

打包结果位于 `dist\StickyTodo`。构建脚本只会把空白的 `data/memos.example.json` 写入发布目录，不会打包本机现有待办。

