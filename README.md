# simple-batch-reel · 简洁批量口播包装

把已有的真人或数字人口播视频，按已确认的风格快速、批量包装成竖屏短视频：加字幕、标题、清单、图片和背景音乐。交付 MP4、封面、校正字幕和可编辑的 Remotion 工程。默认只做原语言版，保留原声。

## 风格

| 风格 | 特点 |
|---|---|
| **简洁清单风** `clean-list` | 白色标题、递进编号清单、黑底白黄字幕、下方素材轮换 |
| **近景薄荷字幕风** `closeup-mint` | 人物近景、开场白底标题、居中描边字幕和薄荷绿逐词强调，默认不加图片 |
| **红条双图风** `news-banner` | 顶部并排图片、红色标题条、白色副标题卡、白字描边字幕 |
| **奶油绿杂志分屏风** `editorial-split` | 衬线章节大字、上方字幕、下方圆角人物画面，人物头部穿出画框 |
| **盘点分级榜** | 对象随口播弹出，飞入分类栏并保留，适合分级榜和红黑榜 |

所有风格都可以：
- 加一条背景音乐，人说话时自动压低；
- 让插入的照片缓慢推拉（Ken Burns）；
- 可选人物推镜，在句首交替推近。

## 使用

把仓库放进 AI 工具的 skills 目录，或者直接让 AI 读取 [SKILL.md](SKILL.md)：

> 使用 $simple-batch-reel，按简洁清单风批量包装这个文件夹里的口播视频。

环境：Python 3.10+、Node.js 22.13+、npm、FFmpeg/ffprobe。

```sh
python -m pip install -r scripts/requirements.txt
python scripts/doctor.py --workdir /path/to/reel-work
```

API Key 先从环境变量读取：`GROQ_API_KEY`、`DEEPGRAM_API_KEY`（字幕识别），`PIXABAY_API_KEY`（素材搜索），`RUNNINGHUB_API_KEY`（AI 生图）。环境变量里没有时，AI 会在对话里向你要 Key，并且只对当次命令生效。Key 不要写进任何文件。

AI 识别并校正字幕、写好每条视频的计划后，运行：

```sh
python scripts/prepare.py --video input.mp4 --captions reviewed.json --plan plan.json
cd input_包装
node render.mjs preview --start 0 --end 5
node render.mjs video        # 先把 project.json 的 status 改成 ready
```

批量：`python scripts/batch.py --manifest batch.json --shared-root <共享目录> --render`。

详见[制作与批量](references/workflow.md)、[工程数据](references/project-schema.md)、[盘点流程](references/ranking.md)和[新增风格](references/add-style.md)。

测试：`python -m unittest discover -s tests`
