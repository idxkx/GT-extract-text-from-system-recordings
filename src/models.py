# 数据模型和类型定义
"""
本模块定义系统中使用的所有数据类和类型。
包括音频设备信息、音频片段、转写结果、配置和错误类型。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Literal
import numpy as np


# ============================================================================
# 音频相关数据类
# ============================================================================

@dataclass
class AudioDeviceInfo:
    """音频设备信息"""
    index: int
    name: str
    sample_rate: int
    channels: int
    is_loopback: bool


@dataclass
class AudioSegment:
    """音频片段"""
    data: np.ndarray
    start_time: float  # 相对于采集开始的时间（秒）
    end_time: float
    has_speech: bool  # VAD 检测结果


# ============================================================================
# 转写相关数据类
# ============================================================================

@dataclass
class TranscriptionSegment:
    """转写片段"""
    text: str
    start: float  # 开始时间（秒）
    end: float    # 结束时间（秒）
    confidence: float  # 置信度


@dataclass
class TranscriptionResult:
    """转写结果"""
    segments: List[TranscriptionSegment]
    language: str
    language_probability: float
    audio_duration: float


# ============================================================================
# 配置数据类
# ============================================================================

@dataclass
class AudioConfig:
    """音频配置"""
    device_index: Optional[int] = None  # None 表示默认设备
    sample_rate: int = 16000
    channels: int = 1


@dataclass
class SegmentConfig:
    """分段配置"""
    duration: float = 2.0  # 1.5-3.0 秒
    overlap: float = 0.5   # 重叠时长


@dataclass
class VADConfig:
    """VAD 配置"""
    enabled: bool = True
    threshold: float = 0.5


# 类型别名
ModelSize = Literal["tiny", "base", "small", "medium", "large-v2", "large-v3"]
ComputeType = Literal["int8", "float16", "float32"]
DeviceType = Literal["cpu", "cuda"]


@dataclass
class ModelConfig:
    """模型配置"""
    size: str = "base"  # tiny, base, small, medium, large-v2, large-v3
    device: str = "cpu"  # cpu, cuda
    compute_type: str = "int8"  # int8, float16, float32
    model_path: Optional[str] = None
    local_files_only: bool = True
    language: Optional[str] = None  # None 表示自动检测


@dataclass
class OutputConfig:
    """输出配置"""
    console: bool = True
    file_path: Optional[str] = None
    websocket_port: Optional[int] = None


@dataclass
class AppConfig:
    """应用配置"""
    audio: AudioConfig = field(default_factory=AudioConfig)
    segment: SegmentConfig = field(default_factory=SegmentConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    output: OutputConfig = field(default_factory=OutputConfig)


# ============================================================================
# 错误类型
# ============================================================================

class ErrorSeverity(Enum):
    """错误严重程度"""
    WARNING = "warning"      # 警告，可继续运行
    ERROR = "error"          # 错误，需要恢复
    CRITICAL = "critical"    # 严重错误，需要停止


class ErrorCode(Enum):
    """错误代码"""
    # 音频采集错误 (1xx)
    AUDIO_DEVICE_NOT_FOUND = 101
    AUDIO_CAPTURE_FAILED = 102
    AUDIO_FORMAT_ERROR = 103
    
    # 处理错误 (2xx)
    BUFFER_OVERFLOW = 201
    SEGMENT_ERROR = 202
    VAD_ERROR = 203
    
    # 模型错误 (3xx)
    MODEL_NOT_FOUND = 301
    MODEL_LOAD_FAILED = 302
    TRANSCRIPTION_FAILED = 303
    
    # 配置错误 (4xx)
    CONFIG_FILE_NOT_FOUND = 401
    CONFIG_PARSE_ERROR = 402
    CONFIG_VALIDATION_ERROR = 403
    
    # 输出错误 (5xx)
    OUTPUT_FILE_ERROR = 501
    WEBSOCKET_ERROR = 502


class SystemError(Exception):
    """系统错误"""
    
    def __init__(
        self, 
        code: ErrorCode, 
        severity: ErrorSeverity, 
        message: str, 
        details: Optional[str] = None, 
        recoverable: bool = True
    ):
        self.code = code
        self.severity = severity
        self.message = message
        self.details = details
        self.recoverable = recoverable
        super().__init__(message)
