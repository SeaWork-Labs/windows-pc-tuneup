#!/usr/bin/env python3
"""抽出 bat 内嵌的 PowerShell 命令并实际执行一次，验证语法与中文输出。

bat 里 `powershell -Command "..."` 的引号转义地狱很容易写出语法错误，
而双击运行时一闪而过看不出问题。这个脚本把命令抠出来在真实 PS 里跑一遍。

用法:
    python test_bat_ps.py <file.bat> [--run-dangerous]

默认跳过危险命令（含 Clear-RecycleBin / Remove-Item / Del / rd 等），
只验证只读统计类命令。加 --run-dangerous 才会执行危险命令（不推荐）。

注意: bat 内嵌 PS 命令输出中文前，命令里应有
      [Console]::OutputEncoding=[Text.Encoding]::UTF8
      否则 chcp 65001 下中文会乱码。本脚本会对此发出警告。
"""
import io
import re
import subprocess
import sys

DANGEROUS = ["Clear-RecycleBin", "Remove-Item", "Remove-ItemProperty",
             "Stop-Service", "Stop-Process", "Restart-Computer",
             "Start-Process", "Format-Volume", "Clear-Content",
             "Set-ItemProperty", "New-ItemProperty"]


def extract(bat_text):
    """抽出所有 powershell ... -Command "<cmd>" 的命令体。

    正则要点（都踩过坑）:
    - 不强制要求 -NoProfile/-ExecutionPolicy Bypass 的顺序与存在性,
      只锚定 -Command（旧版强制 Bypass, 导致模板里没写 Bypass 的命令全漏测）;
    - 行尾允许 >nul 2>&1 等重定向（bat 里内嵌命令几乎都带）;
    - 引号体用贪婪匹配到该行最后一个引号, 兼容命令体内含转义 "" 的形态。
    """
    pat = re.compile(
        r'powershell(?:\.exe)?\s+[^"\r\n]*?-Command\s+"(.+)"\s*(?:>[^"\r\n]*)?\s*$',
        re.M)
    return pat.findall(bat_text)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    run_dangerous = "--run-dangerous" in sys.argv

    try:
        txt = io.open(path, "r", encoding="utf-8", newline="").read()
    except UnicodeDecodeError:
        # ANSI/GBK 保存的 bat: 按本地编码回退读取
        txt = io.open(path, "r", encoding="mbcs", errors="replace", newline="").read()
    cmds = extract(txt)
    if not cmds:
        print("未抽取到内嵌 PowerShell 命令。")
        return 0

    print("抽取到 %d 条内嵌 PS 命令\n" % len(cmds))
    fail = 0
    for i, c in enumerate(cmds, 1):
        is_danger = any(d in c for d in DANGEROUS)
        print("[%d] %s" % (i, "危险命令" if is_danger else "只读命令"))
        if is_danger and not run_dangerous:
            print("    跳过（加 --run-dangerous 才会执行）\n")
            continue
        if "OutputEncoding" not in c and re.search(r"[\u4e00-\u9fff]", c):
            print("    [WARN] 命令含中文但未设置 [Console]::OutputEncoding，可能乱码")

        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", c],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        out = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        if out:
            print(out)
        if err:
            print("STDERR: " + err[:800])
        if p.returncode != 0 or err:
            fail += 1
            print(">>> [FAIL] 退出码 %d" % p.returncode)
        else:
            print(">>> [OK]")
        print()

    print("=" * 46)
    if fail:
        print("有 %d 条命令未通过，修复后重跑。" % fail)
        return 1
    print("全部内嵌 PS 命令验证通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
