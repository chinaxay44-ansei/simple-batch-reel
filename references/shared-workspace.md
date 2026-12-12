# 工程目录与共享依赖

- 每条视频默认在视频旁建 `<视频名>_包装` 工程，放字幕、计划、素材、源码和成片。用户指定位置时按用户的来。
- 需要单独的识别目录时，用 `<视频名>_准备`，因为 `prepare.py` 要求输出目录事先不存在。

本机共享目录：`E:\Desktop\demo\剪辑开工\共享包装工程`。simple-batch 和 ranking 是两个不同的依赖 profile。在新工程里运行：

```text
python <skill>/scripts/link_shared_deps.py --project <工程目录> --shared-root <共享目录>
```

- 锁文件一致时，链接到已安装的 node_modules。`batch.py --shared-root` 会自动链接。
- 已链接的工程里不要再运行 `npm ci` 或 `npm install`。没有可用 profile 时，才在未链接的工程里运行 `npm ci`。
- 渲染默认一次跑一条。共享依赖能省磁盘，但不会省内存。
