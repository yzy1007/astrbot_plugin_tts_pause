# AstrBot CosyVoice 停顿修正 (`astrbot_plugin_tts_pause`)

一个极简、零侵入的 AstrBot 插件，专门解决 **阿里云百炼 CosyVoice** 在中文逗号/分号处容易**把前后字粘在一起读错停顿**的问题。

## 为什么需要它？

百炼 CosyVoice 系列模型（如 `cosyvoice-v3.5-plus`、`cosyvoice-v3-plus`、`cosyvoice-v3-flash`）对中文逗号 `，` 的停顿权重很弱。当逗号前后正好能凑成常见词时，模型经常会无视逗号直接连读，再在后面硬切出停顿。例如：

- **原文**：`室内那边好，地不滑，也不用去踩水。`
- **直接合成**：容易被读成「室内那边**好地**（停顿）**不滑**（停顿）也不用去踩水」
- **经本插件处理后**：
  ```xml
  <speak>室内那边好，<break time="180ms"/>地不滑，<break time="180ms"/>也不用去踩水。</speak>
  ```
  实际听感自然断开为「室内那边好（轻停）地不滑（轻停）也不用去踩水」。

## 核心特点

- **零侵入拦截**：透明包装 AstrBot 原生 `dashscope_tts` 的 `get_audio`，不修改消息链、不干扰任何对话/陪伴插件、不产生额外消息。
- **全通道覆盖**：日常回复、主动消息、定时任务只要走百炼 CosyVoice 都会生效。
- **安全转义 & 跳过**：自动转义 `<`、`>`、`&` 等 XML 特殊字符；已是 `<speak>` 开头的 SSML 或 Qwen-TTS 模型自动跳过。
- **异常自动回退**：若部分音色或接口不支持 SSML 导致合成报错，自动去掉 SSML 用原文本重试，保证不哑巴。
- **干净卸载**：插件禁用或重载时自动恢复原始方法。

## 适用范围

- 仅作用于 AstrBot 原生 **`dashscope_tts`（阿里云百炼语音合成）** 中的 **CosyVoice** 系列模型。
- `qwen-tts` 等非 CosyVoice 模型会自动跳过，不受影响。

## 安装方法

1. 在 AstrBot 面板 → 插件管理 → 安装插件 → 从 GitHub 安装，填入：
   ```text
   https://github.com/yzy1007/astrbot_plugin_tts_pause
   ```
   或者直接将本仓库放入 AstrBot 的 `data/plugins/astrbot_plugin_tts_pause/` 目录。
2. 重启 AstrBot 或重载插件即可生效。

## 配置项

在 AstrBot 面板 → 插件 → **CosyVoice 停顿修正** → 设置中可直接调整：

| 配置项 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `enabled` | bool | `true` | 总开关 |
| `break_ms` | int | `180` | 标点后插入的停顿时长（毫秒，范围 `50~1000`） |
| `punctuations` | string | `，；` | 触发停顿的标点字符（直接连写，如 `，；` 或 `，；、`） |
| `fallback_on_error` | bool | `true` | SSML 合成异常时自动回退纯文本重试 |

## 开源协议

[MIT License](./LICENSE)
