# 护理教学 3D 场景：静脉输液实训

浏览器打开即用的 3D 护理教学场景，手机、平板、电脑都能用。场景是一间双人病房，学员按步骤点击物品和部位，完成一次完整的静脉输液操作。

在线预览：https://chatyu12.github.io/hospital3D/

![资产图总览](assets/reference/overview.jpg)

## 功能

- **双人病房**：按概念图和平面布局图搭建，包括电动病床、床头柜、输液架、设备带、床帘、洗手池、治疗车、医疗废物桶和心电监护仪。地板、墙面、床帘、病号服、天花用的是项目贴图。
- **静脉输液流程（9 步）**：手卫生 → 核对患者身份 → 准备用物 → 挂瓶排气 → 扎止血带 → 皮肤消毒 → 静脉穿刺与固定 → 调节滴速 → 用物处理。每一步护士会走到对应位置做动作，镜头自动切换，场景随步骤变化。
- **引导模式 / 考核模式**：引导模式显示提示圈和操作要点；考核模式不给提示，点错扣 5 分，结束时给出分数和用时。
- **移动端适配**：触控旋转和缩放；手机上提示面板改为底部可收起的卡片；设备像素比有上限；手机上关闭实时阴影。

> 流程里的数值（止血带距离、进针角度、滴速等）是按通用护理教材写的示例，正式使用前请护理老师审核。

## 目录结构

```
index.html            页面和界面
src/main.js           场景、占位模型、教学流程
src/models.js         GLB 模型加载与替换
models/manifest.json  模型清单（填好文件名并启用即可替换）
assets/textures/      地板、墙面、床帘、病号服、天花贴图
assets/reference/     资产图总览
```

技术栈：Three.js 0.170（通过 jsDelivr 的 importmap 加载）+ 原生 ES Module。不需要构建工具，任何静态服务器都能跑。

## 本地运行

```bash
npx serve .        # 或 python3 -m http.server
```

浏览器打开终端提示的地址即可。直接双击 index.html 打不开，因为 ES Module 和 fetch 需要通过 http 访问。

## 换成真实 3D 模型

现在的人物和设备是代码拼出来的占位模型。用混元3D、Tripo 或 Rodin 把资产图生成 GLB 后，按下面步骤替换：

1. 压缩模型（推荐，手机加载会快很多）：
   ```bash
   npx @gltf-transform/cli optimize input.glb models/hospital-bed.glb --compress meshopt --texture-compress webp --texture-size 1024
   ```
2. 把 GLB 放进 `models/` 目录。
3. 打开 `models/manifest.json`，找到对应条目，确认 `file` 是这个文件名，再把 `enabled` 改成 `true`。
4. 刷新页面。模型会自动缩放到真实尺寸，放在占位模型的位置上，点击区域和教学流程都不用改。

`manifest.json` 里各字段的作用：

| 字段 | 作用 |
| --- | --- |
| `size` + `axis` | 模型的真实尺寸（米）。`axis` 为 `y` 时按高度量，为 `z` 时按长度量，为 `max` 时按水平最长边量 |
| `rotation` | 朝向修正，单位是角度，顺序是 `[x, y, z]`。模型方向反了，就把 y 改成 180 |
| `offset` | 位置微调，单位是米，顺序是 `[x, y, z]` |

可以替换的模型：女护士、老年男性病人、病床（两张床共用）、床头柜、输液架、治疗车、洗手池、医疗废物桶。

- **人物要动起来**：女护士模型需要先绑骨骼（AccuRig 或 Mixamo），并带上 `idle`、`walk` 动画；如果有 `work`、`wash`、`reach` 动画也会用上。这些动画会按名称自动匹配播放。没有绑骨骼的静态模型也能用，只是护士移动时没有走路动作。
- **病人**：按站立的 A 字姿势导出就行，场景会自动把它放平躺在床上。

## 发布

GitHub Pages 目前从 `gh-pages` 分支发布。更新 `main` 后，执行 `git push origin main:gh-pages` 同步一下，预览地址就会更新。也可以在 Settings → Pages 里把发布分支改成 `main`，之后只推 `main` 就行。
