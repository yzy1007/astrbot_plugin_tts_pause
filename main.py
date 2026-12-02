# -*- coding: utf-8 -*-
"""给阿里云百炼 CosyVoice 合成文本的中文逗号/分号自动补充 SSML 短停顿。"""

from __future__ import annotations

import re
import xml.sax.saxutils as saxutils
from typing import Any

from astrbot.api import logger
from astrbot.api.star import Context, Star, register
from astrbot.core.provider.sources.dashscope_tts import ProviderDashscopeTTSAPI


PLUGIN_NAME = "astrbot_plugin_tts_pause"
PLUGIN_VERSION = "0.1.0"

DEFAULT_BREAK_MS = 180
MIN_BREAK_MS = 50
MAX_BREAK_MS = 1000
DEFAULT_PUNCTUATIONS = "，；"

_TRAILING_SKIP_CLASS = r"[^\s，。！？；：、…~～\"'”’）)】\]]"


def _build_pause_regex(punctuations: str) -> re.Pattern[str]:
    chars = "".join(dict.fromkeys(ch for ch in (punctuations or "") if not ch.isspace()))
    if not chars:
        chars = DEFAULT_PUNCTUATIONS
    escaped_chars = "".join(re.escape(ch) for ch in chars)
    return re.compile(rf"([{escaped_chars}])[ \t]*(?={_TRAILING_SKIP_CLASS})")


_DEFAULT_PAUSE_RE = _build_pause_regex(DEFAULT_PUNCTUATIONS)


def format_cosyvoice_ssml(
    text: Any,
    break_ms: int = DEFAULT_BREAK_MS,
    punctuations: str = DEFAULT_PUNCTUATIONS,
) -> Any:
    """将含指定标点的纯文本转为带短停顿的 SSML；无需处理时原样返回。"""
    if not isinstance(text, str):
        return text
    stripped = text.strip()
    if not stripped or stripped.startswith("<speak"):
        return text
    pattern = (
        _DEFAULT_PAUSE_RE
        if punctuations == DEFAULT_PUNCTUATIONS
        else _build_pause_regex(punctuations)
    )
    if not pattern.search(stripped):
        return text
    # 先在原文上切分标点位置，再对各文本片段做 XML 转义；
    # 若先转义再匹配，用户把英文分号 ";" 配进 punctuations 时会误伤 "&amp;" / "&lt;" 等实体。
    parts: list[str] = []
    last = 0
    for match in pattern.finditer(stripped):
        parts.append(saxutils.escape(stripped[last : match.end(1)]))
        parts.append(f'<break time="{break_ms}ms"/>')
        last = match.end()
    parts.append(saxutils.escape(stripped[last:]))
    return f"<speak>{''.join(parts)}</speak>"


def _read_bool(config: dict | None, key: str, default: bool) -> bool:
    val = (config or {}).get(key, default)
    return val if isinstance(val, bool) else default


def _read_break_ms(config: dict | None) -> int:
    try:
        raw = (config or {}).get("break_ms", DEFAULT_BREAK_MS)
        if isinstance(raw, bool):
            return DEFAULT_BREAK_MS
        val = int(raw)
        if MIN_BREAK_MS <= val <= MAX_BREAK_MS:
            return val
    except Exception:
        pass
    return DEFAULT_BREAK_MS


def _read_punctuations(config: dict | None) -> str:
    raw = (config or {}).get("punctuations", DEFAULT_PUNCTUATIONS)
    if not isinstance(raw, str):
        return DEFAULT_PUNCTUATIONS
    chars = "".join(dict.fromkeys(ch for ch in raw if not ch.isspace()))
    return chars or DEFAULT_PUNCTUATIONS


@register(
    PLUGIN_NAME,
    "yang",
    "给百炼 CosyVoice 合成文本的中文逗号/分号自动补上 SSML 短停顿，修正粘字和错断句。",
    PLUGIN_VERSION,
)
class TtsPausePlugin(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.context = context
        self.config = config or {}
        self.enabled = _read_bool(self.config, "enabled", True)
        self.break_ms = _read_break_ms(self.config)
        self.punctuations = _read_punctuations(self.config)
        self.fallback_on_error = _read_bool(self.config, "fallback_on_error", True)

        current_get_audio = ProviderDashscopeTTSAPI.get_audio
        orig_get_audio = (
            getattr(current_get_audio, "_tts_pause_orig", current_get_audio)
            if getattr(current_get_audio, "_tts_pause_wrapped", False)
            else current_get_audio
        )
        self._orig_get_audio = orig_get_audio

        async def _wrapped_get_audio(provider_self: ProviderDashscopeTTSAPI, text: str) -> str:
            cfg = self.config if isinstance(self.config, dict) else {}
            if not _read_bool(cfg, "enabled", True):
                return await orig_get_audio(provider_self, text)

            model = ""
            try:
                model = str(provider_self.get_model() or "")
            except Exception:
                model = ""
            # Qwen TTS 不走 CosyVoice 的 SpeechSynthesizer SSML 通道，跳过处理。
            is_qwen = getattr(provider_self, "_is_qwen_tts_model", None)
            if callable(is_qwen) and model and is_qwen(model):
                return await orig_get_audio(provider_self, text)

            ssml_text = format_cosyvoice_ssml(
                text,
                break_ms=_read_break_ms(cfg),
                punctuations=_read_punctuations(cfg),
            )
            if ssml_text == text:
                return await orig_get_audio(provider_self, text)

            try:
                return await orig_get_audio(provider_self, ssml_text)
            except Exception as error:
                if not _read_bool(cfg, "fallback_on_error", True):
                    raise
                logger.warning(
                    "[TtsPause] SSML 合成异常，自动回退纯文本重试 (%s: %s)",
                    type(error).__name__,
                    error,
                )
                return await orig_get_audio(provider_self, text)

        _wrapped_get_audio._tts_pause_wrapped = True
        _wrapped_get_audio._tts_pause_orig = orig_get_audio
        self._wrapped_get_audio = _wrapped_get_audio
        ProviderDashscopeTTSAPI.get_audio = _wrapped_get_audio
        logger.info(
            "[TtsPause] loaded, enabled=%s, break_ms=%d, punctuations=%s",
            self.enabled,
            self.break_ms,
            self.punctuations,
        )

    async def terminate(self) -> None:
        """卸载或重载时恢复原始 ProviderDashscopeTTSAPI.get_audio。"""
        if getattr(ProviderDashscopeTTSAPI, "get_audio", None) is self._wrapped_get_audio:
            ProviderDashscopeTTSAPI.get_audio = self._orig_get_audio
