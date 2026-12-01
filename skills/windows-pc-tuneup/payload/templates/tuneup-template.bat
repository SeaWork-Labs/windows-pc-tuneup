@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title 电脑体检与优化工具

rem ============================================================
rem  模板说明（使用本模板时删除本段注释）:
rem  1. 本文件必须保存为 CRLF 换行 + UTF-8 无 BOM(或 ANSI)
rem  2. 所有路径必须加双引号
rem  3. 复杂逻辑用 powershell -NoProfile -ExecutionPolicy Bypass 内嵌
rem  4. 交付前运行 scripts/check_bat.py 自检
rem ============================================================

rem ---------- 请求管理员权限(失败不闪退) ----------
>nul 2>&1 net session
if errorlevel 1 (
    echo [提示] 正在请求管理员权限, 请在弹窗中点"是"...
    powershell -NoProfile -Command "try{Start-Process -FilePath '%~f0' -Verb RunAs}catch{exit 1}" >nul 2>&1
    if errorlevel 1 (
        echo [提示] 未获得管理员权限, 已按普通权限继续(部分项目将跳过)。
        pause
    ) else (
        exit /b
    )
)

:MENU
cls
echo ==================================================
echo            电脑体检与优化工具
echo ==================================================
echo.
echo   [1] 快速体检    (只读, 不改动任何设置)
echo   [2] 安全清理    (仅可再生缓存, 需二次确认)
echo   [3] 优化建议    (显示针对本机的建议)
echo   [0] 退出
echo.
set "choice="
set /p choice=请输入编号后回车:
rem 用户输入不可信: 必须用 !延迟展开! 判定, %choice% 展开时输入里的引号/^& 会破坏行解析
if "!choice!"=="1" goto CHECK
if "!choice!"=="2" goto CLEAN
if "!choice!"=="3" goto ADVICE
if "!choice!"=="0" exit /b
goto MENU

:CHECK
echo 正在体检...
rem 复杂统计交给 PowerShell, 结果落盘再 type 出来
rem 注意: Get-CimInstance 需 PS3+(Win8+), Win7 自动降级 Get-WmiObject
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Console]::OutputEncoding=[Text.Encoding]::UTF8; if(Get-Command Get-CimInstance -ErrorAction SilentlyContinue){$os=Get-CimInstance Win32_OperatingSystem}else{$os=Get-WmiObject Win32_OperatingSystem}; $t=[math]::Round($os.TotalVisibleMemorySize/1MB,2); $f=[math]::Round($os.FreePhysicalMemory/1MB,2); Write-Output ('内存: ' + $t + ' GB, 可用 ' + $f + ' GB')"
echo.
pause
goto MENU

:CLEAN
echo 将清理: 用户临时文件 / 系统临时文件 / 回收站
echo (只删可再生缓存, 不碰系统文件与个人文件)
set "ok="
set /p ok=确认清理请输入 Y 后回车:
if /i not "!ok!"=="Y" goto MENU
rem 通配删除前必须守卫变量非空: %TEMP% 若为空, "%%TEMP%%\*" 会退化成 \* 打到当前盘根目录
if defined TEMP del /f /s /q "%TEMP%\*" >nul 2>&1
if exist "C:\Windows\Temp\" del /f /s /q "C:\Windows\Temp\*" >nul 2>&1
rem Clear-RecycleBin 需 PS5+; 旧系统降级为直接清空各盘回收站目录
powershell -NoProfile -Command "if(Get-Command Clear-RecycleBin -ErrorAction SilentlyContinue){Clear-RecycleBin -Force -ErrorAction SilentlyContinue}else{Get-PSDrive -PSProvider FileSystem | ForEach-Object {Remove-Item (Join-Path $_.Root '$Recycle.Bin') -Recurse -Force -ErrorAction SilentlyContinue}}" >nul 2>&1
echo 清理完成(被占用文件已自动跳过)。
pause
goto MENU

:ADVICE
echo 此处输出针对本机实测数据的建议(由 AI 生成时填充)。
pause
goto MENU
