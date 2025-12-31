# 转写引擎模块
"""
基于 Faster-Whisper 的语音识别引擎实现。
支持本地模型加载、CPU/GPU 推理、多语言识别等功能。
"""

import logging
import os
from pathlib import Path
from typing import List, Optional, Union
import numpy as np

try:
    from faster_whisper import WhisperModel
    from faster_whisper.transcribe import Segment
except ImportError as e:
    raise ImportError(
        "faster-whisper 未安装。请运行: pip install faster-whisper"
    ) from e

from models import (
    TranscriptionSegment, 
    TranscriptionResult, 
    ModelSize, 
    ComputeType, 
    DeviceType,
    SystemError,
    ErrorCode,
    ErrorSeverity
)


logger = logging.getLogger(__name__)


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
            SystemError: 模型文件不存在且 local_files_only=True
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.model_path = model_path
        self.local_files_only = local_files_only
        self._model: Optional[WhisperModel] = None
        self._model_loaded = False
        
        # 验证参数
        self._validate_parameters()
        
        # 初始化模型
        self._initialize_model()
    
    def _validate_parameters(self) -> None:
        """验证初始化参数"""
        valid_model_sizes = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
        if self.model_size not in valid_model_sizes:
            raise ValueError(f"无效的模型大小: {self.model_size}. 支持的大小: {valid_model_sizes}")
        
        valid_devices = ["cpu", "cuda"]
        if self.device not in valid_devices:
            raise ValueError(f"无效的设备类型: {self.device}. 支持的设备: {valid_devices}")
        
        valid_compute_types = ["int8", "float16", "float32"]
        if self.compute_type not in valid_compute_types:
            raise ValueError(f"无效的计算类型: {self.compute_type}. 支持的类型: {valid_compute_types}")
    
    def _initialize_model(self) -> None:
        """初始化 Whisper 模型"""
        try:
            # 设置环境变量以禁用网络访问（如果需要）
            if self.local_files_only:
                os.environ["HF_HUB_OFFLINE"] = "1"
                os.environ["TRANSFORMERS_OFFLINE"] = "1"
            
            # 确定模型路径
            model_name_or_path = self.model_path if self.model_path else self.model_size
            
            # 检查本地模型文件是否存在（仅当指定了路径时）
            if self.model_path and not Path(self.model_path).exists():
                if self.local_files_only:
                    raise SystemError(
                        code=ErrorCode.MODEL_NOT_FOUND,
                        severity=ErrorSeverity.CRITICAL,
                        message=f"模型文件不存在: {self.model_path}",
                        details="local_files_only=True 时必须提供有效的本地模型路径",
                        recoverable=False
                    )
            
            # 创建模型实例
            self._model = WhisperModel(
                model_name_or_path,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=self.local_files_only
            )
            
            self._model_loaded = True
            logger.info(f"成功加载 Whisper 模型: {model_name_or_path} (设备: {self.device}, 计算类型: {self.compute_type})")
            
        except Exception as e:
            self._model_loaded = False
            if isinstance(e, SystemError):
                raise
            
            # 处理其他异常
            error_msg = f"加载 Whisper 模型失败: {str(e)}"
            if "No such file or directory" in str(e) or "not found" in str(e).lower():
                raise SystemError(
                    code=ErrorCode.MODEL_NOT_FOUND,
                    severity=ErrorSeverity.CRITICAL,
                    message=error_msg,
                    details=f"模型: {model_name_or_path}, 设备: {self.device}",
                    recoverable=False
                ) from e
            else:
                raise SystemError(
                    code=ErrorCode.MODEL_LOAD_FAILED,
                    severity=ErrorSeverity.CRITICAL,
                    message=error_msg,
                    details=f"模型: {model_name_or_path}, 设备: {self.device}",
                    recoverable=False
                ) from e
    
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
            
        Raises:
            SystemError: 转写失败或模型未加载
        """
        if not self._model_loaded or self._model is None:
            raise SystemError(
                code=ErrorCode.MODEL_LOAD_FAILED,
                severity=ErrorSeverity.ERROR,
                message="模型未加载，无法进行转写",
                recoverable=True
            )
        
        try:
            # 验证音频数据
            if audio.size == 0:
                logger.warning("收到空音频数据，返回空转写结果")
                return TranscriptionResult(
                    segments=[],
                    language="unknown",
                    language_probability=0.0,
                    audio_duration=0.0
                )
            
            # 确保音频数据是 float32 格式，范围在 [-1, 1]
            if audio.dtype != np.float32:
                # 假设输入是 int16 格式，转换为 float32
                if audio.dtype == np.int16:
                    audio = audio.astype(np.float32) / 32768.0
                else:
                    audio = audio.astype(np.float32)
            
            # 计算音频时长
            sample_rate = 16000  # 假设输入是 16kHz
            audio_duration = len(audio) / sample_rate
            
            # 执行转写
            segments_iter, info = self._model.transcribe(
                audio,
                language=language,
                beam_size=5,
                best_of=5,
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=False,  # 我们已经在外部进行了 VAD
                vad_parameters=None
            )
            
            # 收集转写片段
            transcription_segments = []
            for segment in segments_iter:
                transcription_segments.append(TranscriptionSegment(
                    text=segment.text.strip(),
                    start=segment.start,
                    end=segment.end,
                    confidence=getattr(segment, 'avg_logprob', 0.0)  # 使用平均对数概率作为置信度
                ))
            
            # 创建转写结果
            result = TranscriptionResult(
                segments=transcription_segments,
                language=info.language,
                language_probability=info.language_probability,
                audio_duration=audio_duration
            )
            
            logger.debug(f"转写完成: {len(transcription_segments)} 个片段, 语言: {info.language}")
            return result
            
        except Exception as e:
            error_msg = f"音频转写失败: {str(e)}"
            logger.error(error_msg)
            raise SystemError(
                code=ErrorCode.TRANSCRIPTION_FAILED,
                severity=ErrorSeverity.WARNING,  # 单个片段失败不应停止整个系统
                message=error_msg,
                details=f"音频时长: {len(audio) / 16000:.2f}秒",
                recoverable=True
            ) from e
    
    def is_model_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self._model_loaded and self._model is not None
    
    def get_supported_languages(self) -> List[str]:
        """
        获取支持的语言列表
        
        Returns:
            List[str]: 支持的语言代码列表
        """
        # Whisper 支持的语言列表
        # 这是 Whisper 模型支持的主要语言
        return [
            "af", "am", "ar", "as", "az", "ba", "be", "bg", "bn", "bo", "br", "bs",
            "ca", "cs", "cy", "da", "de", "el", "en", "es", "et", "eu", "fa", "fi",
            "fo", "fr", "gl", "gu", "ha", "haw", "he", "hi", "hr", "ht", "hu", "hy",
            "id", "is", "it", "ja", "jw", "ka", "kk", "km", "kn", "ko", "la", "lb",
            "ln", "lo", "lt", "lv", "mg", "mi", "mk", "ml", "mn", "mr", "ms", "mt",
            "my", "ne", "nl", "nn", "no", "oc", "pa", "pl", "ps", "pt", "ro", "ru",
            "sa", "sd", "si", "sk", "sl", "sn", "so", "sq", "sr", "su", "sv", "sw",
            "ta", "te", "tg", "th", "tk", "tl", "tr", "tt", "uk", "ur", "uz", "vi",
            "yi", "yo", "zh"
        ]
    
    def get_model_info(self) -> dict:
        """
        获取模型信息
        
        Returns:
            dict: 模型信息字典
        """
        return {
            "model_size": self.model_size,
            "device": self.device,
            "compute_type": self.compute_type,
            "model_path": self.model_path,
            "local_files_only": self.local_files_only,
            "model_loaded": self._model_loaded,
            "supported_languages_count": len(self.get_supported_languages())
        }
    
    def __del__(self):
        """析构函数，清理资源"""
        if hasattr(self, '_model') and self._model is not None:
            try:
                # 清理模型资源
                del self._model
            except Exception:
                pass  # 忽略清理时的异常