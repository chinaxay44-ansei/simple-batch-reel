# 制作与批量

## 环境

Python 3.10+、Node 22.13+、npm、FFmpeg/ffprobe。`python -m pip install -r <skill>/scripts/requirements.txt`。`scripts/doctor.py --workdir <目录>` 可查依赖、磁盘空间和 Key 是否已设置。

## 一条视频

1. ffprobe 看时长、尺寸、帧率和人物位置。不剪口播、不改起点。
2. 识别：

   ```text
   python <skill>/scripts/transcribe_video.py --video V --out <视频名>_准备/asr [--language en]
   ```

3. 校正：改错词，按词时间重排短句（英文一般 2–5 词），写成 `reviewed.json`，格式见[工程数据](project-schema.md)。用户自带字幕时可以跳过识别。
4. 计划和素材：按本条口播写 `plan.json`，可以参考 [plan-example.json](plan-example.json)。字体、布局可以沿用风格设置，文案和时间每条重写。
5. 生成工程：

   ```text
   python <skill>/scripts/prepare.py --video V --captions reviewed.json --plan plan.json [--out 目录]
   ```

   - 计划里的素材路径相对 `plan.json`。
   - 脚本会把模板、视频、素材和字体复制成独立工程。缺文件、缺字形或时间越界时直接报错。
   - 已有的输出目录不会被覆盖。
6. 链接依赖（见[共享依赖](shared-workspace.md)），然后预览：

   ```text
   node render.mjs stills --times 1,8,30
   node render.mjs preview --start 0 --end 5
   ```

   看安全区、字幕最长的一句、素材进出、清单揭示和结尾。需要时调整 `speaker.scale/x/y` 或 `tokenOverrides`。
7. 把 `project.json` 的 `status` 改成 `ready`，然后运行 `node render.mjs video`，导出 `<原视频名>_包装后.mp4` 和 `<原视频名>_包装后_封面.jpg`。封面帧和标题由 `cover` 字段控制。

## 一批视频

先为每条视频准备好字幕、计划和素材，可以多个 Agent 并行，每条用独立目录。可以先批量识别：

```text
python <skill>/scripts/batch.py --manifest asr-batch.json --asr-only
```

`asr-batch.json` 里的 jobs 写成 `{"id","video","asrOut","language"}`。

然后批量生成工程并渲染：

```json
{"jobs":[
  {"id":"clip-01","video":"inputs/01.mp4","captions":"plans/01-reviewed.json","plan":"plans/01-plan.json"},
  {"id":"clip-02","video":"inputs/02.mp4","captions":"plans/02-reviewed.json","plan":"plans/02-plan.json"}
]}
```

```text
python <skill>/scripts/batch.py --manifest batch.json --shared-root <共享目录> --render
```

- job 里的路径相对 manifest。省略 `out` 时，工程默认建在各自视频旁。
- 只有 `ready` 的计划才会渲染。
- 一条失败不影响其他任务，最后会写一份报告。
- `--install` 是没有共享依赖时的回退选项，和 `--shared-root` 不能同时使用。
- 渲染是一条一条依次进行的。
