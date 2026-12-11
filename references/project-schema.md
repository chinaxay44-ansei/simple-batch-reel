# 工程数据

所有时间用视频起点为0的**秒**。plan、字幕与素材属于每条任务；template不写业务文案。

可复制 [plan-example.json](plan-example.json) 再替换任务文案、时间和资产路径；这是字段示例，不是自动适配任意片长的默认分镜。

## 校正字幕

```json
{
  "reviewed":true,
  "language":"en",
  "captions":[{"text":"Spread your risk","start":1.2,"end":2.4,"words":[
    {"text":"Spread","start":1.2,"end":1.5},
    {"text":"your","start":1.5,"end":1.8},
    {"text":"risk","start":1.8,"end":2.4}
  ]}]
}
```

示例内容和时间必须换成本次实际内容。cue非空、正序、不交叠，`0<=start<end<=片长`，文字无乱码。words可省略；提供时用空白连接须等于校正后的cue.text，不能让原始words覆盖新text。句内轻微ASR起点回退可保留，不均分时间伪造逐词识别。无words时显示完整短句及静态关键词。CJK按语义分句，必要时显式换行。

## plan

```json
{
  "style":"clean-list","status":"draft","outputName":"clip-01",
  "language":"en","direction":"ltr","fps":25,
  "title":"A short headline","subline":"(one small subtitle)",
  "cover":{"timeSeconds":12,"title":"A bold cover headline"},
  "speaker":{"scale":1.1,"x":0,"y":-60},
  "keywords":["risk","0.5"],
  "list":[{"at":1.2,"text":"FIRST POINT"},{"at":4.6,"text":"NEXT POINT"}],
  "assets":{"photo":"media/photo.jpg","clip":"media/clip.mp4","sticker":"media/transparent.png","emoji":"media/idea.gif","pop":"media/pop.wav"},
  "inserts":[
    {"start":1.2,"end":3.4,"kind":"image","src":"photo"},
    {"start":4.6,"end":6.5,"kind":"video","src":"clip","trim":1},
    {"start":7,"end":9,"kind":"sticker","src":"sticker"}
  ],
  "emojis":[{"src":"emoji","start":3.4,"end":4.6,"x":810,"y":1300,"size":120}],
  "sounds":[{"src":"pop","start":1.2,"volume":0.14}]
}
```

按片长删除不适用的示例。title/subline短，正文来自实际口播；list可为空，不强制四项。`headlineChanges:[{at,title,subline?}]` 在CTA等位置改标题。fps选适合源视频的值。x/y是1080×1920画布像素平移，scale是人物缩放，先看关键帧再调整。

`cover`可选；省略时使用口播标题，并从视频中段取帧。正式渲染MP4后自动生成同名 `-cover.jpg`，按当前风格叠加大标题。指定 `timeSeconds` 可选取避开动作、字幕或人物的画面，`title` 可用更短、更适合封面的标题。封面帧必须落在视频时长内。

`closeup-mint` 默认不使用图片，省略 `inserts` 和 `emojis`；用户特别要求时可按需配置。用 `title` 中的 `\n` 分行显示开场白底标题，`tokenOverrides.titleDelay` 和 `titleDuration` 控制出现时刻与持续秒数；省略 `list` 和 `headlineChanges`。`titleTop` 为画布像素，默认 1440，即 1920 高画布的 3/4 处，代表标题上边缘。检查标题出现期间是否挡住人物眼睛：只有挡住眼睛时才通过 `tokenOverrides.titleTop` 调整；挡住额头无需调整。检查长标题和副标题没有超出画面，合理换行或缩短文案。字幕居中并按真实词级时间变色，没有词级时间时整句显示。根据实际人物调整 `speaker.scale/x/y` 与字幕位置。默认使用随包字体；如需接近样片的粗窄字体，可通过 `font.regular` / `font.bold` 指定本地字库，确保覆盖大写字幕和所有文字。

`news-banner` 使用 `title` 作为红条大标题、`subline` 作为白卡副标题，必须省略 `list` 和 `headlineChanges`，prepare会拒绝这个renderer未实现的字段。顶部双图是每条任务自己的素材：在 `assets` 声明两张图片，并在 `inserts` 用 `kind:"image"` 指定本地文件、时间范围及 `x/y/width/height`；建议从 `start:0` 显示至片尾。标题保持短句，保证单行适配红条。字幕用较大白字和黑描边，不做逐词变色；按语义分短句。完整字段示例见 [news-banner-example.json](news-banner-example.json)。

`editorial-split` 使用 `editorial.headSrc`、`sections` 和可选 `outro` 描述人物前景与章节。素材制作、字段示例、可调参数和检查步骤见 [杂志分屏制作](editorial-split.md)。

assets只收本地路径，路径相对plan，可用本地绝对路径；先下载再登记，不把URL留给renderer。src引用asset key；prepare复制到public/assets/media并替换成工程相对路径。`font:{regular:"fonts/regular.ttf",bold:"fonts/bold.ttf"}` 覆盖默认字体，路径相对plan，必须覆盖全部可见文字。

`tokenOverrides`只允许所选预设已有键，用于本条人物位置等微调，不用它声明未验证风格。

| kind | 数据 | 用法 |
|---|---|---|
| image | src | 照片/截图，下方素材槽 |
| video | src, trim可选 | 真实素材视频，静音 |
| sticker | src | 实际含透明Alpha的图片 |
| tiles | tiles:[{text,color?}] | 少字横向要点块 |
| card | eyebrow?, text, suffix? | 单层数字/关键词卡 |
| document | text, eyebrow? | PDF等引导卡 |

insert可设x,y,width,height,fit。fit为contain/cover；透明贴纸用contain，照片保持合理比例。card支持 `phases:[{at,text,eyebrow?,suffix?}]`，at是**全片绝对秒**，讲到数值时才切换；不是相对卡片时间。所有时间在视频/元素范围内，视频trim与时长匹配。

emojis推荐官方Noto GIF，按帧同步；sounds是本地Mixkit/Pixabay音效，轻音量。prepare后的project.json包含style实际tokens、探测片长/尺寸、校正字幕、字体及本地素材。renderer不支持时明确报错。正式video只接受ready，draft可导stills/preview。
