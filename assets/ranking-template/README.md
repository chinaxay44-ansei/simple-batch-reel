# 盘点模板

复制到新工程后再制作，不要直接在技能目录里改。

1. 口播视频和图片放进 `public/`。`config.json` 里的路径都以 `public/` 为根，使用正斜杠。
2. 用 ffprobe 读出 `width`、`height`、`fps`、`durationSeconds`，填好 `video`，删掉 demo 数据。
3. `captions`：用 `scripts/ranking/srt_to_captions.py` 把校正后的 SRT 转成数组，单位是秒。
4. `rows`：`{id,label,color,textColor}`。红黑榜两行就够；纯点名可以只建一个中性行，不要编造等级。
5. `items`：`{name,rowId,at,image,lane?}`。`at` 是实际点名时间，按首次出现顺序排列；`lane` 取 0 或 1，用来分开密集的弹出。
6. `layout`：
   - 位置，按画面比例填：`boardTop/Bottom`、`boardLeft/Width`、`captionTop/Height`、`popTop`、`popScale`；
   - 动画时长，单位秒：`popInSeconds`、`holdSeconds`、`flySeconds`。

   红黑榜内容较满时，可以从 `boardTop=0.66, boardBottom=0.90, captionTop=0.91, captionHeight=0.07` 开始调。
7. `npm run studio` 预览，`node render.mjs <原视频名>_包装后` 导出 MP4 和封面（`_封面.jpg`）。用 `cover:{"timeSeconds":5,"title":"标题"}` 指定封面。
