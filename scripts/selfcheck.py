#!/usr/bin/env python3
"""divination-hub 后端自检：确认文件齐全、依赖可用、各计算脚本能跑。

用法：python scripts/selfcheck.py
退出码 0 = 全部通过；1 = 有项目失败（按输出里的提示处理）。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "scripts"
PY = sys.executable

RESULTS: list[tuple[str, bool, str]] = []


def run(args: list[str], timeout: int = 40):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [PY, *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def record(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    print(("PASS  " if ok else "FAIL  ") + name + "  |  " + detail.replace("\n", " ")[:170])


def check_files() -> None:
    required = [
        "SKILL.md", "README.md", "scripts/requirements.txt",
        "scripts/bazi/pai_pan.py", "scripts/qimen/qimen_cli.py",
        "scripts/ziwei/ziwei_cli.py", "scripts/ziwei/ziwei_verify.py",
        "scripts/fengshui/fengshui.py", "scripts/fengshui/bazi.py",
        "scripts/fengshui/kanyu/__init__.py", "scripts/tarot/draw.py",
        "scripts/assets/templates/bazi.html",
        "scripts/assets/templates/feixing.html",
        "references/routing.md", "references/bazi.md", "references/qimen.md",
        "references/ziwei.md", "references/fengshui.md", "references/yinyuan.md",
        "references/buddhism.md", "references/tarot-method.md",
        "references/tarot-cards.md", "references/sources.md",
        "references/plain-language.md",
    ]
    missing = [r for r in required if not (ROOT / r).is_file()]
    record("文件完整性", not missing, f"{len(required) - len(missing)}/{len(required)} 个关键文件存在"
           + (f"；缺失：{', '.join(missing)}" if missing else ""))


def check_cards() -> None:
    text = (ROOT / "references/tarot-cards.md").read_text(encoding="utf-8")
    majors = sum(1 for line in text.splitlines() if line.startswith("| ") and "愚者" in line)
    has_suits = all(x in text for x in ("权杖 Ace", "圣杯 Ace", "宝剑 Ace", "星币 Ace"))
    rows = sum(1 for line in text.splitlines() if line.startswith("| ") and " | " in line)
    record("塔罗牌义库", has_suits and rows >= 80, f"{rows} 行牌表，四花色齐全={has_suits}，愚者条目={majors}")


def check_lunar() -> None:
    try:
        import lunar_python  # noqa: F401
        record("lunar_python 依赖", True, "可导入（奇门 / 紫微 / 风水择日可用）")
    except ImportError as exc:
        record("lunar_python 依赖", False, f"未安装：{exc}；执行 pip install -r scripts/requirements.txt")


def check_bazi() -> None:
    r = run([S / "bazi" / "pai_pan.py", "--solar", "1990-05-15", "--shichen", "午", "--sex", "男"])
    ok = r.returncode == 0 and "四柱" in r.stdout and "庚" in r.stdout
    record("八字排盘 pai_pan.py", ok, r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr.strip()[:120])


def check_tarot() -> None:
    r = run([S / "tarot" / "draw.py", "--spread", "three", "--seed", "42", "--question", "自检"])
    try:
        d = json.loads(r.stdout)
        ok = len(d.get("cards", [])) == 3 and "seed" in d and "time_factor" in d
        detail = f"三牌阵 seed={d.get('seed')} 首牌={d['cards'][0]['card']}" if ok else "输出结构异常"
    except Exception as exc:
        ok, detail = False, f"{exc}: {r.stdout[:80]} {r.stderr[:80]}"
    record("塔罗抽牌 draw.py", ok, detail)


def check_cli(rel: str, label: str, flag: str = "--help") -> None:
    r = run([S / rel, flag])
    ok = r.returncode == 0 and ("usage" in r.stdout.lower() or "options" in r.stdout.lower() or "子命令" in r.stdout)
    record(label, ok, (r.stdout.strip().splitlines() or [r.stderr.strip()])[0][:120])


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"divination-hub 自检 | 根目录 {ROOT}\n")
    check_files()
    check_cards()
    check_lunar()
    check_bazi()
    check_tarot()
    check_cli("qimen/qimen_cli.py", "奇门 qimen_cli.py")
    check_cli("ziwei/ziwei_cli.py", "紫微 ziwei_cli.py")
    check_cli("fengshui/fengshui.py", "风水 fengshui.py", "-h")
    check_cli("fengshui/bazi.py", "进阶八字 bazi.py", "--help")
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\n结果：{passed}/{len(RESULTS)} 项通过")
    if passed < len(RESULTS):
        print("失败项按上方提示处理；缺依赖时执行：python -m pip install -r scripts/requirements.txt")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
