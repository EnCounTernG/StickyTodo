$ErrorActionPreference = 'Stop'
& .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --windowed --onedir --name StickyTodo --paths src main.py
New-Item -ItemType Directory -Force -Path .\dist\StickyTodo\data | Out-Null
Copy-Item .\data\memos.example.json .\dist\StickyTodo\data\memos.json -Force
Copy-Item .\data\weekly_reports.example.json .\dist\StickyTodo\data\weekly_reports.json -Force
Copy-Item .\README.md .\dist\StickyTodo\README.md -Force
Write-Host 'Portable app: dist\StickyTodo\StickyTodo.exe'
