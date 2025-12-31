"""
音频缓冲区模块

实现线程安全的环形缓冲区，用于存储待处理的 PCM 音频数据。
"""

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
        self.sample_rate = sample_rate
        self.max_samples = int(max_duration_seconds * sample_rate)
        
        # 环形缓冲区数据
        self._buffer = np.zeros(self.max_samples, dtype=np.float32)
        self._write_pos = 0  # 写入位置
        self._read_pos = 0   # 读取位置
        self._available = 0  # 可用样本数
        
        # 线程锁
        self._lock = threading.RLock()
    
    def write(self, data: np.ndarray) -> None:
        """
        写入音频数据
        
        Args:
            data: 音频数据数组
        """
        if data.size == 0:
            return
            
        # 确保数据是 float32 类型
        if data.dtype != np.float32:
            data = data.astype(np.float32)
        
        with self._lock:
            samples_to_write = min(data.size, self.max_samples)
            
            # 如果写入的数据会导致缓冲区溢出，先清理旧数据
            if self._available + samples_to_write > self.max_samples:
                # 计算需要丢弃的样本数
                samples_to_drop = self._available + samples_to_write - self.max_samples
                self._advance_read_pos(samples_to_drop)
            
            # 写入数据
            data_to_write = data[-samples_to_write:] if data.size > samples_to_write else data
            
            # 处理环形缓冲区的边界情况
            if self._write_pos + samples_to_write <= self.max_samples:
                # 数据可以连续写入
                self._buffer[self._write_pos:self._write_pos + samples_to_write] = data_to_write
            else:
                # 数据需要分两部分写入
                first_part_size = self.max_samples - self._write_pos
                second_part_size = samples_to_write - first_part_size
                
                self._buffer[self._write_pos:] = data_to_write[:first_part_size]
                self._buffer[:second_part_size] = data_to_write[first_part_size:]
            
            # 更新写入位置和可用样本数
            self._write_pos = (self._write_pos + samples_to_write) % self.max_samples
            self._available = min(self._available + samples_to_write, self.max_samples)
    
    def read(self, num_samples: int) -> Optional[np.ndarray]:
        """
        读取指定数量的样本
        
        Args:
            num_samples: 要读取的样本数
            
        Returns:
            读取的音频数据，如果可用数据不足则返回 None
        """
        if num_samples <= 0:
            return None
            
        with self._lock:
            if self._available < num_samples:
                return None
            
            # 读取数据
            result = self._read_samples(num_samples)
            
            # 更新读取位置和可用样本数
            self._advance_read_pos(num_samples)
            
            return result
    
    def peek(self, num_samples: int) -> Optional[np.ndarray]:
        """
        预览数据但不移除
        
        Args:
            num_samples: 要预览的样本数
            
        Returns:
            预览的音频数据，如果可用数据不足则返回 None
        """
        if num_samples <= 0:
            return None
            
        with self._lock:
            if self._available < num_samples:
                return None
            
            # 只读取数据，不更新位置
            return self._read_samples(num_samples)
    
    def available_samples(self) -> int:
        """
        返回可用样本数
        
        Returns:
            当前缓冲区中可用的样本数
        """
        with self._lock:
            return self._available
    
    def clear(self) -> None:
        """清空缓冲区"""
        with self._lock:
            self._write_pos = 0
            self._read_pos = 0
            self._available = 0
            # 不需要清零整个缓冲区，只需重置位置即可
    
    def _read_samples(self, num_samples: int) -> np.ndarray:
        """
        内部方法：从缓冲区读取样本（不更新位置）
        
        Args:
            num_samples: 要读取的样本数
            
        Returns:
            读取的音频数据
        """
        result = np.zeros(num_samples, dtype=np.float32)
        
        # 处理环形缓冲区的边界情况
        if self._read_pos + num_samples <= self.max_samples:
            # 数据可以连续读取
            result[:] = self._buffer[self._read_pos:self._read_pos + num_samples]
        else:
            # 数据需要分两部分读取
            first_part_size = self.max_samples - self._read_pos
            second_part_size = num_samples - first_part_size
            
            result[:first_part_size] = self._buffer[self._read_pos:]
            result[first_part_size:] = self._buffer[:second_part_size]
        
        return result
    
    def _advance_read_pos(self, num_samples: int) -> None:
        """
        内部方法：推进读取位置
        
        Args:
            num_samples: 要推进的样本数
        """
        self._read_pos = (self._read_pos + num_samples) % self.max_samples
        self._available -= num_samples