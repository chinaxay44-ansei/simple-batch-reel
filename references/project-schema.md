# 工程数据

时间一律用秒，从视频起点 0 开始算。

## reviewed.json（校正字幕）

```json
{
  "reviewed": true, "language": "en",
  "captions": [{"text":"Spread your risk","start":1.2,"end":2.4,"words":[
    {"text":"Spread","start":1.2,"end":1.5},{"text":"your","start":1.5,"end":1.8},{"text":"risk","start":1.8,"end":2.4}
  ]}]
}
```

- cue 按时间排序，不能重叠。
- `words` 可省略；如果提供，用空格连起来必须等于 `text`。
- 没有 `words` 时显示整句，关键词用静态颜色标出。
- 中文按语义分句，需要时用 `\n` 换行。

## plan.json

```json
{
  "style":"clean-list","status":"draft","language":"en","direction":"ltr","fps":25,
  "title":"A short headline","subline":"(one small subtitle)",
  "cover":{"timeSeconds":12,"title":"A bold cover headline"},
  "speaker":{"scale":1.1,"x":0,"y":-60,"camera":{"punch":"auto","punchScale":1.08}},
  "keywords":["risk","0.5"],
  "list":[{"at":1.2,"text":"FIRST POINT"},{"at":4.6,"text":"NEXT POINT"}],
  "assets":{"photo":"media/photo.jpg","clip":"media/clip.mp4","sticker":"media/transparent.png","emoji":"media/idea.gif","pop":"media/pop.wav","bed":"media/music.mp3"},
  "inserts":[
    {"start":1.2,"end":3.4,"kind":"image","src":"photo"},
    {"start":4.6,"end":6.5,"kind":"video","src":"clip","trim":1},
    {"start":7,"end":9,"kind":"sticker","src":"sticker"}
  ],
  "emojis":[{"src":"emoji","start":3.4,"end":4.6,"x":810,"y":1300,"size":120}],
  "sounds":[{"src":"pop","start":1.2,"volume":0.14}],
  "music":{"src":"bed","volume":0.18,"duck":0.35}
}
```

| 字段 | 说明 |
|---|---|
| `assets` | 素材 key → 本地文件路径（相对 plan）。prepare 会把它们复制进工程 |
| `speaker` | `scale` 是人物缩放，`x/y` 是在 1080×1920 画布上的平移像素 |
| `speaker.camera` | 可选推镜：`punch` 取 `auto` 或 `off`；`punchScale` 1–1.25（默认 1.12）；`drift` 0–0.1；`minHold` 是最短镜头秒数（默认 2.4）；`grade` 取 `none` / `clean` / `warm` / `cinematic`；`vignette` 0–1。editorial-split 不支持 |
| `music` | 可选背景音乐：`src` 填素材 key，`volume` ≤0.6（默认 0.22），`duck` ≤0.7（默认 0.32），另有 `fadeIn`、`fadeOut`、`trimBefore`、`loop`。按字幕时间自动避让人声 |
| `keywords` | 字幕里要变色的关键词 |
| `list` | 编号清单，`at` 是出现时间；可以为空 |
| `headlineChanges` | `[{at,title,subline?}]`，在 CTA 等位置更换标题 |
| `cover` | 可选，封面取帧时间和封面标题，默认取视频中段和 `title` |
| `outputName` | 一般省略，默认是 `<原视频名>_包装后` |
| `font` | `{regular, bold, italic?}` 本地字体，要能覆盖全部可见文字 |
| `tokenOverrides` | 只能改所选预设里已有的键，用于单条微调 |

### inserts

| kind | 数据 | 用法 |
|---|---|---|
| `image` | src；`motion`: `kenburns`（默认）/ `static` | 照片或截图，默认缓推 |
| `video` | src，`trim` 可选 | 实拍，静音播放 |
| `sticker` | src | 必须真的带透明 Alpha |
| `tiles` | `tiles:[{text,color?}]` | 一排少字要点块 |
| `card` | eyebrow?, text, suffix? | 单个数字或关键词卡 |
| `document` | text, eyebrow? | PDF 等资料引导卡 |

- 每个 insert 都可以设 `x`、`y`、`width`、`height`、`fit`（`contain` 或 `cover`）。
- `card` 支持 `phases:[{at,text,...}]`，其中 `at` 是全片绝对时间，讲到某个数值时再切换。

## 各风格限制

- **closeup-mint**：默认不加 inserts 和 emojis。`title` 用 `\n` 分行。标题出现时间由 `tokenOverrides.titleDelay` / `titleDuration` 控制，位置由 `titleTop` 控制（默认 1440）。不支持 `list` 和 `headlineChanges`。
- **news-banner**：`title` 是红条标题，`subline` 是白卡副标题。顶部两张图用两个 `image` insert 指定位置，通常从 0 秒显示到片尾，示例见 [news-banner-example.json](news-banner-example.json)。不支持 `list` 和 `headlineChanges`。
- **editorial-split**：用 `editorial` 字段，见 [editorial-split.md](editorial-split.md)。不支持 list、inserts、emojis 和 camera。
