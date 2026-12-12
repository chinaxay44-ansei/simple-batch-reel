# 奶油绿杂志分屏风

风格 ID `editorial-split`。上半区为奶油色／深绿色背景、中央高对比衬线章节大字与斜体副标题，以及按真实词时间递进的短句；下方为顶部圆角的口播画面，透明人物头部越出画框。按口播语义编写章节和可选结尾卡，不能沿用样片的主题或判断；不强制生成图片。字幕、标题、面部及画框边缘均须在关键帧检查。

## 人物透明前景

使用 Python 3.10–3.12，安装 [requirements-segmentation.txt](../scripts/requirements-segmentation.txt)，需要 FFmpeg/ffprobe。任务相关输出和缓存默认放原视频旁的独立项目目录，用户指定位置优先。脚本使用 MediaPipe 内置人像分割模型，生成与原片同分辨率、同帧率、同起点的无声 VP9 透明视频：

```text
python <skill>/scripts/segment_speaker.py --video INPUT.mp4 --out WORK/head-alpha.webm
```

输入须为恒定帧率和偶数尺寸；如需转码，后续字幕与两层视频都必须使用转换后同一个源。默认不做固定裁切。必要时使用 `--largest-component` 清除分离的背景残留，但可能去掉与身体不相连的手；`--clip-top` 只在逐段预览证实安全时使用，可能裁掉抬头或头发。用 `--help` 查看阈值和选项。检查头发、细边和人物运动；不合格时调整遮罩或采用更准确的分割工具后重新检查，不能声称自动分割完美。

## 计划与渲染

先按通用流程识别和校正字幕，再为本条视频编写 `plan.json`。例子中的路径、文案和时间只是格式示意，须替换为本条素材及片长内的真实内容：

```json
{
  "style":"editorial-split", "status":"draft", "outputName":"clip",
  "title":"A short headline", "language":"en", "fps":25,
  "assets":{"head":"head-alpha.webm"},
  "editorial":{
    "headSrc":"head",
    "sections":[
      {"at":0,"title":"INTRO","subline":"the guide","dark":true},
      {"at":12,"title":"01","subline":"first point","dark":false}
    ],
    "outro":{"at":35,"eyebrow":"More","title":"NEXT STEP","subline":"Find out more"}
  }
}
```

`headSrc` 指向 `assets` 中的透明 WebM；其尺寸、帧率和时长须与源视频一致。章节按真实语义与时间递增、首项从 0 秒开始；`dark` 可单独指定，省略时按预设切换。`outro` 可省略，提供时在该时间切换为全屏人物及卡片，字幕仍保留。`title` 也供默认封面使用，可用 `cover` 单独设置。不要凭空增加 CTA 或数字。本渲染器不支持 `list`、`headlineChanges`、`inserts` 或 `emojis`；需要这些额外元素时先扩展渲染器，不能只填入计划。

按通用 `prepare.py` 生成独立工程；本风格随包提供 Bodoni Moda 的正体与斜体，固定低光学尺寸以保证细笔画清晰。字形覆盖不足时 `font` 需指定 regular、bold、italic 三份本地字体并检查效果。`speaker.scale/x/y` 及 `tokenOverrides.imageY/imageHeight/speakerOffsetY/stickerY` 可按实际源画面调整，同时保持人物两层对齐。预览章节切换、字幕最长的一句、不同头部位置及片尾，确认边缘、字体和原声后按通用 `render.mjs video` 输出 MP4 与封面。多条任务可分别生成前景与校正计划后使用 `batch.py`。
