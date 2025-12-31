# 设计文档: 本地音频转文本系统

## 概述

本系统是一个完全私有化的 Windows 系统音频转文本方案。系统通过 WASAPI Loopback 捕获系统音频输出，经过分段处理和可选的语音活动检测后，使用 Faster-Whisper 进行本地语音识别，最终输出带时间戳的结构化文本。

### 技术选型

| 组件 | 技术方案 | 理由 |
|------|---------|------|
| 音频采集 | PyAudioWPatch | 支持 WASAPI Loopback，专为 Windows 系统音频捕获设计 |
| 语音识别 | faster-whisper | 基于 CTranslate2，比原版 Whisper 快 4 倍，支持 CPU/GPU |
| 语音活动检测 | Silero VAD | 轻量级、高精度、支持离线运行 |
| 配置管理 | YAML + Pydantic | 类型安全的配置验证 |
| 输出格式 | JSON | 结构化、易解析 |

## 架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Main Application                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │   Config    │  │   Audio     │  │ Transcriber │  │   Output    │ │
│  │   Manager   │  │   Pipeline  │  │   Engine    │  │   Handler   │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
         │                  │                 │                │
         ▼                  ▼                 ▼                ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   config    │    │   Audio     │    │  Faster     │    │   Console   │
│   .yaml     │    │   Capture   │    │  Whisper    │    │   File      │
│             │    │   (WASAPI)  │    │   Model     │    │   WebSocket │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │   Audio     │
                   │   Buffer    │
                   └─────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │  Segmenter  │
                   │  + VAD      │
                   └─────────────┘
```

### 数据流

```
System Audio → WASAPI Loopback → PCM Buffer → Segmenter → [VAD Filter] → Whisper → JSON Output
     │              │                │            │            │           │           │
     │         16kHz Mono        Ring Buffer   1.5-3s      Optional    Local      Structured
     │           PCM              In-Memory    Chunks      Filtering   Inference    Result
```

## 组件与接口

### 1. AudioCaptureModule

负责通过 WASAPI Loopback 捕获 Windows 系统音频。

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Callable, List
import numpy as np

@dataclass
class AudioDeviceInfo:
    """音频设备信息"""
    index: int
    name: str
    sample_rate: int
    channels: int
    is_loopback: bool

class AudioCaptureModule:
    """WASAPI Loopback 音频采集模块"""
    
    def __init__(self, device_index: Optional[int] = None):
        """
        初始化音频采集模块
        
        Args:
            device_index: 指定设备索引，None 表示使用默认输出设备
        """
        pass
    
    def list_loopback_devices(self) -> List[AudioDeviceInfo]:
        """列出所有支持 Loopback 的音频输出设备"""
        pass
    
    def start(self, callback: Callable[[np.ndarray], None]) -> None:
        """
        开始音频采集
        
        Args:
            callback: 音频数据回调函数，接收 16kHz 单声道 PCM 数据
        """
        pass
    
    def stop(self) -> None:
        """停止音频采集"""
        pass
    
    def is_running(self) -> bool:
        """检查采集是否正在运行"""
        pass
    
    def get_health_status(self) -> dict:
        """获取健康状态信息"""
        pass
```

### 2. AudioBuffer

环形缓冲区，存储待处理的音频数据。

```python
import threading
from typing import Optional
import numpy as np

class AudioBuffer:
    """线程安全的环形音频缓冲区"""
    
    def __init__(self, max_duration_seconds: float = 30.0, sample_rate: int = 16000):
        """
        初始化缓冲区
        
        Args:
            max_duration_seconds: 最大缓冲时长（秒）
            sample_rate: 采样率
        """
        pass
    
    def write(self, data: np.ndarray) -> None:
        """写入音频数据"""
        pass
    
    def read(self, num_samples: int) -> Optional[np.ndarray]:
        """读取指定数量的样本"""
        pass
    
    def peek(self, num_samples: int) -> Optional[np.ndarray]:
        """预览数据但不移除"""
        pass
    
    def available_samples(self) -> int:
        """返回可用样本数"""
        pass
    
    def clear(self) -> None:
        """清空缓冲区"""
        pass
```

### 3. AudioSegmenter

将连续音频流切分为固定长度片段。

```python
from dataclasses import dataclass
from typing import Optional, Generator
import numpy as np

@dataclass
class AudioSegment:
    """音频片段"""
    data: np.ndarray
    start_time: float  # 相对于采集开始的时间（秒）
    end_time: float
    has_speech: bool  # VAD 检测结果

class AudioSegmenter:
    """音频分段器"""
    
    def __init__(
        self,
        segment_duration: float = 2.0,
        overlap_duration: float = 0.5,
        sample_rate: int = 16000
    ):
        """
        初始化分段器
        
        Args:
            segment_duration: 片段时长（秒），范围 1.5-3.0
            overlap_duration: 重叠时长（秒）
            sample_rate: 采样率
        
        Raises:
            ValueError: 参数超出有效范围
        """
        pass
    
    def process(self, buffer: AudioBuffer) -> Generator[AudioSegment, None, None]:
        """
        从缓冲区生成音频片段
        
        Yields:
            AudioSegment: 音频片段
        """
        pass
    
    def reset(self) -> None:
        """重置分段器状态"""
        pass
```

### 4. VoiceActivityDetector

基于 Silero VAD 的语音活动检测。

```python
from typing import Optional
import numpy as np

class VoiceActivityDetector:
    """语音活动检测器（基于 Silero VAD）"""
    
    def __init__(self, threshold: float = 0.5, sample_rate: int = 16000):
        """
        初始化 VAD
        
        Args:
            threshold: 语音检测阈值 (0.0-1.0)
            sample_rate: 采样率（支持 8000 或 16000）
        """
        pass
    
    def detect(self, audio: np.ndarray) -> bool:
        """
        检测音频片段是否包含语音
        
        Args:
            audio: 音频数据
            
        Returns:
            bool: True 表示包含语音
        """
        pass
    
    def get_speech_probability(self, audio: np.ndarray) -> float:
        """
        获取语音概率
        
        Args:
            audio: 音频数据
            
        Returns:
            float: 语音概率 (0.0-1.0)
        """
        pass
    
    def reset(self) -> None:
        """重置 VAD 状态"""
        pass
```

### 5. TranscriberEngine

基于 Faster-Whisper 的语音识别引擎。

```python
from dataclasses import dataclass
from typing import List, Optional, Literal
import numpy as np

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

ModelSize = Literal["tiny", "base", "small", "medium", "large-v2", "large-v3"]
ComputeType = Literal["int8", "float16", "float32"]
DeviceType = Literal["cpu", "cuda"]

class TranscriberEngine:
    """Faster-Whisper 语音识别引擎"""
    
    def __init__(
        self,
        model_size: ModelSize = "base",
        device: DeviceType = "cpu",
        compute_type: ComputeType = "int8",
        model_path: Optional[str] = None,
        local_files_only: bool = True
    ):
        """
        初始化转写引擎
        
        Args:
            model_size: 模型大小
            device: 运行设备
            compute_type: 计算精度
            model_path: 本地模型路径，None 表示使用默认缓存位置
            local_files_only: 是否仅使用本地文件（禁止网络访问）
        
        Raises:
            FileNotFoundError: 模型文件不存在且 local_files_only=True
        """
        pass
    
    def transcribe(
        self,
        audio: np.ndarray,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        转写音频
        
        Args:
            audio: 16kHz 单声道 PCM 音频数据
            language: 指定语言代码，None 表示自动检测
            
        Returns:
            TranscriptionResult: 转写结果
        """
        pass
    
    def is_model_loaded(self) -> bool:
        """检查模型是否已加载"""
        pass
    
    def get_supported_languages(self) -> List[str]:
        """获取支持的语言列表"""
        pass
```

### 6. OutputHandler

处理转写结果的输出。

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, List
import json

@dataclass
class OutputConfig:
    """输出配置"""
    console_enabled: bool = True
    file_enabled: bool = False
    file_path: Optional[str] = None
    websocket_enabled: bool = False
    websocket_port: int = 8765

class OutputHandler(ABC):
    """输出处理器基类"""
    
    @abstractmethod
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """输出转写结果"""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """关闭输出处理器"""
        pass

class ConsoleOutputHandler(OutputHandler):
    """控制台输出处理器"""
    pass

class FileOutputHandler(OutputHandler):
    """文件输出处理器（JSON 格式）"""
    
    def __init__(self, file_path: str):
        pass

class WebSocketOutputHandler(OutputHandler):
    """WebSocket 输出处理器（本地接口）"""
    
    def __init__(self, port: int = 8765, host: str = "127.0.0.1"):
        pass

class CompositeOutputHandler(OutputHandler):
    """组合输出处理器"""
    
    def __init__(self, handlers: List[OutputHandler]):
        pass
```


### 7. ConfigManager

配置管理器。

```python
from dataclasses import dataclass, field
from typing import Optional, List
from pathlib import Path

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

class ConfigManager:
    """配置管理器"""
    
    @staticmethod
    def load(config_path: Path) -> AppConfig:
        """从 YAML 文件加载配置"""
        pass
    
    @staticmethod
    def save(config: AppConfig, config_path: Path) -> None:
        """保存配置到 YAML 文件"""
        pass
    
    @staticmethod
    def validate(config: AppConfig) -> List[str]:
        """验证配置参数，返回错误信息列表"""
        pass
    
    @staticmethod
    def create_default(config_path: Path) -> None:
        """创建默认配置文件"""
        pass
```

### 8. Application

主应用程序，协调各组件工作。

```python
import signal
import threading
from typing import Optional

class Application:
    """主应用程序"""
    
    def __init__(self, config: AppConfig):
        """初始化应用程序"""
        pass
    
    def start(self) -> None:
        """启动应用程序"""
        pass
    
    def stop(self) -> None:
        """停止应用程序"""
        pass
    
    def get_health_status(self) -> dict:
        """获取健康状态"""
        pass
    
    def _audio_callback(self, data: np.ndarray) -> None:
        """音频数据回调"""
        pass
    
    def _processing_loop(self) -> None:
        """处理循环"""
        pass
    
    def _handle_error(self, error: Exception, component: str) -> None:
        """错误处理"""
        pass
```

## 数据模型

### 配置文件格式 (config.yaml)

```yaml
audio:
  device_index: null  # null 表示默认设备
  sample_rate: 16000
  channels: 1

segment:
  duration: 2.0  # 秒，范围 1.5-3.0
  overlap: 0.5   # 秒

vad:
  enabled: true
  threshold: 0.5  # 0.0-1.0

model:
  size: "base"  # tiny, base, small, medium, large-v2, large-v3
  device: "cpu"  # cpu, cuda
  compute_type: "int8"  # int8, float16, float32
  model_path: null  # null 表示使用默认缓存
  local_files_only: true
  language: null  # null 表示自动检测

output:
  console: true
  file_path: null  # null 表示不输出到文件
  websocket_port: null  # null 表示不启用 WebSocket
```

### 输出 JSON 格式

```json
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "audio_segment": {
    "start_time": 0.0,
    "end_time": 2.0,
    "has_speech": true
  },
  "transcription": {
    "text": "这是转写的文本内容",
    "segments": [
      {
        "text": "这是转写的文本内容",
        "start": 0.0,
        "end": 1.8,
        "confidence": 0.95
      }
    ],
    "language": "zh",
    "language_probability": 0.98,
    "audio_duration": 2.0
  }
}
```

## 正确性属性

*正确性属性是系统在所有有效执行中都应保持为真的特征或行为——本质上是关于系统应该做什么的形式化陈述。属性作为人类可读规范和机器可验证正确性保证之间的桥梁。*

基于需求分析，以下是本系统的核心正确性属性：

### 属性 1: 音频格式转换正确性

*对于任意*捕获的音频数据，转换后的输出必须是 16kHz 采样率、单声道 PCM 格式。

**验证: 需求 1.2**

### 属性 2: 音频缓冲区数据完整性

*对于任意*写入缓冲区的音频数据，在缓冲区未溢出的情况下，读取的数据应与写入的数据完全一致。

**验证: 需求 2.1**

### 属性 3: 音频分段时长有效性

*对于任意*长度的输入音频，分段后的每个片段时长必须在配置的范围内（1.5-3.0 秒），最后一个片段除外。

**验证: 需求 2.2**

### 属性 4: 分段重叠正确性

*对于任意*相邻的两个音频片段，它们之间的重叠时长应等于配置的重叠窗口值。

**验证: 需求 2.3**

### 属性 5: 分段参数验证

*对于任意*分段配置参数：
- 片段时长必须在 1.5-3.0 秒范围内，否则应被拒绝
- 重叠时长必须非负且小于片段时长，否则应被拒绝

**验证: 需求 2.4, 2.5**

### 属性 6: VAD 过滤一致性

*对于任意*音频片段：
- 当 VAD 启用且片段不包含语音时，该片段不应被发送到识别模型
- 当 VAD 禁用时，所有片段都应被发送到识别模型

**验证: 需求 3.2, 3.3**

### 属性 7: 转写结果完整性

*对于任意*成功的转写操作，返回的结果必须包含：
- 非空的文本内容
- 有效的开始时间戳（非负）
- 有效的结束时间戳（大于开始时间戳）

**验证: 需求 5.1, 5.2**

### 属性 8: JSON 序列化往返

*对于任意*有效的 TranscriptionResult 对象，序列化为 JSON 后再反序列化应产生等价的对象。

**验证: 需求 5.6**

### 属性 9: 配置验证完整性

*对于任意*系统配置，验证函数应检测所有无效参数并返回相应的错误信息，有效配置应通过验证。

**验证: 需求 6.6**

### 属性 10: 配置文件往返

*对于任意*有效的 AppConfig 对象，保存到 YAML 文件后再加载应产生等价的配置对象。

**验证: 需求 6.7**

### 属性 11: 错误恢复连续性

*对于任意*转写失败的片段，系统应继续处理后续片段，不应因单个片段失败而停止整个处理流程。

**验证: 需求 7.3**

## 错误处理

### 错误类型定义

```python
from enum import Enum
from dataclasses import dataclass
from typing import Optional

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

@dataclass
class SystemError:
    """系统错误"""
    code: ErrorCode
    severity: ErrorSeverity
    message: str
    details: Optional[str] = None
    recoverable: bool = True
```

### 错误处理策略

| 错误场景 | 严重程度 | 处理策略 |
|---------|---------|---------|
| 音频设备断开 | ERROR | 记录日志，尝试重连，最多重试 3 次 |
| 单个片段转写失败 | WARNING | 记录日志，跳过该片段，继续处理 |
| 模型文件缺失 | CRITICAL | 报告错误，优雅停止 |
| 配置文件无效 | ERROR | 报告具体错误，使用默认配置 |
| 输出文件写入失败 | WARNING | 记录日志，尝试备用路径 |
| 内存不足 | CRITICAL | 清理缓冲区，优雅停止 |

## 测试策略

### 测试框架选择

- **单元测试**: pytest
- **属性测试**: hypothesis
- **模拟**: pytest-mock, unittest.mock

### 测试类型

#### 1. 单元测试

针对各组件的具体功能进行测试：

- AudioBuffer 的读写操作
- AudioSegmenter 的分段逻辑
- ConfigManager 的配置解析和验证
- OutputHandler 的各种输出格式

#### 2. 属性测试

使用 hypothesis 库进行属性测试，每个属性测试至少运行 100 次迭代：

```python
from hypothesis import given, strategies as st, settings

@settings(max_examples=100)
@given(st.binary(min_size=1600, max_size=160000))
def test_audio_buffer_roundtrip(audio_data):
    """
    属性 2: 音频缓冲区数据完整性
    Feature: local-audio-transcription, Property 2: 音频缓冲区数据完整性
    """
    pass
```

#### 3. 集成测试

测试组件之间的交互：

- 音频采集 → 缓冲 → 分段 流程
- 分段 → VAD → 转写 流程
- 转写 → 输出 流程

### 测试覆盖要求

| 测试类型 | 覆盖目标 |
|---------|---------|
| 单元测试 | 所有公共方法和边界情况 |
| 属性测试 | 所有正确性属性 |
| 集成测试 | 主要数据流路径 |

### 属性测试配置

每个属性测试必须：
1. 运行至少 100 次迭代
2. 使用注释标注对应的设计文档属性
3. 标注格式: `Feature: local-audio-transcription, Property N: 属性描述`
