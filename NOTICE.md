# 发布须知

本文件夹是一套可直接安装使用的 Agent Skill，目录已按 GitHub 仓库整理好。

## 许可

- 根目录 `LICENSE` 为 MIT，覆盖本仓库的**原创部分**：
  `SKILL.md`、`README.md`、`references/`、`examples/`，以及 `scripts/` 中除第三方组件之外的代码。
- `scripts/licenses/` 收录了随附计算组件的第三方许可文本（均为 MIT，版权人各不相同），
  **请随仓库完整保留**，不要删除或改写其中的版权声明。
- 不要在根 `LICENSE` 里把第三方代码当成自己的原创作品；第三方归属见
  [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)。
- 若要改为其他许可证（如 Apache-2.0、CC BY-NC），需自行确认与三份 MIT 文本兼容。

## 内容

- 仓库内的示例出生信息、日期与经度为**虚构演示数据**，不含真实个人信息。
- 测试用例同样只用通用示例日期。
- 全部术数内容仅供传统文化学习与自我观察参考，不构成医疗、法律、投资或重大人生决策依据。

## 不要提交的内容

生成的个人命盘会包含真实出生信息，`.gitignore` 已排除以下模式，请勿强行加入：

```
八字盘_*.html
*_notes.json
notes_*.json
```

## 建议的发布步骤

```bash
cd <本文件夹>
git init                # 若尚未初始化
git add .
git commit -m "Initial commit"
git remote add origin <你的仓库地址>
git push -u origin main
```
