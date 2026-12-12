# simple-batch-reel · 简洁批量口播包装

将已有真人或数字人口播视频，按已确认的参考风格快速包装成竖屏视频。交付 MP4、校正字幕和可编辑 Remotion 工程。

当前风格：**简洁清单风 `clean-list`**（标题、递进清单、黑底白黄字幕）、**近景薄荷字幕风 `closeup-mint`**（人物近景、开场标题、居中字幕与薄荷绿逐词强调，默认不加图片）和 **红条双图风 `news-banner`**（顶部并排图片、红色主标题条、白色副标题卡、白字描边字幕）。

**奶油绿杂志分屏风 `editorial-split`** 使用优雅衬线字、上方字幕和下方圆角人物画面，人物头部穿出画框。人物前景制作和参数见[杂志分屏制作](references/editorial-split.md)。

另有**盘点分级榜模式**：对象随口播弹出、飞入所属分类栏并持续保留，适用于分级榜和红黑榜。该模式使用独立工程和配置，详见[盘点制作流程](references/ranking-workflow.md)。

## 使用

把仓库目录放入支持本地 Skill 的 AI 工具的 skills 目录，或直接让 AI 读取 [SKILL.md](SKILL.md)。在 Codex 中可说：

> 使用 $simple-batch-reel，按简洁清单风批量包装这个文件夹的口播视频。

环境：Python 3.10+、Node.js 22.13+、npm、FFmpeg/ffprobe、curl。

```sh
python -m pip install -r scripts/requirements.txt
python scripts/doctor.py --workdir /path/to/reel-work
```

识别与素材服务按需读取环境变量：`GROQ_API_KEY`、`DEEPGRAM_API_KEY`、`PIXABAY_API_KEY`；非 GPT 模型使用 RunningHub 图片备用时设置 `RUNNINGHUB_API_KEY`。任务工程和视频相关下载、缓存默认放在原视频所在文件夹的独立项目目录；用户指定位置优先。共享依赖见 `references/shared-workspace.md`。

AI 先识别并校正字幕、编写每条视频的素材和时间线计划，然后运行：

```sh
python scripts/prepare.py --video input.mp4 --captions reviewed.json --plan plan.json
# 按 references/shared-workspace.md 为生成的 input_包装 工程链接兼容共享依赖。
cd input_包装
npm run check
node render.mjs preview --start 0 --end 5
```

审看关键帧和预览后，把工程 `project.json` 的 `status` 设为 `ready`，再运行 `node render.mjs video`，正式导出视频及封面。完整参数、批量任务和数据格式见 [制作流程](references/workflow.md) 与 [工程数据](references/project-schema.md)。盘点模式按独立工程逐条渲染，暂不使用该批量命令。

## 批量与风格扩展

- Groq 优先识别，失败后用 Deepgram；原稿必须经 AI 校正。
- Pixabay / Mixkit 搜索普通意象素材，定制或透明叠加物件用 AI 生图，Emoji 使用本地 Noto 素材。
- 每条任务独立工程和结果报告，一条失败后继续其余任务。
- 新增风格时，先每两秒抽帧分析参考，做好真实样片并与用户调定，再提取参数和组件注册。详见 [新增风格](references/add-style.md)。

风格目录与模板自包含，运行不依赖 `talking-head-reel` 或示范工程。

## 验证

```sh
python -m unittest discover -s tests -v
```

已通过六项真实微型媒体测试及独立渲染验证，覆盖字幕校正一致性、字体缺字、透明贴纸、素材时长、时间越界、拒绝覆盖和批量失败隔离。
