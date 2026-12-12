# 新增风格

用户给了新参考，或者要求的包装和现有风格明显不同时：

1. **分析参考**：每 2 秒抽一帧，拼成汇总图。

   ```text
   python <skill>/scripts/sample_reference.py --video reference.mp4 --out WORK/reference
   ```

   记录这些内容：
   - 人物比例；
   - 标题和副题；
   - 字幕的字重、字号、位置、底框和关键词样式；
   - 素材尺寸、清单、切换方式和动作。
2. **先做样片**：用用户的一条口播在独立工程里做完整视频，和用户一起调到满意。
3. **再沉淀**：
   - 差异能用参数表达的，加 `styles/<id>.json`，再登记到 `styles/index.json`。
   - 结构不同的，在 `template/src` 写新的 renderer，在 `Root.tsx` 注册，同时给 `Cover` 配好同风格的封面标题。
   - 可以复用 `src/fx/` 里的音乐、推镜和缓推。
   - 题材文案、时长和具体素材不要写进模板。
4. 用 `prepare.py` 在新目录重建样片，确认能正常渲染。
