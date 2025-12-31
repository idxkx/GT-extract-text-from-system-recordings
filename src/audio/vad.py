"""
语音活动检测模块

基于 Silero VAD 模型实现语音活动检测功能。
"""

from typing import Optional
import numpy as np
import torch
import logging

logger = logging.getLogger(__name__)


class VoiceActivityDetector:
    """语音活动检测器（基于 Silero VAD）"""
    
    def __init__(self, threshold: float = 0.5, sample_rate: int = 16000):
        """
        初始化 VAD
        
        Args:
            threshold: 语音检测阈值 (0.0-1.0)
            sample_rate: 采样率（支持 8000 或 16000）
            
        Raises:
            ValueError: 参数超出有效范围
            RuntimeError: 模型加载失败
        """
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"阈值必须在 0.0-1.0 范围内，当前值: {threshold}")
        
        if sample_rate not in [8000, 16000]:
            raise ValueError(f"采样率必须是 8000 或 16000，当前值: {sample_rate}")
        
        self.threshold = threshold
        self.sample_rate = sample_rate
        self._model = None
        self._utils = None
        
        try:
            self._load_model()
        except Exception as e:
            logger.error(f"VAD 模型加载失败: {e}")
            raise RuntimeError(f"VAD 模型加载失败: {e}")
    
    def _load_model(self):
        """加载 Silero VAD 模型"""
        try:
            # 加载 Silero VAD 模型
            import torch
            
            # 使用 torch.hub 加载预训练模型
            self._model, self._utils = torch.hub.load(
                repo_or_dir='snakers4/silero-vad',
                model='silero_vad',
                force_reload=False,
                onnx=False
            )
            
            # 获取工具函数
            (get_speech_timestamps, save_audio, read_audio, 
             VADIterator, collect_chunks) = self._utils
            
            self._get_speech_timestamps = get_speech_timestamps
            self._vad_iterator = VADIterator(self._model)
            
            logger.info("Silero VAD 模型加载成功")
            
        except Exception as e:
            logger.error(f"加载 Silero VAD 模型时出错: {e}")
            raise
    
    def detect(self, audio: np.ndarray) -> bool:
        """
        检测音频片段是否包含语音
        
        Args:
            audio: 音频数据（numpy 数组，float32 格式）
            
        Returns:
            bool: True 表示包含语音
            
        Raises:
            ValueError: 音频数据格式无效
        """
        if audio is None or len(audio) == 0:
            return False
        
        try:
            # 确保音频数据是正确的格式
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)
            
            # 归一化音频数据到 [-1, 1] 范围
            if audio.max() > 1.0 or audio.min() < -1.0:
                audio = audio / np.max(np.abs(audio))
            
            # 转换为 torch tensor
            audio_tensor = torch.from_numpy(audio)
            
            # 获取语音概率
            speech_prob = self.get_speech_probability(audio)
            
            # 根据阈值判断是否包含语音
            return speech_prob >= self.threshold
            
        except Exception as e:
            logger.error(f"语音检测时出错: {e}")
            return False
    
    def get_speech_probability(self, audio: np.ndarray) -> float:
        """
        获取语音概率
        
        Args:
            audio: 音频数据（numpy 数组）
            
        Returns:
            float: 语音概率 (0.0-1.0)
            
        Raises:
            ValueError: 音频数据格式无效
        """
        if audio is None or len(audio) == 0:
            return 0.0
        
        try:
            # 确保音频数据是正确的格式
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)
            
            # 归一化音频数据到 [-1, 1] 范围
            if audio.max() > 1.0 or audio.min() < -1.0:
                audio = audio / np.max(np.abs(audio))
            
            # Silero VAD 需要特定长度的音频块
            # 16kHz: 512 samples (32ms), 8kHz: 256 samples (32ms)
            chunk_size = 512 if self.sample_rate == 16000 else 256
            
            # 如果音频长度不足，用零填充
            if len(audio) < chunk_size:
                padded_audio = np.zeros(chunk_size, dtype=np.float32)
                padded_audio[:len(audio)] = audio
                audio = padded_audio
            
            # 如果音频过长，分块处理并取平均值
            if len(audio) > chunk_size:
                num_chunks = len(audio) // chunk_size
                probabilities = []
                
                for i in range(num_chunks):
                    start_idx = i * chunk_size
                    end_idx = start_idx + chunk_size
                    chunk = audio[start_idx:end_idx]
                    
                    # 转换为 torch tensor
                    audio_tensor = torch.from_numpy(chunk)
                    
                    # 使用模型获取语音概率
                    with torch.no_grad():
                        speech_prob = self._model(audio_tensor, self.sample_rate).item()
                        probabilities.append(speech_prob)
                
                # 返回平均概率
                return max(0.0, min(1.0, np.mean(probabilities)))
            else:
                # 转换为 torch tensor
                audio_tensor = torch.from_numpy(audio)
                
                # 使用模型获取语音概率
                with torch.no_grad():
                    speech_prob = self._model(audio_tensor, self.sample_rate).item()
                
                # 确保返回值在 [0, 1] 范围内
                return max(0.0, min(1.0, speech_prob))
            
        except Exception as e:
            logger.error(f"获取语音概率时出错: {e}")
            return 0.0
    
    def reset(self) -> None:
        """重置 VAD 状态"""
        try:
            if hasattr(self, '_vad_iterator') and self._vad_iterator is not None:
                # 重新创建 VAD 迭代器以重置状态
                self._vad_iterator = self._utils[3](self._model)  # VADIterator
            logger.debug("VAD 状态已重置")
        except Exception as e:
            logger.error(f"重置 VAD 状态时出错: {e}")
    
    def __del__(self):
        """析构函数，清理资源"""
        try:
            if hasattr(self, '_model'):
                del self._model
            if hasattr(self, '_utils'):
                del self._utils
        except Exception:
            pass  # 忽略析构时的错误