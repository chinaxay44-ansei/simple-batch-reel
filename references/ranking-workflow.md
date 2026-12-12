# 产品盘点与分级榜

适用于逐一点名、S/A/B分级、红黑榜。分类、文案和素材由实际口播确定，不能照搬示例。此模式有独立 Remotion 工程和 `public/config.json`，不使用清单风的 `plan.json`、`prepare.py` 或 `batch.py`；批量时每条复制独立工程，逐条校验和渲染。

1. 识别参考、口播和字幕，探测时长、尺寸、帧率与音轨；如为新参考，按新增风格流程每2秒抽帧观察。使用总技能 `scripts/transcribe_video.py` 或用户字幕，AI逐条对照原音校正、保留原稿；确定每个对象的准确名称、实际发音时刻和口播明确的分类。分类不清时不要猜，继续其他工作并询问。
2. 按总技能的素材策略取得对象图：普通意象从 Pixabay/Mixkit，定制或透明图直接生图；用户提供产品图优先。品牌与代码需逐个核对，无法确定时如实标注。图片放入该任务工程 public 内，必要时按参考使用透明素材。四宫格若使用，先人工核对每格对应，再用 `scripts/ranking/crop_grid.py --help` 检查裁切方式；单图不切宫格。
3. 复制 `<skill>/assets/ranking-template/` 到原视频所在文件夹内以视频名命名的新任务工程（用户另有指定时按指定执行，不能覆盖）。将源视频和实际图片放 `public/`；按模板 [配置说明](../assets/ranking-template/README.md) 设置 `config.json` 的视频、标题、`rows`、`items`、`captions` 和 `layout`。用 `python <skill>/scripts/ranking/srt_to_captions.py INPUT.srt --output captions.json` 将校正后的SRT转换；复制数组到配置。相同视频时间轴上，每个 item 的 `at` 是真实点名时间、`rowId` 为口播所属分类；密集点名按时间分配通道，不可提前或延后显示来掩盖冲突。
4. 弹出卡片停留、缩小飞入所属常驻栏并一直保留；字幕无黑底，保证可读，避免遮住眼睛、已有条目或其他卡片。校验 `python <skill>/scripts/ranking/validate_config.py PROJECT/public/config.json --final`，修复错误并检查警告。模板依靠通道排程，密集点名、长名字或类别内容多时需要人工调整版式甚至扩展代码，不能把校验通过等同视觉验收。
5. 按[共享依赖与目录](shared-workspace.md)链接盘点模板兼容的共享依赖；无兼容配置时仅在未链接工程运行 `npm ci`。运行 `npm run check`，检查关键帧和预览。`node render.mjs OUTPUT_STEM` 导出 `out/OUTPUT_STEM.mp4` 与 `out/OUTPUT_STEM-cover.jpg`；可在配置增加 `cover:{"timeSeconds":5,"title":"简短标题"}`，省略时取中段和视频标题。封面取包装后的时间线画面并叠加同风格大标题，检查人物和文字遮挡。
6. 按 [盘点交付检查](ranking-quality.md) 核对每个条目、密集入场、落位、字幕、人脸、首尾和音轨，交付视频、封面、字幕及包含实际本地素材的可编辑工程。模板的 demo 占位不能用于最终成片。仅本模式逐项目运行，不声称接入已有批处理命令。
