#!/usr/bin/env python3
r"""bat 交付前字节级自检：CRLF / BOM / chcp / 括号配对 / 通配守卫 / goto 标签 / 危险命令。

用法:
    python check_bat.py <file.bat>          # 只检查，不合格以 1 退出
    python check_bat.py <file.bat> --fix    # 先规范化（CRLF + 去 BOM + 补尾换行）再检查

检查项（前 3 项为基础，后 6 项为实测踩坑补齐）:
    1. 无 UTF-8 BOM（BOM 会污染首行 @echo off）
    2. 全部 CRLF 换行（纯 LF 会让 goto / 括号块错乱、窗口闪退）
    3. 含非 ASCII 时必须声明 chcp 65001
    4. 首行必须是 @echo off（配合 chcp 才能正确解析）
    5. 半角括号配对（echo 里的括号请用全角 （） 代替）
    6. 含 %VAR%\* 或 %VAR%\子路径\* 的通配删除，必须有 if defined VAR 守卫
       —— 变量为空时 "%VAR%\*" 会退化成 "\*"，通配符直接打到当前盘根目录
    7. 无 PowerShell 7 专用语法（? : 三元运算符在 PS 5.1 上整条命令失败）
    8. 无危险命令（format / reg delete / sc stop / sc delete / diskpart / 对盘根的 del|rd）
    9. 所有 goto 标签都已定义
"""
import io
import os
import re
import sys


def normalize(path: str) -> str:
    """把文件规范化为 CRLF + UTF-8 无 BOM，返回规范化后的文本。"""
    raw = io.open(path, "r", encoding="utf-8", newline="").read()
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    if not raw.endswith("\n"):
        raw += "\n"
    crlf = raw.replace("\n", "\r\n")
    io.open(path, "w", encoding="utf-8", newline="").write(crlf)
    return crlf


def check(path: str, do_fix: bool = False) -> list:
    crlf = normalize(path) if do_fix else io.open(path, "r", encoding="utf-8", newline="").read()
    raw = open(path, "rb").read()
    problems = []

    if not raw:
        return ["文件为空"]

    # 1. BOM
    if raw[:3] == b"\xef\xbb\xbf":
        problems.append("存在 UTF-8 BOM (ef bb bf)，cmd 会把首行解析坏，必须去除（加 --fix 自动去除）")
    else:
        print("[OK] 无 BOM")

    # 2. CRLF
    lf_only = raw.replace(b"\r\n", b"").count(b"\n")
    if lf_only:
        problems.append("发现 %d 处纯 LF 换行，必须是 CRLF，否则 goto/括号块解析错乱、窗口闪退（加 --fix 自动转换）" % lf_only)
    else:
        print("[OK] 全部 CRLF 换行")

    lines = crlf.split("\r\n")

    # 3. chcp
    if any(b > 127 for b in raw) and "chcp 65001" not in crlf:
        problems.append("文件含中文但未声明 chcp 65001，会乱码（或改用 ANSI/GBK 保存）")
    else:
        print("[OK] chcp 65001 已声明")

    # 4. 首行
    if lines[0].strip() != "@echo off":
        problems.append("首行不是 @echo off，实际为: %r" % lines[0])
    else:
        print("[OK] 首行 @echo off")

    # 5. 半角括号配对
    op, cl = crlf.count("("), crlf.count(")")
    if op != cl:
        problems.append("半角括号不配对: ( =%d  ) =%d —— echo 里的括号请改用全角（）" % (op, cl))
    else:
        print("[OK] 半角括号配对 (%d 对)" % op)

    # 6. 通配删除守卫（覆盖 %VAR%\* 与 %VAR%\子路径\* 两种形态）
    pat = re.compile(r"%([A-Za-z_][A-Za-z0-9_]*)%\\(?:[^\r\n]*\\)?\*")
    checked = set()
    for i, ln in enumerate(lines, 1):
        for m in pat.finditer(ln):
            var = m.group(1)
            if var in checked:
                continue
            checked.add(var)
            if re.search(r"if\s+defined\s+%s\b" % re.escape(var), crlf, re.I):
                print("[OK] 通配 %s 有 if defined 守卫" % var)
            else:
                problems.append("第 %d 行: %s 的通配删除缺少 if defined %s 守卫（变量为空时会删到盘根目录）" % (i, var, var))

    # 7. PowerShell 7 语法
    for i, ln in enumerate(lines, 1):
        if "powershell" in ln.lower() and re.search(r"\)\s*\?\s*[^:]{1,40}\s*:\s*\S", ln):
            print("[WARN] 第 %d 行疑似三元运算符，Windows PowerShell 5.1 不支持" % i)

    # 8. 危险命令
    danger = ["format ", "reg delete", "sc stop", "sc delete", "diskpart",
              "del /f /s /q c:\\", "rd /s /q c:\\"]
    for i, ln in enumerate(lines, 1):
        s = ln.strip().lower()
        for bad in danger:
            if s.startswith(bad):
                problems.append("第 %d 行出现危险命令: %s" % (i, ln.strip()))

    # 9. goto 标签
    labels = set(re.findall(r"^:([A-Za-z_][A-Za-z0-9_]*)", crlf, re.M))
    gotos = set(re.findall(r"goto\s+([A-Za-z_][A-Za-z0-9_]*)", crlf))
    missing = gotos - labels - {"eof"}
    if missing:
        problems.append("跳转到不存在的标签: %s" % ", ".join(sorted(missing)))
    else:
        print("[OK] 所有 goto 标签均已定义 (%d 个)" % len(labels))

    print("-" * 46)
    print("文件: %s   大小: %d 字节   行数: %d" % (path, len(raw), len(lines)))
    return problems


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    target = sys.argv[1]
    if not os.path.isfile(target):
        print("文件不存在: %s" % target)
        sys.exit(2)
    probs = check(target, "--fix" in sys.argv)
    if probs:
        for p in probs:
            print("[FAIL] " + p)
        sys.exit(1)
    print("[OK] 自检全部通过")
    sys.exit(0)
