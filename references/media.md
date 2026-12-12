# 素材

普通图片、实拍、音乐和音效只用 Pixabay / Mixkit，Emoji 用 Noto。需要定制、难搜到或要透明底的物件，直接用 AI 生成，不要先搜库存图再抠图。

需要图片时，至少 80% 的不同图片要为本条视频重新搜索或生成。同一张图重复出现只算一张。风格默认无图或用户说不加图时，就不加。

## 搜索与下载

```text
python <skill>/scripts/media_assets.py pixabay-search --query "students classroom" --kind photo --out WORK/candidates/classroom.json
python <skill>/scripts/media_assets.py pixabay-search --query "stock market trading" --kind video --out WORK/candidates/trading.json
python <skill>/scripts/media_assets.py download --url <候选URL> --out WORK/media/photo.jpg --source-page <素材页> --provider Pixabay
```

- 看过候选缩略图再选，实拍视频要抽帧确认主体和构图。
- Mixkit 从官方素材页拿下载地址，用同样的 `download` 命令，`--provider Mixkit`。
- 来源会自动记进 `sources.json`。
- 背景音乐挑节奏平稳、没有人声的曲子，填到计划的 `music` 字段。

## Emoji

```text
python <skill>/scripts/media_assets.py noto --codepoint 1f4a1 --format gif --out WORK/media/idea.gif
```

并不是所有 Emoji 都有动画版。没有动画版时，换一个合适的。

## AI 生图

- **GPT**：直接用内置 imagegen。贴纸设 `transparent_background:true`，生成后复制到任务目录。
- **其他模型**：用 RunningHub（`RUNNINGHUB_API_KEY`）。

```text
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/basket-01 --prompt-file prompt.txt --resolution 1k --aspect-ratio 1:1
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/sticker-01 --prompt-file prompt.txt --background transparent --require-alpha
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/edit-01 --mode edit --image source.png --prompt-file prompt.txt
python <skill>/scripts/runninghub_image.py resume --workdir WORK/jobs/basket-01
```

- 每个 job 目录只提交一次，中断后用 `resume` 继续，不要重新提交。
- 透明贴纸用 `media_assets.py inspect` 确认真的有透明像素。
