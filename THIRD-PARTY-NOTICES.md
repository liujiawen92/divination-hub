# 第三方组件与许可

本仓库的原创部分（`SKILL.md`、`README.md`、`references/`、`examples/`，以及 `scripts/` 中除下列组件之外的代码）
按根目录 [`LICENSE`](LICENSE)（MIT）授权。

随附的计算组件与可选依赖均为 MIT 许可。**再分发时请保留其版权声明，不要删除或改写 `scripts/licenses/` 下的文件。**

## 随附组件的许可文本

| 许可文件 | 版权人 | 授权 |
|---|---|---|
| `scripts/licenses/LICENSE.bazi.txt` | © 2025 jinchenma94 | MIT |
| `scripts/licenses/LICENSE.fengshui.txt` | © 2026 voidforall | MIT |
| `scripts/licenses/LICENSE.tarot.txt` | © 2026 tarot-skill contributors | MIT |

各文件对应的组件范围以文件内的版权人标注与实际脚本为准。若你需要商用或再分发，
建议先通读这三份文本，确认与你的使用场景一致。

## 可选依赖（不随仓库分发）

| 依赖 | 用途 | 授权 | 上游 |
|---|---|---|---|
| `lunar_python` 1.4.9 | 奇门、紫微、风水择日、进阶八字 | MIT | https://github.com/6tail/lunar-python （© 2020 6tail） |
| `tzdata` | Windows 上的 `zoneinfo` 时区数据 | Apache-2.0 | https://pypi.org/project/tzdata/ |

这两个依赖通过 `pip install -r scripts/requirements.txt` 获取，不在本仓库内。
