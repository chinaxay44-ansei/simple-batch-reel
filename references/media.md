# 素材、Emoji和图片生成

脚本是自包含副本，沿用talking-head-reel工具调用机制，运行不需要那份skill。普通图片/视频/音效只用Pixabay、Mixkit；Noto用于Emoji；定制图片按下述AI路径。

## 每条视频的图片选用

当风格或用户要求使用图片时，按本条口播的内容规划图片：示例工程中的图片最多约 20%，至少约 80% 从 Pixabay / Mixkit 重新寻找或针对本条内容生成。以本条视频使用的不同图片为分母，同一图片重复出现或换尺寸只算一张；新图数量按总数的 80% 向上取整，例如 2 张图需 2 张新图，5 张图至少 4 张新图。将素材标记为「示例复用」「本次新搜索」或「本次新生成」，在交付前核对数量及内容匹配度。用户明确提供并要求使用的图片按用户指示处理。用户明确不加图片或风格默认无图片时，保持无图片，不为比例强加素材。

## 搜索和下载

阅读/上班/交易/储蓄等普通意象用素材网。定制、难搜或要透明物件时直接AI生图，不先搜库存图再抠图。

```text
python <skill>/scripts/media_assets.py pixabay-search --query "students classroom" --kind photo --out WORK/candidates/classroom.json
python <skill>/scripts/media_assets.py pixabay-search --query "stock market trading" --kind video --out WORK/candidates/trading.json
python <skill>/scripts/media_assets.py download --url SELECTED_HTTPS_URL --out WORK/media/photo.jpg --source-page SELECTED_PAGE --provider Pixabay
python <skill>/scripts/media_assets.py inspect --file WORK/media/photo.jpg
```

SELECTED参数替换为候选真实值。查看候选缩略图，实拍视频抽帧检查主体、构图、尺寸/时长，不机械用第一条。Mixkit从官方素材页取得真实下载URL，沿用download并填provider Mixkit，不假设搜索API。音效也在两站选。

Pixabay读PIXABAY_API_KEY，候选默认在输出旁缓存24小时。下载写.partial，完成后解码/ffprobe和SHA256检查，记同目录sources.json再改名；HTML不能伪装媒体。已有素材仅在收据Hash一致且再次解码成功时复用。瞬时错误最多三次，认证/404不反复请求。并行任务分目录下载后汇总。

## Emoji

```text
python <skill>/scripts/media_assets.py noto --codepoint 1f4a1 --format gif --out WORK/media/idea.gif
python <skill>/scripts/media_assets.py noto --codepoint 1f680 --format gif --out WORK/media/rocket.gif
```

用官方索引确认动画存在后取本地GIF，不是所有Unicode都有动画。有意选择备用可传 `--fallback CODEPOINT`；缺失时选合适替代，不静默删元素。模板用@remotion/gif按帧同步。

## GPT自身生图

GPT有内置imagegen时直接使用。透明贴纸设 `transparent_background:true`，整幅图片设false，无需另提供OpenAI API Key。复制结果到本任务目录并保存提示词/来源，不只引用工具默认目录。inspect确认实际hasTransparentPixels:true并肉眼看主体完整；全透明空图、烘焙棋盘格、RGBA但不透明都不算合格。不要用代码假画替代期望的图片。

## 其他模型：RunningHub备用

用户指定展示名映射真实HTTP路径：

| 展示名 | /openapi/v2/后路径 |
|---|---|
| gpt-image-2.0/text-to-image/economy | rhart-image-g-2/text-to-image |
| gpt-image-2.0/edit/economy | rhart-image-g-2/image-to-image |

官方：[文生图](https://www.runninghub.ai/call-api/api-detail/2046514150500524033)、[编辑](https://www.runninghub.ai/call-api/api-detail/2046503667076751361)。只用这两个图片模型，不调用AI视频。脚本读RUNNINGHUB_API_KEY；参数prompt、aspectRatio、resolution，编辑imageUrls（最多10张，每张30MiB）。

```text
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/basket-01 --prompt-file WORK/basket-prompt.txt --resolution 1k --aspect-ratio 1:1
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/sticker-01 --prompt-file WORK/sticker-prompt.txt --background transparent --require-alpha
python <skill>/scripts/runninghub_image.py submit --workdir WORK/jobs/edit-01 --mode edit --image WORK/source.png --prompt-file WORK/edit-prompt.txt
```

透明参数是原工具pass-through，官方页未列该参数，必须以实际返回Alpha验收，不保证服务遵从。失败保留图片和状态，不改库存图抠图、不偷偷换模型。每个持久job只提交一次；提交中断结果不明不自动重发。

```text
python <skill>/scripts/runninghub_image.py resume --workdir WORK/jobs/basket-01
python <skill>/scripts/runninghub_image.py download --workdir WORK/jobs/basket-01
```

resume只查已有taskId；download复用保存结果URL。下载失败先恢复同任务，不重复生图。明确要新结果才用新job目录。请求有界等待并保留状态，参数用--help查看；分享skill不带实际jobs。
