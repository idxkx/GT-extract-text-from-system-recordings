# 音频处理模块
"""
包含音频采集、缓冲和分段处理功能。
"""

from audio.capture import AudioCaptureModule
from audio.buffer import AudioBuffer
from audio.segmenter import AudioSegmenter
from audio.vad import VoiceActivityDetector

__all__ = ['AudioCaptureModule', 'AudioBuffer', 'AudioSegmenter', 'VoiceActivityDetector']
