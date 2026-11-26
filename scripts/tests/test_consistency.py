#!/usr/bin/env python3
"""跨实现一致性测试：防止 pai_pan 与 kanyu / 共享节气引擎再次漂移。

覆盖清单问题 3、4、10：
- 节气引擎：pai_pan 与 scripts/common/solar_terms.py 逐点比对
- 天乙贵人表、十神术语：pai_pan 与 kanyu/ganzhi.py 逐项比对
- golden fixtures：固定输入 → 固定四柱输出
"""

from __future__ import annotations

import importlib.util
import os
import tarfile
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common import solar_terms as st  # noqa: E402
from bazi import pai_pan as pp  # noqa: E402
from fengshui.kanyu import ganzhi as gz  # noqa: E402
from tarot import draw  # noqa: E402


class SolarTermsConsistency(unittest.TestCase):
    def test_solar_term_jd_matches(self):
        for year in (1900, 1950, 1992, 2000, 2026, 2100):
            for lon in (315, 45, 165, 285):
                self.assertAlmostEqual(
                    pp.solar_term_jd(year, lon), st.solar_term_jd(year, lon), places=9,
                    msg=f"节气儒略日漂移 year={year} lon={lon}",
                )

    def test_lichun_anchor(self):
        # 1992 立春在 2 月 4 日 21:47，中午出生仍属 1991
        lc = st.lichun_beijing(1992)
        self.assertEqual((lc.year, lc.month, lc.day), (1992, 2, 4))
        self.assertEqual(st.lichun_year(st.beijing(1992, 2, 4, 12)), (1991, True))
        self.assertEqual(st.lichun_year(st.beijing(1992, 2, 5, 12)), (1992, True))

    def test_lichun_year_matches_pai_pan(self):
        for y, m, d, h in [(1992, 2, 4, 12), (1992, 2, 5, 12), (1990, 2, 3, 10)]:
            dt = st.beijing(y, m, d, h)
            expected = pp.resolve_year_pillar(dt)[0]
            got = st.lichun_year(dt)[0]
            self.assertEqual(got, expected, msg=f"立春分年漂移 {dt}")


class AlmanacWiring(unittest.TestCase):
    """问题 3：无论从哪个工作目录执行，almanac 都必须能加载共享节气引擎。"""

    def test_st_wired_even_without_lunar(self):
        from fengshui.kanyu import almanac
        self.assertIsNotNone(almanac._st, "almanac._st 未接线：common.solar_terms 加载失败")

    def test_mingua_real_entry_from_foreign_cwd(self):
        # 真实入口 + 非仓库 cwd + 缺 lunar_python：1992-02-04 应算 1991 年、命卦 9 离卦、东四命
        import builtins
        entry = ROOT / "fengshui" / "fengshui.py"
        code = (
            "import builtins,sys\n"
            "real=builtins.__import__\n"
            "def fake(n,*a,**k):\n"
            "    if n=='lunar_python' or n.startswith('lunar_python.'): raise ImportError('sim')\n"
            "    return real(n,*a,**k)\n"
            "builtins.__import__=fake\n"
            f"sys.argv=[{str(entry)!r},'mingua','--birth','1992-02-04','--gender','m']\n"
            f"ns={{'__name__':'__main__','__file__':{str(entry)!r}}}\n"
            f"exec(compile(open({str(entry)!r},encoding='utf-8').read(),{str(entry)!r},'exec'),ns)\n"
        )
        env = {**os.environ, "PYTHONIOENCODING": "gbk"}
        r = subprocess.run([sys.executable, "-c", code], cwd=os.path.abspath(os.sep),
                           capture_output=True, text=True, encoding="gbk", errors="replace", env=env)
        out = r.stdout + r.stderr
        self.assertNotIn("Traceback", out, out[:300])
        self.assertIn("1991", out, "立春分年应为 1991")
        self.assertIn("离卦", out)
        self.assertIn("东四命", out)


class TableConsistency(unittest.TestCase):
    def test_tianyi_table(self):
        for gan in "甲乙丙丁戊己庚辛壬癸":
            a = set(pp.TIANYI[gan])
            b = set(gz.TIANYI[gan])
            self.assertEqual(a, b, msg=f"天乙贵人表漂移 干={gan}: {a} vs {b}")

    def test_shishen_term(self):
        self.assertEqual(pp.SHISHEN_SAME[3], "七杀")
        self.assertEqual(pp.SHISHEN_DIFF[3], "正官")
        for day_gan, other in [("庚", "丙"), ("庚", "丁"), ("甲", "庚"), ("辛", "丙")]:
            self.assertEqual(gz.shishen(day_gan, other), pp.shishen_of(
                "甲乙丙丁戊己庚辛壬癸".index(day_gan),
                "甲乙丙丁戊己庚辛壬癸".index(other),
            ), msg=f"十神术语漂移 {day_gan}/{other}")


class GoldenFixtures(unittest.TestCase):
    SCRIPT = ROOT / "bazi" / "pai_pan.py"

    def run_pai(self, *args):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run(
            [sys.executable, str(self.SCRIPT), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        )
        return r

    def test_golden_1990(self):
        r = self.run_pai("--solar", "1990-05-15", "--shichen", "午", "--sex", "男")
        self.assertEqual(r.returncode, 0, r.stderr[:200])
        # 锚点：年柱庚午、月柱辛巳、日柱庚辰、时柱壬午（五鼠遁元：庚日午时=壬午）
        for needle in ("| 天干 | 庚 | 辛 | 庚 | 壬 |", "| 地支 | 午 | 巳 | 辰 | 午 |"):
            self.assertIn(needle, r.stdout, msg=f"黄金用例四柱漂移: {needle}")

    def test_golden_no_time(self):
        r = self.run_pai("--solar", "1990-05-15", "--sex", "男", "--no-time")
        self.assertEqual(r.returncode, 0, r.stderr[:200])
        self.assertIn("| 天干 | 庚 | 辛 | 庚 | 未知 |", r.stdout)

    def test_invalid_date_clean_error(self):
        for bad in ("1990-02-29", "1990-13-01"):
            r = self.run_pai("--solar", bad, "--sex", "男")
            self.assertEqual(r.returncode, 2)
            self.assertIn("需要 YYYY-MM-DD", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_no_time_warning_original_wording(self):
        # 问题 5：缺时辰时 warnings 必须含「起运按当日正午估算」原话供上层转达
        r = self.run_pai("--solar", "1990-05-15", "--sex", "男", "--no-time")
        self.assertEqual(r.returncode, 0, r.stderr[:200])
        self.assertIn("时辰不详：起运按当日正午估算", r.stdout)
        self.assertIn("误差约两个月以内", r.stdout)
        # 有时辰则不应出现
        r2 = self.run_pai("--solar", "1990-05-15", "--hour", "18:30", "--sex", "男")
        self.assertNotIn("起运按当日正午估算", r2.stdout)

    def test_solar_lunar_mutually_exclusive(self):
        r = self.run_pai("--solar", "1990-05-15", "--lunar", "1990-04-21", "--sex", "男")
        self.assertEqual(r.returncode, 2)
        self.assertIn("互斥", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_year_out_of_range_warning(self):
        r = self.run_pai("--solar", "2200-01-01", "--sex", "男", "--no-time")
        self.assertEqual(r.returncode, 0, r.stderr[:200])
        self.assertIn("超出节气引擎校准范围 1900–2100", r.stdout)

    def test_dayun_no_overlap(self):
        # 起运带月时，首步大运起点须与「起运前」终点一致，不再整年重叠
        r = self.run_pai("--solar", "1990-05-15", "--shichen", "午", "--sex", "女")
        self.assertEqual(r.returncode, 0, r.stderr[:200])
        rows = [ln for ln in r.stdout.splitlines()
                if ln.startswith("| 起运前") or ln.startswith("| 1 ")]
        self.assertEqual(len(rows), 2, r.stdout[:300])
        pre_end = rows[0].split("|")[2].strip().split("-")[-1]
        first_start = rows[1].split("|")[2].strip().split("-")[0]
        self.assertEqual(pre_end, first_start, "起运前终点与首步大运起点不一致")


class RepositoryCompleteness(unittest.TestCase):
    """根治性：仓库里有的就是能跑的。用 git archive HEAD 模拟 clone，确保没有「磁盘上有、git 里漏」的文件。"""

    @staticmethod
    def _git(*args):
        return subprocess.run(["git", *args], cwd=ROOT.parent, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")

    def test_selfcheck_after_archive_export(self):
        repo = ROOT.parent
        if not (repo / ".git").exists():
            self.skipTest("非 git 仓库跳过")
        try:
            with tempfile.TemporaryDirectory(prefix="dh_archive_") as tmp:
                arc = os.path.join(tmp, "repo.tar")
                with open(arc, "wb") as f:
                    r = subprocess.run(["git", "archive", "HEAD"], cwd=repo, stdout=f, stderr=subprocess.PIPE)
                    self.assertEqual(r.returncode, 0, r.stderr.decode(errors="replace")[:200])
                dst = os.path.join(tmp, "repo")
                os.makedirs(dst)
                with tarfile.open(arc) as t:
                    t.extractall(dst, filter="data")  # py3.12+ 安全提取；老版本忽略 filter
                env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
                r = subprocess.run([sys.executable, os.path.join(dst, "scripts", "selfcheck.py")],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
                out = r.stdout
                # 核心断言：24 个必需文件（含 feixing.html 模板）在纯仓库导出中齐全
                self.assertIn("文件完整性  |  24/24", out, f"clone 后关键文件缺失:\n{out[:800]}")
                # 其余检查项不因缺 lunar_python 误判：允许 8/9，但不允许 FAIL 超过 1 项
                fails = [l for l in out.splitlines() if l.startswith("FAIL  ")]
                self.assertLessEqual(len(fails), 1, f"clone 后失败项过多:\n{out[:1000]}")
                self.assertTrue(any("结果：" in l for l in out.splitlines()), out[:400])
        except OSError as exc:
            self.skipTest(f"环境不允许写临时目录：{exc}")


class TarotCardNames(unittest.TestCase):
    def test_all_cards_have_meaning_entries(self):
        # 牌名（含「星币 Ace」的空格）须能在牌义表逐字命中
        import re
        txt = (ROOT.parent / "references" / "tarot-cards.md").read_text(encoding="utf-8")
        keys = set()
        for line in txt.splitlines():
            if not line.startswith("| "):
                continue
            cell = line.split("|")[1].strip()
            if cell in ("牌", "---") or not cell:
                continue
            m = re.match(r"^\d+\s+(.+)$", cell)
            keys.add(m.group(1).strip() if m else cell)
        missing = [c for c in draw.CARDS if c not in keys]
        self.assertEqual(missing, [], f"牌义表缺失牌名: {missing}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
