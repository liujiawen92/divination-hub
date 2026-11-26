"""纯标准库节气引擎（太阳视黄经定气），供 pai_pan 与 kanyu 共用。

只做确定性历法计算：儒略日、二十四节气（含立春=黄经 315°）、
按立春分年。零第三方依赖，覆盖 1900–2100（分钟级精度）。

与 scripts/bazi/pai_pan.py 的同名函数逐字一致；tests/test_consistency.py
会对两者做交叉校验，防止任一侧单独修改造成漂移。
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache

BJ = timezone(timedelta(hours=8))
J2000 = 2451545.0
UNIX_JD = 2440587.5  # 1970-01-01 00:00 UTC

# 十二节：黄经、名称、地支下标（寅=2 … 丑=1）
JIE_DEFS = (
    (315, "立春", 2),
    (345, "惊蛰", 3),
    (15, "清明", 4),
    (45, "立夏", 5),
    (75, "芒种", 6),
    (105, "小暑", 7),
    (135, "立秋", 8),
    (165, "白露", 9),
    (195, "寒露", 10),
    (225, "立冬", 11),
    (255, "大雪", 0),
    (285, "小寒", 1),
)


def delta_t_seconds(year):
    """TT−UTC 近似秒，Espenak/Meeus 分段多项式，1900–2100 足够到分钟级。"""
    y = float(year)
    t = y - 2000.0
    if y < 1920:
        t1 = y - 1900.0
        return -2.79 + 1.494119 * t1 - 0.0598939 * t1**2 + 0.0061966 * t1**3 - 0.000197 * t1**4
    if y < 1941:
        t1 = y - 1920.0
        return 21.20 + 0.84493 * t1 - 0.076100 * t1**2 + 0.0020936 * t1**3
    if y < 1961:
        t1 = y - 1950.0
        return 29.07 + 0.407 * t1 - t1**2 / 233.0 + t1**3 / 2547.0
    if y < 1986:
        t1 = y - 1975.0
        return 45.45 + 1.067 * t1 - t1**2 / 260.0 - t1**3 / 718.0
    if y < 2005:
        t1 = y - 2000.0
        return (
            63.86
            + 0.3345 * t1
            - 0.060374 * t1**2
            + 0.0017275 * t1**3
            + 0.000651814 * t1**4
            + 0.00002373599 * t1**5
        )
    if y < 2050:
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    return -20.0 + 32.0 * ((y - 1820.0) / 100.0) ** 2 - 0.5628 * (2150.0 - y)


def jd_from_datetime_utc(dt):
    """datetime（带时区）→ 儒略日（UTC）。"""
    utc = dt.astimezone(timezone.utc)
    unix = (utc - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()
    return UNIX_JD + unix / 86400.0


def datetime_utc_from_jd(jd):
    seconds = (jd - UNIX_JD) * 86400.0
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)


def jd_tt_to_beijing(jd_tt):
    """力学时 JD → 北京时间 datetime。"""
    year = 2000.0 + (jd_tt - J2000) / 365.242189
    utc_jd = jd_tt - delta_t_seconds(year) / 86400.0
    return datetime_utc_from_jd(utc_jd).astimezone(BJ)


def beijing(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=BJ)


def sun_apparent_longitude(jd_tt):
    """太阳视黄经（度）。Meeus AA 第 25 章简式，1900–2100 约 0.01°（十余分钟）以内。"""
    T = (jd_tt - J2000) / 36525.0
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T
    mr = math.radians(M)
    C = (
        (1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(mr)
        + (0.019993 - 0.000101 * T) * math.sin(2.0 * mr)
        + 0.000289 * math.sin(3.0 * mr)
    )
    omega = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    return lam % 360.0


def _lon_delta(actual, target):
    """actual − target，归一到 (−180, 180]。"""
    return (actual - target + 180.0) % 360.0 - 180.0


@lru_cache(maxsize=4096)
def solar_term_jd(year, longitude):
    """给定公历年、目标黄经，返回该年对应定气的 TT 儒略日。"""
    year = int(year)
    longitude = float(longitude) % 360.0
    delta_lon = (longitude - 280.46646) % 360.0
    jd0 = J2000 + (year - 2000) * 365.242189 + delta_lon / 0.98564736
    lo, hi = jd0 - 8.0, jd0 + 8.0
    for _ in range(52):
        mid = (lo + hi) / 2.0
        if _lon_delta(sun_apparent_longitude(mid), longitude) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def solar_term_beijing(year, longitude):
    return jd_tt_to_beijing(solar_term_jd(year, longitude))


def lichun_beijing(year):
    """该年立春的北京时间 datetime。"""
    return solar_term_beijing(year, 315)


def lichun_year(d):
    """按精确立春分年：返回 (立春年, True)。d 为 date/datetime（北京时间语义）。"""
    y = d.year
    lc = lichun_beijing(y)
    if isinstance(d, datetime):
        if d.tzinfo is None:
            d = d.replace(tzinfo=BJ)
        after = d >= lc
    else:
        after = d >= lc.date()
    return (y if after else y - 1), True
