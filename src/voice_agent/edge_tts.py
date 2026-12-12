"""Free TTS services cho Pipecat (không cần API key): Edge TTS và Google Translate TTS (gTTS).

- ``GoogleFreeTTSService`` (``TTS_PROVIDER=gtts``): gọi HTTP tới Google Translate TTS, rất ổn định
  (TTFB ~0.25s cho tiếng Việt), không bị ngắt kết nối WebSocket.
- ``EdgeTTSService`` (``TTS_PROVIDER=edge``): stream MP3 từ Microsoft Edge Read Aloud, tự động
  chuyển sang gTTS nếu Edge đóng kết nối hoặc timeout (lỗi 1006).
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import AsyncGenerator

import av
import edge_tts
from gtts import gTTS
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

FREE_TTS_SAMPLE_RATE = 24000
DEFAULT_EDGE_VOICE = "vi-VN-HoaiMyNeural"
# 100ms audio ở 24kHz mono 16-bit PCM = 4800 bytes (chia nhỏ để barge-in dừng tức thì).
PCM_CHUNK_BYTES = 4800


def format_edge_rate(speed: float) -> str:
    """Đổi TTS_SPEED (0.25..1.5) sang chuỗi rate của edge-tts (vd: '+0%', '+10%', '-15%')."""
    pct = round((speed - 1.0) * 100)
    return f"{pct:+d}%"


def decode_mp3_bytes_to_pcm(mp3_bytes: bytes, sample_rate: int = FREE_TTS_SAMPLE_RATE) -> bytes:
    """Giải mã buffer MP3 sang PCM 16-bit mono ở ``sample_rate`` Hz bằng PyAV."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=sample_rate)
    out = bytearray()
    with av.open(io.BytesIO(mp3_bytes), format="mp3") as container:
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                out.extend(bytes(resampled.planes[0]))
        for resampled in resampler.resample(None):
            out.extend(bytes(resampled.planes[0]))
    return bytes(out)


def _synthesize_gtts_pcm(text: str, language: str, slow: bool, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    gTTS(text=text, lang=language or "vi", slow=slow).write_to_fp(buf)
    return decode_mp3_bytes_to_pcm(buf.getvalue(), sample_rate=sample_rate)


def _iter_pcm_chunks(pcm: bytes, chunk_size: int = PCM_CHUNK_BYTES):
    for i in range(0, len(pcm), chunk_size):
        yield pcm[i : i + chunk_size]


class GoogleFreeTTSService(TTSService):
    """Pipecat TTSService miễn phí dùng gTTS (ổn định, không cần API key, hỗ trợ tiếng Việt)."""

    def __init__(
        self,
        *,
        language: str = "vi",
        speed: float = 1.0,
        sample_rate: int = FREE_TTS_SAMPLE_RATE,
        **kwargs,
    ):
        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            settings=TTSSettings(model="gtts", voice=language or "vi", language=None),
            **kwargs,
        )
        self._language = language or "vi"
        self._slow = speed < 0.8

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        try:
            await self.start_tts_usage_metrics(text)
            pcm = await asyncio.to_thread(
                _synthesize_gtts_pcm, text, self._language, self._slow, self.sample_rate
            )
            if not pcm:
                yield ErrorFrame(error="gTTS returned empty audio")
                return
            await self.stop_ttfb_metrics()
            for chunk in _iter_pcm_chunks(pcm):
                yield TTSAudioRawFrame(chunk, self.sample_rate, 1, context_id=context_id)
        except Exception as exc:
            logger.error("GoogleFreeTTSService lỗi khi tổng hợp giọng nói: {}", exc)
            yield ErrorFrame(error=f"gTTS error: {exc}")


class EdgeTTSService(TTSService):
    """Pipecat TTSService dùng Microsoft Edge TTS, tự fallback sang gTTS nếu Edge lỗi/timeout."""

    def __init__(
        self,
        *,
        voice: str = DEFAULT_EDGE_VOICE,
        language: str = "vi",
        speed: float = 1.0,
        sample_rate: int = FREE_TTS_SAMPLE_RATE,
        edge_timeout_s: float = 3.5,
        **kwargs,
    ):
        resolved_voice = voice if (voice and "-" in voice) else DEFAULT_EDGE_VOICE
        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            settings=TTSSettings(model="edge-tts", voice=resolved_voice, language=None),
            **kwargs,
        )
        self._language = language or "vi"
        self._speed = speed
        self._edge_timeout_s = edge_timeout_s

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        voice = self._settings.voice or DEFAULT_EDGE_VOICE
        rate = format_edge_rate(self._speed)
        codec = av.CodecContext.create("mp3", "r")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=self.sample_rate)
        emitted_audio = False

        try:
            await self.start_tts_usage_metrics(text)
            communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
            stream = communicate.stream()
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        stream.__anext__(),
                        timeout=self._edge_timeout_s if not emitted_audio else 10.0,
                    )
                except StopAsyncIteration:
                    break
                if chunk.get("type") != "audio":
                    continue
                data = chunk.get("data", b"")
                if not data:
                    continue
                for packet in codec.parse(data):
                    for audio_frame in codec.decode(packet):
                        for resampled in resampler.resample(audio_frame):
                            pcm = bytes(resampled.planes[0])
                            if not pcm:
                                continue
                            if not emitted_audio:
                                await self.stop_ttfb_metrics()
                                emitted_audio = True
                            yield TTSAudioRawFrame(
                                pcm, self.sample_rate, 1, context_id=context_id
                            )

            if emitted_audio:
                for packet in codec.parse(b""):
                    for audio_frame in codec.decode(packet):
                        for resampled in resampler.resample(audio_frame):
                            pcm = bytes(resampled.planes[0])
                            if pcm:
                                yield TTSAudioRawFrame(
                                    pcm, self.sample_rate, 1, context_id=context_id
                                )
                for audio_frame in codec.decode(None):
                    for resampled in resampler.resample(audio_frame):
                        pcm = bytes(resampled.planes[0])
                        if pcm:
                            yield TTSAudioRawFrame(
                                pcm, self.sample_rate, 1, context_id=context_id
                            )
                return
        except Exception as exc:
            logger.warning("EdgeTTS lỗi ({}), chuyển sang gTTS fallback...", exc)

        # Fallback sang gTTS nếu Edge không trả về audio.
        try:
            pcm = await asyncio.to_thread(
                _synthesize_gtts_pcm, text, self._language, self._speed < 0.8, self.sample_rate
            )
            if not pcm:
                yield ErrorFrame(error="Edge TTS + gTTS fallback returned empty audio")
                return
            if not emitted_audio:
                await self.stop_ttfb_metrics()
            for chunk in _iter_pcm_chunks(pcm):
                yield TTSAudioRawFrame(chunk, self.sample_rate, 1, context_id=context_id)
        except Exception as exc:
            logger.error("gTTS fallback cũng lỗi: {}", exc)
            yield ErrorFrame(error=f"TTS error: {exc}")
