# 紫微斗数：口径、输入与解读

主计算脚本：`scripts/ziwei/ziwei_cli.py`（依赖 lunar_python）。
辅助复核：`scripts/ziwei/ziwei_verify.py`。
**盘面由脚本产出，不口算、不补星、不「修正」脚本结果。**

---

## 一、默认口径（结论前声明）

| 项目 | 默认 | 可选 |
|---|---|---|
| 历法 | `solar`（阳历） | `lunar`（农历，闰月出生传 `is_leap_month: true`） |
| 晚子时 | `next_day`（23:00 起算次日子时） | `same_day`（仅用户明确沿用不换日口径时） |
| 闰月 | `split_15`（十五及以前按本月，十六起按下月） | `current`（整月本月）/ `next`（整月下月） |
| 流年 | 不指定则只看本命 | `query_year` 指定要看的农历年 |

输出 `normalized_input.leap_month_rule_source` 会标明是默认（`default`）还是用户指定（`explicit`），
向用户讲口径时照实说。年界、虚岁口径见输出 `ruleset` 字段。

---

## 二、输入 JSON 与执行

```json
{
  "calendar_type": "solar",
  "birth_time": "1990-05-15 14:30",
  "is_leap_month": false,
  "gender": "男",
  "late_zi_rule": "next_day",
  "leap_month_rule": "split_15",
  "query_year": 2026
}
```

```bash
python scripts/ziwei/ziwei_cli.py --input <input.json> --output <out.json>
```

- `birth_time`、`gender` 必填，缺失时脚本直接报错，**不代填**。
- 时辰不确定：按候选时辰分别跑脚本对比差异盘，不要硬定一个。
- 输出有 `error` 字段时按错误信息向用户补问，不改用手工推算。
- 用户贴了现成命盘：用脚本按同样信息复核；不一致时先查子时换日、闰月、年界口径差异，说明后再定。
- 输出 `warnings`（时辰交界、子时换日、闰月口径）必须写进给用户的口径说明。

---

## 三、输出重点字段（事实层）

| 字段 | 用途 |
|---|---|
| `normalized_input` / `calendar` | 确认出生时间、性别、换日、排盘所用月份 |
| `chart.ming_gong` / `shen_gong` | 命宫干支、身宫所在宫 |
| `chart.wuxing_ju` | 五行局与局数（起限岁数） |
| `chart.ming_zhu` / `shen_zhu` | 命主、身主 |
| `chart.decadal_direction` | 大限顺行 / 逆行 |
| `chart.year_sihua` | 生年四化及所在宫 |
| `chart.palaces` | 十二宫：宫名、干支、主星（含庙旺利陷与四化）、辅星、乙级星、大限岁数 |
| `chart.star_index` | 每颗星所在地支 |
| `chart.self_check` | 十四主星齐全、紫微同宫组合合法性自检 |
| `horoscope` | 传了 `query_year` 才出现：虚岁、当前大限及大限四化、流年命宫及四化 |

---

## 四、解读顺序

1. 复核口径与 `warnings`，先说清楚这次用什么规则排的。
2. 本命盘结构：命宫、身宫、五行局、命主身主、三方四正。
3. 十四主星与辅星组合、庙旺利陷、生年四化。
4. 十二宫分述：用户问哪宫先讲哪宫，不一次倒完整盘。
5. 大限：方向、当前大限宫位与四化。
6. 流年：先讲当前大限，再叠加流年四化。
7. **本命四化、大限四化、流年四化分开说，不混在一起。**

夫妻宫相关：问「我的婚姻格局」按上述流程；只问「两人配不配」切到 `yinyuan.md`，不重复排盘。

---

## 五、复核与边界

- 对盘面数据有疑问时跑 `ziwei_verify.py` 或报告给用户，**不要自行改盘、补星**。
- 丁年魁钺、庙旺表等易错点以脚本为准，不凭记忆覆盖。
- 不因星曜组合下「必离 / 必病 / 必败」等断语；健康、法律、财务话题附现实建议。
- 不评断第三方（配偶、同事、父母）的品行或命运。
- 用户要求「改命」「化解」时，说明这是传统术数的自我观察工具，不售卖或推荐任何化解物。
