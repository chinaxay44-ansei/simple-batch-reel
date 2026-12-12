# 可移植 Remotion 模板

这是无用户私有内容的示例工程。按实际项目复制整个 `remotion-template` 到新工作目录，不要在技能目录直接制作。需要 Node.js ^20.19、^22.13 或 >=24、npm、Python 3；ffprobe 用于检测媒体。四宫格裁切需要 Pillow。工程与视频相关下载、缓存默认放原视频所在文件夹的独立项目目录，用户指定位置优先。

1. 将口播视频和已核验图片放入新工程 `public/`；保持原始文件不变。`config.json` 中的所有素材路径以 `public/` 为根，使用正斜杠。禁止使用绝对路径、URL、查询参数、`..` 或符号链接指向 public 外部。渲染依赖 `staticFile()`，保留原始音轨。
2. 使用 `ffprobe` 读取视频宽高、帧率、真实时长，写入 `width`、`height`、`fps`、`durationSeconds`，设置 `video`；帧率必须是正整数；如为非整数帧率，应先适配实现并校验音画同步。导出时长为向上取整到帧，不得把源视频截断。移除 demo 数据；配置标题、分类、产品及字幕。
3. 从技能包执行 `python scripts/ranking/srt_to_captions.py <字幕.srt> --output <新的字幕.json>`，复制 JSON 数组到配置 `captions`。时间单位均为秒，相对原始音轨；根据核对的口播细化时间和文本，不得直接假定 ASR 无错。要求非重叠、按时间排序。
4. `rows` 是 `{id,label,color,textColor}`；红黑榜只需两行，纯点名可建中性行，不得编造等级。每个条目为 `{name,rowId,at,image}`：`at` 为实际发音时间，`image` 为 public 内相对路径，rowId 必须存在；`lane` 可选 0 或 1。配置里产品应按首次出现的时间排序，同一对象保留一次，落位顺序即数组顺序。不得延后开始掩盖密集点名冲突。
5. `layout` 是画面比例：boardTop/Bottom、boardLeft/Width、captionTop/Height、popTop、popScale；动画时间为 popInSeconds、holdSeconds、flySeconds，单位秒。按真实画面和内容重排，默认字幕借用空行，如相应行被产品占用需重新安排。两条弹出通道不能容纳密集并发时，修改模板或布局，不要改变口播同步或遗漏项目。模板不是全自动排版器。
6. 在技能包运行 `python scripts/ranking/validate_config.py <工程>/public/config.json --final`；修复错误并核对警告。脚本需要可执行的 ffprobe；没有时会提醒人工检查。验证通过仅是开始，仍须检查人脸、标识与不同时间的动态遮挡。
7. 按技能的共享依赖说明链接兼容环境；无兼容配置时仅在未链接的新工程运行 `npm ci`，再运行 `npm run check`、`npm run studio`。首次渲染 Remotion 可能下载其浏览器；使用现有依赖或设置当前机器的 npm 缓存和临时目录。执行 `node render.mjs OUTPUT_STEM` 同时导出 MP4 和 JPG 封面，再按盘点交付检查验收。可用 `cover:{"timeSeconds":5,"title":"标题"}` 选择封面帧和标题。`public/config.json` 允许作为模板示例预览，最终禁止交付 demo 项或无视频的假背景。

配置与实现是可修改的起点，不保证任何视频均适用：主动检查手机尺寸下的字体、标题换行、可见区域、落点、字幕与卡片的动态碰撞，并按需扩展。图片不得拉伸或遮住品牌标志。可将原始 SRT、人工修订记录和素材来源保留在项目中以便交接，但不要放入技能包。


红黑榜示例：两行内容较满时，可先尝试 boardTop=0.66、boardBottom=0.90、captionTop=0.91、captionHeight=0.07，并在实际画面检查字幕换行和平台边距；这只是起始值，并不保证适合所有素材。
