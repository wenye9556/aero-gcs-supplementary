# 视频版本登记

用于回溯每一版补充材料视频。**注：`versions/` 历史版本与 `_archive/` 归档存于内部工作副本，未随本公开仓库分发**；本仓库仅含当前交付版。每次替换前先把旧的
`aero_gcs_90s_{en,zh}.mp4` 与 `.srt` 复制到 `versions/<tag>/`，再在下方登记。

命名约定：`v<序号>_<特征>`，例如 `v11_paperfigs`。

## 版本表

| tag | 日期 | 时长 | 语言 | 关键特征 | 文件位置 |
|---|---|---|---|---|---|
| v4 | 2026-11-12 22:37 | 90 s | en / zh | 早期 3D 版（暖色） | `_archive/supplementary_video_legacy/aero_gcs_90s_{en,zh}_v4.mp4` |
| v5 | 2026-11-13 01:05 / 01:16 | 90 s | en / zh | 暖色迭代，镜头与图版调整 | `_archive/supplementary_video_legacy/aero_gcs_90s_{en,zh}_v5.mp4` |
| v8 | 2026-11-13 10:57 / 11:09 | 90.8 s | en / zh | 深暖色 · 无左栏 · 标题式叙事 · 自制数据面板 | `_archive/supplementary_video_v8/aero_gcs_90s_{en,zh}.mp4` + `.srt` |
| v9 | 2026-11-13 19:40 | 90 s | en / zh | 论文汇报版：左侧章节栏（大号行）、论文图版、案例按 5.4–5.6 排序 | 已被 v10 覆盖，仅存源文件 `_src/v3/scene.html` 历史状态，成片不可回溯 |
| v10 | 2026-11-13 21:22 / 21:23 | 87.6 s | en / zh | v9 基础上删 Fig.5/蓝框、demo 改真实页面环绕、压缩停顿 | `_src/v3/out/final_{en,zh}.mp4`（成片）；`_src/v3` 源码 |
| v8（回退版，已归档） | 2026-11-13 12:41 | 90.8 s | en / zh | 回退到 v8（英文版当时由 `009244…_raw.mp4` 恢复，该文件现仅存于归档） | `_archive/supplementary_video_v8/` |
| v11_paperfigs | 2026-11-13 23:01 | 90.8 s | en / zh | v8 画面 + 论文原图替换 3 处自制面板（Fig.5 / Fig.6 / Fig.3）+ 四个创新点标签；旁白、时间轴、SRT 不变 | `video/versions/v11_paperfigs/` |
| v12_papercards | 2026-11-14 07:53 | 90.8 s | en / zh | 所有覆盖卡片统一为论文式白底衬线卡（数据芯片 / 图例 / 形态卡 / 标注）；新增 Fig.7(c) 高度剖面；Fig.6→7(c) 交叉淡化 | `video/versions/v12_papercards/` |
| v13_avoidance | 2026-11-14 08:22 | 90.8 s | en / zh | 新增避障说明卡（z_safe = 5.0 m，15.0–19.4 s，AVOIDANCE 标签点亮）；Fig.6 卡右移不再遮无人机；49.0 s 硬切改 0.3 s 暖色柔化转场 | `video/versions/v13_avoidance/` |
| v14_multiview | 2026-11-14 09:01 | 90.8 s | en / zh | 49–58 s 改为俯视规划机位（重排顺序从正上方读）；形成"全景 / 跟随 / 俯视 / 数据侧栏"四类机位；15–19 s POV 试拍因贴楼只见墙面，已回退为原有广角 | `video/versions/v14_multiview/` |
| v15_clearance3d | 2026-11-14 13:58 | 90.8 s | en / zh | z_safe 改为三维锚定的净空标注（虚线尺寸线 + 两端刻度 + 标签，只在最紧净空时刻出现）；Fig.6 段相机左移 190 px、无人机移到左侧三分线，停机坪标签改到左侧不再被卡片遮挡 | `video/versions/v15_clearance3d/` |
| v16_flightviews | 2026-11-14 14:29 | 90.8 s | en / zh | 50 s 后补两段飞行视角：54–58 s 高位跟拍无人机飞重排航线，78–82 s 跟拍末端航段；视角偏移改平滑过渡（37/43/78/82 无瞬移）；15.5 / 54 / 58 / 82 s 加柔化转场 | `video/versions/v16_flightviews/` |
| v17_morphflight | 2026-11-14 14:55 | 90.8 s | en / zh | 61–78 s 形态段由三段静止广角改为环城跟拍：相机在城外 980 m 半径低空环绕、无人机在 880 m 半径前景掠过天际线（两半径均在城市最大外径之外，无穿楼）；换城 67.98 / 71.92 s 与 61.0 s 加暖色柔化转场 | `video/versions/v17_morphflight/` |
| v18_trails | 2026-11-14 15:56 | 90.8 s | en / zh | 无人机飞行时显示实体航迹：61–78 s 环城段拖出暖白发光轨迹（随飞行逐段长出，绕城一周）；78–82 s 末端跟拍机位压低到机身上方 7 m、侧后 34 m，航迹为橙色亮线（约 10 m 尾迹，与橙色规划航路区分已飞/未飞）；Fig.3 卡片右移到 880 px 起；82 s 起无人机与高度线全部隐藏（数据卡段无无人机） | `video/versions/v18_trails/`（当前交付 `video/`） |
| v19_ppfix | 2026-11-15 | 90.8 s | en / zh | 审计对齐：结尾数据卡 −1.99 pp → −2.00 pp（与论文 2.00 pp 口径一致）；形态卡眉标 MORPHOLOGY · 60-NODE / 形态学 · 60 节点 → 3-SCALE MEAN / 三规模均值（所配 −20.4/−1.7/−14.4 为三尺度均值）；ZH 导航标签「实验·算法」→「基准·认证」；EN SRT 第 9 条 one third → 35% | `video/`（当前交付） |

| v20_final | 2026-12-23 | 90.8 s | en / zh | 定稿版：更新数据（21-anchor 认证路线、SG60 1049.1 kJ、2D 低估 1.53–2.17×、18.1% 越限、认证节省 21–37.7%、平均间隙 8.27%→6.39% / 三seed 6.28%）、新旁白与字幕、重生成图版与视频 | `video/`（当前交付） |
| v21_final | 2026-12-25 | 90.8 s | en / zh | 历史版（HLCO/CVB 中间数据）：seed-42 平均间隙 5.81%→4.57%；九单元交互页为旧 21-anchor 口径 | 已被 v22 覆盖，仅见于 Pages 历史提交 |
| v22_final | 2026-12-26 | 90.8 s | en / zh | 最终连续证书版：gap 3.59–6.07%（均值 4.93%，中位 5.15%），LB 912.75–1,894.13 kJ、UB 948.23–2,016.45 kJ、最大单路径 334.46 kJ；历史平面诊断 1.53–2.17×、13/72 越限；示例架次 172.3/228.1/212.3 kJ（1.32×、−6.9%）；再生成图版、旁白、字幕与成片；交互页/数据全部切到 `large_instance_certificates.json`，LB/UB 向外取整 | `video/`（当前交付） |

## 回溯说明

- v8 的源工程：`_archive/scene_pretalk_backup.html`（90 s 循环，含 `window.render` 钩子），可重新渲染。
- v9/v10 的源工程：`_src/v3/scene.html`（论文汇报版），成片见 `_src/v3/out/final_*.mp4`。
- v8 的旁白音轨没有单独归档，可从 `_archive/supplementary_video_v8/aero_gcs_90s_{en,zh}.mp4` 中提取复用。
- v11/v12 的源工程：`_src/v8/scene.html`（由 `_archive/scene_pretalk_backup.html` 派生），图片素材在 `_src/v8/figs/`，字幕 JSON 由 `_src/v8/make_subs.py` 从 v8 SRT 生成。
- 教训：v9 在覆盖 `out/final_*` 时没有先归档，导致该版成片不可回溯；此后每版必须先入 `versions/` 再替换。

