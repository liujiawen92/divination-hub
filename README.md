# 观象 · divination-hub

一个面向传统术数与典籍问答的顾问 Skill。覆盖七个方向，把能计算的部分固定到确定性脚本，
把能查证的部分固定到分级资料，模型只负责问清需求、声明口径、解读与把握边界。

适用于 WorkBuddy、Claude Code 及任何支持 Agent Skills 规范的智能体。

---

## 一、能做什么

| 方向 | 典型问题 | 事实层从哪里来 |
|---|---|---|
| 八字 | 排四柱、五行偏枯、大运流年、用神倾向 | `scripts/bazi/pai_pan.py`（零依赖）；进阶用 `scripts/fengshui/bazi.py`（真太阳时、合冲刑害、调候原文） |
| 奇门 | 某件事能不能成、择时、方位、趋避 | `scripts/qimen/qimen_cli.py`（时家转盘、默认 mainline-cn-v1） |
| 紫微 | 命盘结构、十四主星、四化、大限流年、夫妻宫 | `scripts/ziwei/ziwei_cli.py` + 复核脚本 |
| 风水 / 择日 | 看宅、玄空飞星、八宅命卦、搬家择日、流年紫白 | `scripts/fengshui/fengshui.py` 与内置计算包 |
| 姻缘 | 八字合婚、生肖配对、夫妻宫、桃花、签诗、红线 | 复用八字 / 紫微计算，配查表规则 |
| 佛学典籍 | 概念义理、宗派差异、经文出处、祖师思想 | 引文规则约束，不编造经号 |
| 塔罗 | 抽牌、6 种牌阵、每日一牌、决策与关系梳理 | `scripts/tarot/draw.py` + 78 张逐牌牌义 |

两类额外能力：八字与风水可生成**离线可打开的交互 HTML 盘面**（四柱可点、月令司令段可选、大运流年可拖、下栏四块卡片并排）；
`scripts/selfcheck.py` 可一键验证全部计算后端。

### 示例页面

[`examples/demo-chart.html`](examples/demo-chart.html) 是一份完整输出，下载后双击即可离线打开：
四柱盘面 + 紫微十二宫 + 事业·财富 + 姻缘·夫妻宫 + 八宅命卦，四个页签切换，术语可点，宣纸祥云底纹。

示例生辰为 **1950-01-01 12:00 · 男 · 广州**，纯属虚构，不对应任何真实个人。
想看自己的盘，用 `tools/compose_page.py` 换掉出生信息重新生成即可（见 [`tools/README.md`](tools/README.md)）。

---

## 二、设计原则

1. **计算交给代码，解读交给模型**：历法、节气、干支、飞星、命卦、抽牌、查表全部由脚本产出，
   模型不心算、不凭记忆写干支。脚本输出即事实层，与印象冲突时以脚本为准。
2. **口径先行**：流派、换日规则、时区与真太阳时、闰月、子时处理、牌阵与随机种子，先声明再下结论。
3. **说法要有出处**：四级出处分级——原文已核对 / 公认出处 / 流派通说 / 查无出处，
   不把通行做法说成经典原文，不臆造 CBETA、Toh、PTS 编号。
4. **先问清再算**：信息足够就直接答；只缺关键项才追问，一次问清（通常不超过 3 个），不编出生时间、不硬排盘；出生时辰未告知先提示追问，用户明确说不清楚时才按三柱事实层计算并标注限制。
5. **白话优先**：开头先说人话结论，术语首次出现附白话解释。
6. **具体断事**：每条判断落到「什么时候、什么场合、会看到什么」，边界写在条件句里而不是逐条免责；不写换一张盘也成立的空话，也不编造具体事实。完整规范见 `references/plain-language.md`。
7. **主权归用户**：不说「命中注定」「必然」，凶象转成提醒与可执行动作。
8. **高风险转介**：健康、法律、投资、重大人生决定先建议现实专业帮助；出现自伤表达立即暂停测算。

采用**渐进式披露**：平时只加载 `SKILL.md`，命中某个方向后才读对应的 `references/` 文件，
不会把全部资料一次性塞进上下文。

---

## 三、目录结构

```
divination-hub/
├── SKILL.md                      入口：能力域、铁律、工作流、脚本速查、边界
├── README.md                     本文件
├── references/
│   ├── routing.md                意图判定、信息收集模板、多域处理、输出自检
│   ├── bazi.md                   八字口径与排盘参数
│   ├── qimen.md                  奇门口径、访谈、输入 JSON、输出字段
│   ├── ziwei.md                  紫微口径、输入 JSON、大限流年解读
│   ├── fengshui.md               风水 / 择日流程与出处状态
│   ├── yinyuan.md                姻缘六模式与边界
│   ├── buddhism.md               典籍问答与引文硬门禁
│   ├── tarot-method.md           塔罗方法论、6 牌阵、牌间关系
│   ├── tarot-cards.md            78 张牌义（正位 / 逆位 / 关键词）
│   ├── sources.md                典籍清单与四级出处分级
│   └── plain-language.md         白话 + 具体断事规范、术语对照与改写示范
├── scripts/
│   ├── requirements.txt          依赖清单
│   ├── selfcheck.py              一键自检
│   ├── bazi/pai_pan.py           八字排盘（零第三方依赖）
│   ├── bazi/test_pai_pan.py      排盘回归测试
│   ├── qimen/qimen_cli.py        奇门排盘
│   ├── ziwei/ziwei_cli.py        紫微排盘
│   ├── ziwei/ziwei_verify.py     紫微复核
│   ├── fengshui/fengshui.py      风水 / 择日入口
│   ├── fengshui/bazi.py          进阶八字入口
│   ├── fengshui/kanyu/           确定性计算包
│   ├── assets/templates/         交互盘面模板
│   ├── tarot/draw.py             塔罗抽牌（零第三方依赖）
│   └── licenses/                 随附的第三方许可文本
└── examples/
    ├── qimen_input.json
    └── ziwei_input.json
```

---

## 四、安装

```bash
# WorkBuddy（用户级，所有项目可用）
cp -r divination-hub ~/.workbuddy/skills/

# Claude Code
cp -r divination-hub ~/.claude/skills/

# 安装依赖（奇门 / 紫微 / 风水择日 / 进阶八字需要）
python -m pip install -r ~/.workbuddy/skills/divination-hub/scripts/requirements.txt
```

依赖只有 `lunar_python` 与 Windows 下的 `tzdata`。八字主脚本与塔罗抽牌**不需要任何第三方包**。
Windows 缺 `tzdata` 时 zoneinfo 无法解析 `Asia/Shanghai`，进阶八字会报「未知时区」；
若所用镜像没有 `lunar_python`，可加 `-i https://pypi.org/simple` 从官方源安装。

安装后运行自检（安装目录是指向本仓库的 junction，两条路径等价）：

```bash
python scripts/selfcheck.py
# 或
python ~/.workbuddy/skills/divination-hub/scripts/selfcheck.py
```

自检共 9 项：装齐 `lunar_python` 时为 9/9；未安装该依赖时依赖项为 FAIL，显示 8/9，
其余 8 项（文件、牌义、八字、塔罗、五个入口）照常通过——此时奇门/紫微/择日会提示安装依赖，不会心算顶替。

---

## 五、怎么用

装好后直接用自然语言提问，不需要记命令：

- 「1990 年 5 月 15 日午时，男，帮我排八字看看今年」
- 「用奇门看看这件事本周适不适合启动，人在上海」
- 「紫微夫妻宫怎么看，我 1990-05-15 14:30 生，女」
- 「坐北朝南 2018 年入住，最近财运不好，帮我看看」
- 「6 月想搬家，帮我挑个入宅吉日」
- 「我和他配不配」「求一支姻缘签」
- 「顿悟和渐修有什么区别」「这句出自哪部经」
- 「抽三张牌，看看最近的事业方向」

也可以直接调脚本，例如：

```bash
python scripts/bazi/pai_pan.py --solar 1990-05-15 --shichen 午 --sex 男
python scripts/fengshui/bazi.py --birth "1990-05-15 12:30" --gender 男 \
  --longitude 116.40 --year 2026 --html chart.html
python scripts/fengshui/fengshui.py feixing --facing 187 --year 2018 --html feixing.html
python scripts/tarot/draw.py --spread three --question "事业方向" --seed 42
python scripts/qimen/qimen_cli.py --input examples/qimen_input.json --output out.json
python scripts/ziwei/ziwei_cli.py --input examples/ziwei_input.json --output out.json
```

奇门 / 紫微输入 JSON 的最低字段见 `examples/` 与各自 references 文件。

---

## 六、输出结构

每次完整测算按固定五段输出，便于核对：

1. **一句话结论** — 纯白话，先说「我是什么情况、能做什么」
2. **口径与信息确认** — 用了哪套体系、时间口径、哪些信息缺失
3. **事实层** — 只列必要数据，每项带一句白话注；不贴原始 JSON
4. **白话解读** — 2–3 条具体断事：时间 + 场景 + 可观察信号 + 条件句；术语随文解释
5. **能做的事** — 2–4 条，具体到时间、动作和「做到什么算做到了」
6. **边界提醒** — 局限、现实专业帮助与免责声明

---

## 七、边界与已知限制

1. **典籍内容为摘要级**：规则说明属「通行做法 / 公认出处」级，不是逐字原文核对，
   不能当学术引用来源；正式研究请回查原典或权威整理本。
2. **签诗数据未内置**：姻缘求签需要自备签诗数据文件；没有数据时改为开放式自我梳理，
   不编造签诗冒充古签。
3. **典籍问答不扮演人物**：只讲概念、流派与出处，不模仿任何历史人物说话，
   并明确说明内容为 AI 依文献生成。
4. **塔罗抽牌是加权伪随机**：按种子和时段因子加权，不是均匀随机。
   要**完整复现**同一结果，必须同时固定 `--seed` 与 `--time-factor`（不同时段因子会改变加权、进而改变抽牌）；
   两者都会随结果一起展示，例如 `--seed 42 --time-factor morning`。
5. **部分命令需要依赖**：奇门、紫微、风水的 `day` / `zeri` 依赖 `lunar_python`；
   缺依赖时明确提示安装，**不会退回心算**。
6. **交互盘面依赖模板**：生成 HTML 盘面需要 `scripts/assets/templates/` 下的模板文件。
7. 全部内容仅供传统文化学习与自我观察参考，不构成医疗、法律、财务或重大人生决策依据；
   不恐吓、不售卖化解物、不评判第三方。

---

## 八、验证

`python scripts/selfcheck.py` 检查文件完整性、78 张牌义表、依赖与五个计算入口，
依赖齐备时 9/9 通过（未装 `lunar_python` 时为 8/9，见第五节）。
另可运行 `python -m unittest discover -s scripts/bazi -p 'test_*.py'`（排盘回归）
与 `python scripts/tests/test_consistency.py`（跨实现一致性 / 真实入口接线 / git archive 后自检）。
`selfcheck` 的第 3 项检查 `lunar_python` 是否可导入，因此通过数取决于所用解释器：
- 能 `import lunar_python` → `结果：9/9 项通过`
- 不能 → 仅该依赖项为 FAIL，`结果：8/9 项通过`（其余 8 项照常通过，奇门/紫微/择日会提示安装依赖）
以实际命令输出为准，例如 `python scripts/selfcheck.py` 末行即为通过数。
不同环境下的解释器可能不同；某些宿主会把依赖目录注入 `PYTHONPATH`，此时即使系统未安装也可能显示 9/9。以你实际执行那条命令的输出为准。

已在 Windows + Python 3.13 / 3.14 下验证：八字排盘、奇门与紫微真实排盘、风水命卦与日历法、塔罗抽牌均跑通；
缺 `lunar_python` 时在原生 GBK 终端下用真实入口跑 `mingua --birth 1992-02-04 --gender m`
返回「1991 年、命卦 9 离卦、东四命」，无编码崩溃。

---

## 九、许可

- 原创部分（`SKILL.md`、`README.md`、`references/`、`examples/`，以及 `scripts/` 中的自有代码）：
  [MIT](LICENSE)。
- 随附计算组件的第三方许可见 `scripts/licenses/`，均为 MIT、版权人各不相同；
  归属与依赖说明见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。
- 运行可选依赖：`lunar_python`（MIT）、`tzdata`（Apache-2.0），
  通过 `pip install -r scripts/requirements.txt` 获取，不随仓库分发。
- 生成的个人命盘与批注含真实出生信息，`.gitignore` 已排除，请勿提交。
