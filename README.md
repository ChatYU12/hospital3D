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

## 3D 模型

场景里的人物和设备都是 GLB 模型，放在 `models/` 目录，由 `models/manifest.json` 控制加载：

| 模型 | 文件 | 说明 |
| --- | --- | --- |
| 女护士 | `nurse-female.glb` | 混元3D 生成，Blender 绑骨骼，带 idle / walk / work / wash / reach 五段动画 |
| 老年男性病人 | `patient-elderly-male.glb` | 混元3D 生成，双臂向身体柔和收拢约 9°（手落在床栏内、袖子不撕裂）；左臂的位置和方向写在 manifest 的 `arm` 里，止血带、留置针、腕带和点击区域都按它放置 |
| 电动病床 | `hospital-bed.glb` | 两张床共用 |
| 床头柜 | `bedside-cabinet.glb` | |
| 治疗车 | `treatment-cart.glb` | |
| 输液架 | `iv-pole.glb` | 输液袋由场景按步骤显示 |
| 洗手池 | `hand-wash-sink.glb` | 壁挂式，含洗手液、擦手纸盒 |
| 医疗废物桶 | `medical-waste-bin.glb` | 含锐器盒 |

两个人物由混元3D（3d.hunyuan.tencent.com，高模生成 V3.6，5 万面）按 `assets/reference/views/` 里的参考图生成，再用 `tools/blender/rig_hunyuan_character.py` 统一尺寸、绑骨骼、加动画。设备由 `tools/blender/build_assets.py` 用 Blender 脚本生成。所有模型的坐标和原点都与场景一致，所以 manifest 里是 `"fit": false`（原样放置）。

重新处理混元3D 人物：

```bash
python3 tools/blender/rig_hunyuan_character.py -- 原始.glb models 1.66 rig nurse-female.glb
python3 tools/blender/rig_hunyuan_character.py -- 原始.glb models 1.70 pose patient-elderly-male.glb
```

重新生成 Blender 设备：

```bash
pip install bpy   # Blender 的 Python 模块
python3 tools/blender/build_assets.py -- models tools/blender          # 全部
python3 tools/blender/build_assets.py -- models tools/blender nurse    # 只生成护士
```

### 换成 Tripo / 混元3D 生成的模型

用 Tripo 或混元3D 导出 GLB 后，按下面步骤替换：

1. 压缩模型（推荐，手机加载会快很多）：
   ```bash
   npx @gltf-transform/cli optimize input.glb models/nurse-female.glb --compress meshopt --texture-compress webp --texture-size 1024
   ```
2. 放进 `models/`，在 `manifest.json` 对应条目里删掉 `"fit": false`，再按需要填 `size`、`axis`、`rotation`。

外部生成的模型会按 `size` 自动缩放并对齐到原来的位置：

| 字段 | 作用 |
| --- | --- |
| `size` + `axis` | 模型的真实尺寸（米）。`axis` 为 `y` 时按高度量，为 `z` 时按长度量，为 `max` 时按水平最长边量 |
| `rotation` | 朝向修正，单位是角度，顺序是 `[x, y, z]`。模型方向反了，就把 y 改成 180 |
| `offset` | 位置微调，单位是米，顺序是 `[x, y, z]` |

注意：
- 护士要能走路，需要先绑骨骼（AccuRig 或 Mixamo），并带上 `idle`、`walk` 动画，场景会按名称自动匹配。
- 病人按站立 A 字姿势导出即可，场景会自动放平。

## 发布

GitHub Pages 目前从 `gh-pages` 分支发布。更新 `main` 后，执行 `git push origin main:gh-pages` 同步一下，预览地址就会更新。也可以在 Settings → Pages 里把发布分支改成 `main`，之后只推 `main` 就行。
