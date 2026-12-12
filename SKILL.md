---
name: simple-batch-reel
description: 用已确认的风格快速、批量包装真人或数字人口播视频（加字幕、标题、图片），也支持产品盘点/分级榜/红黑榜；输出成片、封面和可编辑工程。不生成人物。
---

# 简洁批量口播包装

轻量流程：风格是 JSON 预设，AI 写好字幕和计划后由脚本生成工程、批量渲染。默认只做原语言版，保留原声。

## 风格

| ID | 名称 | 特点 |
|---|---|---|
| `clean-list` | 简洁清单风 | 白色标题、递进编号清单、黑底白字黄关键词字幕、下方素材轮换 |
| `closeup-mint` | 近景薄荷字幕风 | 人物近景、开场白底分行标题、居中白字黑描边字幕 + 薄荷绿逐词点亮；默认不加图 |
| `news-banner` | 红条双图风 | 顶部并排两图、红色标题条、白卡副标题、白字描边字幕 |
| `editorial-split` | 奶油绿杂志分屏风 | 奶油/深绿底、衬线章节大字、上方字幕、下方圆角人物且头部穿出画框，见 [editorial-split.md](references/editorial-split.md) |

用户没指定风格就问。用户给了新参考，按[新增风格](references/add-style.md)先做样片。产品盘点、分级榜、红黑榜走[盘点流程](references/ranking.md)。

## 流程

1. **识别**：`scripts/transcribe_video.py --video V --out <视频名>_准备/asr`。Groq 优先，失败用 Deepgram。
2. **校正**：通读全文改错字，按语义拆成短句，写 `reviewed.json`（保留 ASR 的逐词时间）。
3. **计划**：按口播内容写 `plan.json`：标题、清单、关键词、图片/实拍/贴纸插入、Emoji、音效、背景音乐。字段见[工程数据](references/project-schema.md)。
4. **素材**：按[素材](references/media.md)搜索或生成。
5. **生成工程**：`scripts/prepare.py --video V --captions reviewed.json --plan plan.json`，默认在视频旁建 `<视频名>_包装`。
6. **预览与导出**：链接依赖后用 `node render.mjs stills` / `preview` 看效果，再把 `status` 设为 `ready`，`node render.mjs video` 导出 MP4 和同名封面。

批量：每条先各自完成 1–4，再 `scripts/batch.py --manifest batch.json --shared-root <共享目录> --render`。细节见[制作与批量](references/workflow.md)。

## 要点

- **字幕**：短句，真实时间；有逐词时间时才做逐词点亮，不均分伪造。默认采用放大后的风格字号，标题、字幕、清单及素材文字均需在手机预览中清晰可读；长句优先拆短、换行或调整布局，避免遮脸、重叠和越出安全区，不要为容纳长句统一缩小字号。
- **背景音乐**：`music` 字段，说话时自动压低；不需要就省略。
- **人物推镜**：`speaker.camera` 可选，在句首交替推近切换。不填时画面与风格样片一致。
- **图片**：插入的照片默认带轻微缓推（Ken Burns），`motion:"static"` 关闭。需要图片的视频，至少 80% 的图片要为本条重新搜索或生成。
- **素材来源**：Pixabay / Mixkit（图片、视频、音乐、音效），Noto Emoji，AI 生图。
- **安全区**：人脸、标题、字幕、关键素材放在 x=100–930、y=270–1650 内（1080×1920）。
- **API Key**：先读环境变量 `GROQ_API_KEY`、`DEEPGRAM_API_KEY`、`PIXABAY_API_KEY`、`RUNNINGHUB_API_KEY`；没有就请用户在对话里提供，只对当次命令设置，不写进文件。
- **命名**：成片 `<原视频名>_包装后.mp4`，封面 `<原视频名>_包装后_封面.jpg`，不加风格名。`plan.json` 里不写 `outputName` 就会自动这样命名。
- **交付**：MP4、封面、校正字幕和可编辑工程，列出完整路径。
