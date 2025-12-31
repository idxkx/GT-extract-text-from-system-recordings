"""
音频分段模块

将连续音频流切分为固定长度片段，支持重叠窗口。
"""

from typing import Generator, Optional
import numpy as np
from models import AudioSegment
from audio.buffer import AudioBuffer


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
        # 验证参数
        if not (1.5 <= segment_duration <= 3.0):
            raise ValueError(f"段时长必须在 1.5-3.0 秒范围内，当前值: {segment_duration}")
        
        if overlap_duration < 0:
            raise ValueError(f"重叠时长必须非负，当前值: {overlap_duration}")
        
        if overlap_duration >= segment_duration:
            raise ValueError(f"重叠时长 ({overlap_duration}) 必须小于段时长 ({segment_duration})")
        
        self.segment_duration = segment_duration
        self.overlap_duration = overlap_duration
        self.sample_rate = sample_rate
        
        # 计算样本数
        self.segment_samples = int(segment_duration * sample_rate)
        self.overlap_samples = int(overlap_duration * sample_rate)
        self.step_samples = self.segment_samples - self.overlap_samples
        
        # 状态变量
        self._total_samples_processed = 0  # 已处理的总样本数
        self._segment_count = 0  # 已生成的片段数
        
    def process(self, buffer: AudioBuffer) -> Generator[AudioSegment, None, None]:
        """
        从缓冲区生成音频片段
        
        Args:
            buffer: 音频缓冲区
            
        Yields:
            AudioSegment: 音频片段
        """
        while True:
            # 检查缓冲区中是否有足够的数据
            available = buffer.available_samples()
            
            # 如果可用数据不足一个完整片段，停止处理
            if available < self.segment_samples:
                break
            
            # 从缓冲区读取一个片段的数据
            segment_data = buffer.read(self.step_samples)
            if segment_data is None:
                break
            
            # 如果这不是第一个片段，需要包含重叠部分
            if self._segment_count > 0 and self.overlap_samples > 0:
                # 预览重叠部分的数据
                overlap_data = buffer.peek(self.overlap_samples)
                if overlap_data is not None:
                    # 将当前片段数据与重叠数据合并
                    full_segment_data = np.concatenate([segment_data, overlap_data])
                else:
                    # 如果没有足够的重叠数据，使用当前数据
                    full_segment_data = segment_data
            else:
                # 第一个片段或无重叠
                if len(segment_data) < self.segment_samples:
                    # 如果数据不足，尝试从缓冲区获取更多数据
                    additional_needed = self.segment_samples - len(segment_data)
                    additional_data = buffer.peek(additional_needed)
                    if additional_data is not None:
                        full_segment_data = np.concatenate([segment_data, additional_data[:additional_needed]])
                    else:
                        full_segment_data = segment_data
                else:
                    full_segment_data = segment_data[:self.segment_samples]
            
            # 确保片段长度正确
            if len(full_segment_data) > self.segment_samples:
                full_segment_data = full_segment_data[:self.segment_samples]
            
            # 计算时间戳
            start_time = self._total_samples_processed / self.sample_rate
            end_time = (self._total_samples_processed + len(full_segment_data)) / self.sample_rate
            
            # 创建音频片段对象
            segment = AudioSegment(
                data=full_segment_data,
                start_time=start_time,
                end_time=end_time,
                has_speech=True  # 默认为 True，VAD 模块会更新此值
            )
            
            # 更新状态
            self._total_samples_processed += self.step_samples
            self._segment_count += 1
            
            yield segment
    
    def reset(self) -> None:
        """重置分段器状态"""
        self._total_samples_processed = 0
        self._segment_count = 0
    
    @property
    def total_duration_processed(self) -> float:
        """获取已处理的总时长（秒）"""
        return self._total_samples_processed / self.sample_rate
    
    @property
    def segment_count(self) -> int:
        """获取已生成的片段数"""
        return self._segment_count