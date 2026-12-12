# 产品盘点与分级榜

适用于逐一点名、S/A/B 分级和红黑榜：条目随口播弹出，然后飞入所属分类栏并一直保留。这个模式有独立模板 `assets/ranking-template/`，使用 `public/config.json`，不走 `prepare.py` / `batch.py`。批量时每条复制一个独立工程。

1. **字幕**：识别并校正。确定每个对象的准确名称、实际点名时刻和口播里说的分类。分类不清楚时问用户，不要猜。
2. **图片**：用户提供的产品图优先。普通物件从 Pixabay / Mixkit 找，定制或透明图用 AI 生成。四宫格图先核对每格内容，再用 `scripts/ranking/crop_grid.py` 裁切。
3. **建工程**：
   - 把模板复制到视频旁的 `<视频名>_包装`，视频和图片放进 `public/`。
   - 按模板 [README](../assets/ranking-template/README.md) 填写 `config.json`：视频、标题、`rows`、`items`、`captions`、`layout`。
   - 字幕用 `python <skill>/scripts/ranking/srt_to_captions.py INPUT.srt --output captions.json` 转换。
   - 每个 item 的 `at` 填实际点名时间，`rowId` 填它所属的分类。
4. **排版**：
   - 字幕不加黑底，不要遮住眼睛和已入榜的卡片。
   - 点名密集时，调整通道、尺寸或布局，不要把条目推迟到错误的时间出现。
   - `python <skill>/scripts/ranking/validate_config.py PROJECT/public/config.json --final` 可以快速查出配置错误。
5. **导出**：
   - 按[共享依赖](shared-workspace.md)链接依赖，用 `npm run studio` 预览。
   - `node render.mjs OUTPUT_STEM` 导出 `out/OUTPUT_STEM.mp4` 和 `-cover.jpg`；封面可以用 `cover:{"timeSeconds":5,"title":"简短标题"}` 指定。
