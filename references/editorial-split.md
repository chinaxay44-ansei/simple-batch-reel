# 奶油绿杂志分屏风 `editorial-split`

上半部分是奶油色或深绿色的底，中间放高对比衬线章节大字和斜体副标题，字幕按真实词时间逐词出现。下半部分是顶部圆角的口播画面，透明的人物头部会越出画框。章节按口播语义来写，不强制加图。

## 人物透明前景

需要 Python 3.10–3.12，先安装 [requirements-segmentation.txt](../scripts/requirements-segmentation.txt)：

```text
python <skill>/scripts/segment_speaker.py --video INPUT.mp4 --out WORK/head-alpha.webm
```

- 输出是和原片同尺寸、同帧率的透明 VP9 WebM。输入要是恒定帧率、偶数尺寸；如果要转码，字幕和两层视频都用转码后的同一个文件。
- `--largest-component` 能清掉不相连的背景残留，但可能把手也去掉。`--clip-top` 只在预览确认安全时再用。
- 生成后检查头发边缘和人物运动。

## 计划

```json
{
  "style":"editorial-split","status":"draft","outputName":"clip","title":"A short headline","language":"en","fps":25,
  "assets":{"head":"head-alpha.webm","bed":"media/music.mp3"},
  "music":{"src":"bed"},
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

- 章节从 0 秒开始，按时间递增。`dark` 省略时会自动交替。
- `outro` 可省略；如果提供，到时间后切成全屏人物加卡片。
- 不支持 `list`、`headlineChanges`、`inserts`、`emojis` 和 `speaker.camera`。
- 字体默认用随包的 Bodoni Moda 正体和斜体。如果要换字体，`font` 需要提供 regular、bold、italic 三份。
- 可调的参数：
  - `speaker.scale/x/y`；
  - `tokenOverrides` 里的 `imageY`、`imageHeight`、`speakerOffsetY`、`stickerY`。
  - 两层人物会一起移动，始终对齐。
