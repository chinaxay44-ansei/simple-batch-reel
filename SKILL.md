---
name: simple-batch-reel
description: 用已确认风格包装真人或数字人口播视频，支持批量字幕包装与产品盘点、分级榜、红黑榜，输出成片、封面和可编辑工程；不生成人物。
---

# 简洁批量口播包装

独立、自包含的轻量流程。已验证风格见 [styles/index.json](styles/index.json)：**简洁清单风 `clean-list`** 使用标题、递进编号和黑底白黄字幕；**近景薄荷字幕风 `closeup-mint`** 使用近景人物、延迟出现的开场白色标题贴纸、画面中央的白字黑描边与薄荷绿逐词强调，默认不加图片；**红条双图风 `news-banner`** 使用并排顶部图片、红色主标题条、白色副标题卡和白字描边字幕；**奶油绿杂志分屏风 `editorial-split`** 使用奶油色与深绿色背景、优雅衬线标题和上方字幕，下方为圆角人物视频及穿出边框的人物头部。详见 [杂志分屏制作](references/editorial-split.md)。

## 选路

- 已有风格：按名字或ID选择，只读对应预设；用户未指定且没有上下文时，询问希望采用的已验证风格。详见 [制作和批量运行](references/workflow.md)。
- 产品盘点、分级榜或红黑榜：使用独立的 [盘点制作流程](references/ranking-workflow.md) 和内置模板；条目按说话时间弹出、飞入分类栏并保留。这个模式使用自己的配置和渲染命令，不通过 `prepare.py` 或 `batch.py`。
- 新风格/用户提供新参考：执行 [新增风格](references/add-style.md)。先做视频、和用户调好，再封装注册，不能先编一个推测风格。
- 已有口播是必要输入。默认保留原声、只做原语言文字版；翻译、配音和其他语言版本只在用户要求时追加。

## 制作原则

1. 下载、缓存、npm、渲染和临时文件优先放用户指定的D/E盘工作目录。Skill自带相对路径资源，不依赖原作者工程或另一份skill。
2. Groq Whisper Large V3优先，失败自动Deepgram nova-3；使用自带 `scripts/transcribe_video.py`，只上传提取的音轨。必须由当前AI通读、校正、按语义重分字幕后保存 `reviewed:true` 的字幕JSON。保留原始响应及时间，不能把原稿直接标为已校正；不下载本地识别/翻译模型。
3. 简洁清单风字幕用短句、紧凑直角黑底、白字与黄色关键词；按语种和阅读速度分句。沿用真实时间，不均分伪造逐词高亮。小数点、缩写和校正后的词必须正确显示。
   近景薄荷字幕风使用较大短句与描边字幕，按真实词时间显示薄荷绿；无词级时间时保留整句，禁用逐词高亮。开场标题可用换行分成多行圆角白色贴纸，默认标题上边缘位于画面高度的 3/4（1920 高画布的 y=1440）。预览标题出现期间人物的位置；仅当标题挡住眼睛时通过 `tokenOverrides.titleTop` 调整到不挡眼睛，挡住额头不需要调整。检查文字完整可读，字幕避免遮挡人物眼口。
   红条双图风使用红色横幅、白卡副标题和顶部两张并排图片，短句白色描边字幕按字幕cue切换；素材放入计划中，不复用示范视频的ETF文案或图片。
   奶油绿杂志分屏风按口播含义安排段落及颜色，使用低光学尺寸的衬线字保留清晰细笔画；圆角画中画和人物透明前景使用同一视频时间轴。生成透明前景后检查头发边缘、遮挡和时间同步，不把某次素材的裁切坐标当通用设置。
4. 按全文语义安排素材和清单；讲到哪里再揭示对应项或数值。素材、字幕不得压住眼口；原声从单个人物视频输出一次，插入视频静音。尊重参考的简洁程度，不继承复杂风格的强制素材数量或双语交付。
5. 图片、视频、音效只从Pixabay / Mixkit获取，Emoji可用官方Noto。普通意象直接素材网搜索并检查候选；略需定制、难搜或需要透明叠加的物件直接AI生图，按需要选择透明/非透明参数，不走“库存图再抠图”。GPT优先自身 `imagegen`；其他模型用自带RunningHub economy图片客户端。详见 [素材与图片生成](references/media.md)，不生成AI视频。

## 最短执行路径

以下 `<skill>` 表示本目录实际路径，工作路径由本次任务提供。

```text
python <skill>/scripts/transcribe_video.py --video INPUT.mp4 --out NEW_WORK/asr
python <skill>/scripts/prepare.py --video INPUT.mp4 --captions reviewed.json --plan plan.json --out NEW_PROJECT
```

识别后先由AI产出校正版 `reviewed.json` 和 `plan.json`，结构见 [工程数据](references/project-schema.md)。进入新工程运行 `npm ci`、`npm run check`，用 `node render.mjs stills --times 1,8,30` 看关键帧，必要时 `node render.mjs preview --start 0 --end 5` 看低清片段；检查后将工程 `status` 设为 `ready`，再 `node render.mjs video`。

多条视频分别准备校正字幕与内容计划，再集中执行：

```text
python <skill>/scripts/batch.py --manifest batch.json --install --render --npm-cache E:/Caches/npm
```

每条任务独立工程和输出；失败写报告并保留已成功任务，不把失败任务当成功，也不为失败识别循环请求。已准备工程不自动覆盖。

## 封面

每条正式导出都自动生成一张竖屏 JPG 封面，命名为 `成片名-cover.jpg`，保存在工程 `out/`。渲染器在 MP4 成功后，从同一时间线取 `cover.timeSeconds` 指定帧（默认视频中段），叠加与所选风格一致的大标题；标题默认取 `title`，也可在 plan 的 `cover:{"timeSeconds":12,"title":"封面标题"}` 单独设置。预览/关键帧检查不生成封面。检查封面人物是否被标题遮挡、文字是否完整；必要时调整封面时间或标题后重新导出。

## 交付与验证

交付完整MP4、自动生成的JPG封面、校正字幕、可编辑工程及已落地的本地素材。用手机大小检查字幕、人脸裁切和清单；确认封面标题、人脸、首尾、素材进出、数值揭示与原声时序；检查片长、音轨和是否黑帧。说明实际做过的验证，不声称没有执行的全片听审。共享skill包不包含用户视频、实际job、凭据、node_modules、浏览器和缓存；资源与安装要点见 [制作和批量运行](references/workflow.md)。
