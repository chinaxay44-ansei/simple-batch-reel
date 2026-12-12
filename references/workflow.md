# 制作和批量运行

## 环境和目录

Python 3.10+、Node.js（按模板package.json的engines）、npm、FFmpeg/ffprobe/curl。安装Python依赖：`python -m pip install -r <skill>/scripts/requirements.txt`。素材验证用Pillow，字形覆盖用fontTools。默认字体随skill携带；含缺失字形时，在plan.font指定两份完整本地字体，不靠系统回退掩盖。

`python <skill>/scripts/doctor.py --workdir <视频旁的准备目录>` 只读检查依赖、磁盘空间和环境变量是否设置，不输出Key值。

默认在每条原视频所在文件夹内建立以视频名命名的独立项目，用户指定路径优先。识别和分镜可先放视频旁独立准备目录（prepare 要求工程输出目录尚不存在），完成后将字幕、计划及来源记录保存在对应工程中。模板渲染将TEMP/TMP放工程内部；不要把任务素材放skill的template或assets里。共享依赖的匹配、链接及安装见[共享依赖与目录](shared-workspace.md)。

运行时环境变量：`GROQ_API_KEY`、`DEEPGRAM_API_KEY`、`PIXABAY_API_KEY`；需要RunningHub图片备用时用 `RUNNINGHUB_API_KEY`。由当前环境提供，分享包不携带本次测试值。

## 一条视频

1. ffprobe确认片长、尺寸、帧率、音轨，查看首中尾人物位置。默认不剪改口播内容、不改变起点。
2. `transcribe_video.py --video VIDEO --out NEW_WORK/asr [--language en]`。先Groq，失败自动Deepgram，每个服务一次；保留原始响应、原始SRT和result记录。两者失败则报告具体失败，不静默生成无字幕成品。目录必须新建。
3. AI完整阅读、校正错词；按真实词时间重排短句，英文通常2–5词，其他语种按短语/阅读速度处理。输出 [工程数据](project-schema.md) 的reviewed.json。`reviewed:true` 表示实际完成AI校正，不是脚本默认值。已有用户字幕可跳过API，但仍需检查。
4. 根据全文制作每条视频自己的plan、搜索/生成素材。可复用风格字体、布局和过渡，不能复用另一条口播的文案和时序；需要图片时核对示例复用约 20% / 本次新图约 80% 的比例，具体计数及无图片风格规则见 [media.md](media.md)。
5. `prepare.py --video VIDEO --captions reviewed.json --plan plan.json [--out NEW_PROJECT]`。输入路径相对当前命令目录；plan内素材/字体相对plan文件。脚本复制模板、原视频、素材和字体，校验后写自包含project.json。缺文件、缺字、时间越界和错误透明贴纸明确失败。已有输出不覆盖。
6. 按[共享依赖与目录](shared-workspace.md)为新工程链接兼容依赖，或在未链接工程独立安装；然后运行 `npm run check`。`node render.mjs stills --times 1,8,30` 看片长内关键帧；`node render.mjs preview --start 0 --end 5` 看动作和声音。按 SKILL.md 的 Instagram 安全区检查核心要素完整范围和人物运动；预设不自动保证合规，必要时调整工程再复验。检查清单首次揭示、素材切换、最长字幕、结尾和数值出现。
7. 当前AI完成QA后把project.json的status从draft改为ready，正式导出 `node render.mjs video`。渲染成功后同一命令会从`cover.timeSeconds`指定的成片时间线帧生成同名 `-cover.jpg`，默认取中段并叠加与风格一致的大标题。检查封面核心内容的安全区、完整性与人物遮挡；如需换帧或缩短标题，改project.json的cover后重渲染到新输出名。预览及stills仅供检查，不产出封面。这是制作状态，不额外要求用户批准每条日常批次；新增风格才按用户要求先调样片再沉淀。

## 一批视频

先为每条准备识别、校正、素材和plan。符合当前用户授权时可用多Agent独立准备；不同任务用独立目录。批量渲染顺序隔离任务，避免吃满机器。按每条视频单独核对示例图片复用比例；符合多条文案的新搜或新生成素材可在同一批次复用，不机械重复下载。

也可先批量识别：`batch.py --manifest asr-batch.json --asr-only`，manifest中的jobs改为 `[{"id":"clip-01","video":"inputs/01.mp4","asrOut":"asr/01","language":"en"}]`。asrOut须不存在；该模式不能组合install/render。完成仍为raw_requires_ai_review，必须AI逐条校正再准备工程。

```json
{
  "jobs": [
    {"id":"clip-01","video":"inputs/01.mp4","captions":"plans/01-reviewed.json","plan":"plans/01-plan.json"},
    {"id":"clip-02","video":"inputs/02.mp4","captions":"plans/02-reviewed.json","plan":"plans/02-plan.json"}
  ]
}
```

job路径相对manifest，id及out应唯一，out必须不存在。省略 out 时默认在各自视频旁创建 `<视频名>_包装`；显式 out 优先；若目录已存在会报错，不会覆盖。plan最终ready才能 `--render`；草稿批次先只准备，逐条QA后从工程导出。

```text
python <skill>/scripts/batch.py --manifest batch.json
python <skill>/scripts/batch.py --manifest new-batch.json --shared-root <共享工程目录> --render
```

`--shared-root` 在每个新工程链接精确兼容的共享依赖；`--install` 是独立安装回退，两者互斥，不得在链接后安装。`--render` 导出视频和对应封面；不要对已创建out重新prepare。成功工程从工程内继续render，失败任务按报告修正后选新out。`--report PATH` 指定报告；默认manifest同级生成带时间戳报告。一条失败继续后续任务，最终有失败则非零退出。

## 迁移与分享

复制整个skill目录到另一机器或skills目录，安装上述运行环境/依赖并设置所需环境变量。无需原作者工程、其他skill、固定盘符或用户绝对路径。只带skill本体，不带示范原视频、任务素材、ASR音轨、真实图片jobs、npm包、浏览器或缓存。可编辑任务工程则随交付带齐实际素材、字体和锁文件，接收者用npm ci重装。
