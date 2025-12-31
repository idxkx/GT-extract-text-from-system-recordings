# 音频采集模块
"""
基于 PyAudioWPatch 的 WASAPI Loopback 音频采集实现。
支持捕获 Windows 系统音频输出并转换为 16kHz 单声道 PCM 格式。
"""

import logging
import threading
import time
from typing import Optional, Callable, List, Dict, Any
import numpy as np
import pyaudiowpatch as pyaudio
import audioop

from models import AudioDeviceInfo, SystemError, ErrorCode, ErrorSeverity


logger = logging.getLogger(__name__)


class AudioCaptureModule:
    """WASAPI Loopback 音频采集模块"""
    
    def __init__(self, device_index: Optional[int] = None):
        """
        初始化音频采集模块
        
        Args:
            device_index: 指定设备索引，None 表示使用默认输出设备
        """
        self.device_index = device_index
        self.target_sample_rate = 16000
        self.target_channels = 1
        self.chunk_size = 1024
        
        self._pyaudio = None
        self._stream = None
        self._callback = None
        self._is_running = False
        self._thread = None
        self._stop_event = threading.Event()
        
        # 设备信息缓存
        self._device_info = None
        self._original_sample_rate = None
        self._original_channels = None
        
        # 健康状态
        self._last_error = None
        self._frames_captured = 0
        self._start_time = None
    
    def list_loopback_devices(self) -> List[AudioDeviceInfo]:
        """列出所有支持 Loopback 的音频输出设备"""
        devices = []
        
        try:
            if self._pyaudio is None:
                self._pyaudio = pyaudio.PyAudio()
            
            device_count = self._pyaudio.get_device_count()
            
            for i in range(device_count):
                try:
                    device_info = self._pyaudio.get_device_info_by_index(i)
                    
                    # 检查是否为 loopback 设备
                    if device_info.get('isLoopbackDevice', False):
                        devices.append(AudioDeviceInfo(
                            index=i,
                            name=device_info['name'],
                            sample_rate=int(device_info['defaultSampleRate']),
                            channels=device_info['maxInputChannels'],  # loopback 设备使用 input channels
                            is_loopback=True
                        ))
                            
                except Exception as e:
                    logger.warning(f"获取设备 {i} 信息失败: {e}")
                    continue
            
            # 如果没有找到任何 loopback 设备，尝试获取默认的 WASAPI loopback 设备
            if not devices:
                try:
                    default_loopback = self._pyaudio.get_default_wasapi_loopback()
                    if default_loopback:
                        devices.append(AudioDeviceInfo(
                            index=default_loopback['index'],
                            name=default_loopback['name'],
                            sample_rate=int(default_loopback['defaultSampleRate']),
                            channels=default_loopback['maxInputChannels'],
                            is_loopback=True
                        ))
                except Exception as e:
                    logger.warning(f"获取默认 WASAPI loopback 设备失败: {e}")
            
            logger.info(f"找到 {len(devices)} 个支持 Loopback 的设备")
            return devices
            
        except Exception as e:
            logger.error(f"列出音频设备失败: {e}")
            raise SystemError(
                ErrorCode.AUDIO_DEVICE_NOT_FOUND,
                ErrorSeverity.ERROR,
                f"无法列出音频设备: {e}"
            )
    
    def start(self, callback: Callable[[np.ndarray], None]) -> None:
        """
        开始音频采集
        
        Args:
            callback: 音频数据回调函数，接收 16kHz 单声道 PCM 数据
        """
        if self._is_running:
            logger.warning("音频采集已在运行")
            return
        
        try:
            self._callback = callback
            self._stop_event.clear()
            
            # 初始化 PyAudio
            if self._pyaudio is None:
                self._pyaudio = pyaudio.PyAudio()
            
            # 获取设备信息
            self._setup_device()
            
            # 创建音频流
            self._create_stream()
            
            # 启动采集线程
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._is_running = True
            self._start_time = time.time()
            self._frames_captured = 0
            self._last_error = None
            
            self._thread.start()
            logger.info(f"音频采集已启动，设备: {self._device_info['name']}")
            
        except Exception as e:
            self._is_running = False
            self._last_error = str(e)
            logger.error(f"启动音频采集失败: {e}")
            raise SystemError(
                ErrorCode.AUDIO_CAPTURE_FAILED,
                ErrorSeverity.ERROR,
                f"启动音频采集失败: {e}"
            )
    
    def stop(self) -> None:
        """停止音频采集"""
        if not self._is_running:
            return
        
        logger.info("正在停止音频采集...")
        self._is_running = False
        self._stop_event.set()
        
        # 等待线程结束
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        
        # 关闭音频流
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception as e:
                logger.warning(f"关闭音频流时出错: {e}")
            finally:
                self._stream = None
        
        # 清理 PyAudio
        if self._pyaudio:
            try:
                self._pyaudio.terminate()
            except Exception as e:
                logger.warning(f"清理 PyAudio 时出错: {e}")
            finally:
                self._pyaudio = None
        
        logger.info("音频采集已停止")
    
    def is_running(self) -> bool:
        """检查采集是否正在运行"""
        return self._is_running
    
    def get_health_status(self) -> Dict[str, Any]:
        """获取健康状态信息"""
        status = {
            "is_running": self._is_running,
            "frames_captured": self._frames_captured,
            "last_error": self._last_error,
            "device_info": None,
            "uptime_seconds": 0
        }
        
        if self._device_info:
            status["device_info"] = {
                "name": self._device_info["name"],
                "sample_rate": self._original_sample_rate,
                "channels": self._original_channels
            }
        
        if self._start_time:
            status["uptime_seconds"] = time.time() - self._start_time
        
        return status
    
    def _setup_device(self) -> None:
        """设置音频设备"""
        try:
            if self.device_index is None:
                # 使用默认 WASAPI loopback 设备
                default_loopback = self._pyaudio.get_default_wasapi_loopback()
                if default_loopback:
                    self.device_index = default_loopback['index']
                    self._device_info = default_loopback
                else:
                    raise Exception("未找到默认的 WASAPI loopback 设备")
            else:
                # 使用指定的设备
                self._device_info = self._pyaudio.get_device_info_by_index(self.device_index)
            
            self._original_sample_rate = int(self._device_info['defaultSampleRate'])
            self._original_channels = self._device_info['maxInputChannels']
            
            logger.info(f"选择设备: {self._device_info['name']}")
            logger.info(f"原始格式: {self._original_sample_rate}Hz, {self._original_channels} 声道")
            
        except Exception as e:
            raise SystemError(
                ErrorCode.AUDIO_DEVICE_NOT_FOUND,
                ErrorSeverity.ERROR,
                f"设置音频设备失败: {e}"
            )
    
    def _create_stream(self) -> None:
        """创建音频流"""
        try:
            self._stream = self._pyaudio.open(
                format=pyaudio.paInt16,
                channels=self._original_channels,
                rate=self._original_sample_rate,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=self.chunk_size
            )
            
        except Exception as e:
            raise SystemError(
                ErrorCode.AUDIO_CAPTURE_FAILED,
                ErrorSeverity.ERROR,
                f"创建音频流失败: {e}"
            )
    
    def _capture_loop(self) -> None:
        """音频采集循环"""
        logger.info("音频采集循环已启动")
        
        try:
            while self._is_running and not self._stop_event.is_set():
                try:
                    # 读取音频数据
                    data = self._stream.read(self.chunk_size, exception_on_overflow=False)
                    
                    if data:
                        # 转换音频格式
                        processed_data = self._process_audio_data(data)
                        
                        if processed_data is not None and len(processed_data) > 0:
                            # 调用回调函数
                            if self._callback:
                                self._callback(processed_data)
                            
                            self._frames_captured += len(processed_data)
                
                except Exception as e:
                    if self._is_running:  # 只在运行时记录错误
                        logger.error(f"音频采集循环出错: {e}")
                        self._last_error = str(e)
                        time.sleep(0.1)  # 短暂延迟后重试
                
        except Exception as e:
            logger.error(f"音频采集循环严重错误: {e}")
            self._last_error = str(e)
        
        finally:
            logger.info("音频采集循环已结束")
    
    def _process_audio_data(self, data: bytes) -> Optional[np.ndarray]:
        """
        处理音频数据：格式转换和重采样
        
        Args:
            data: 原始音频数据
            
        Returns:
            处理后的 16kHz 单声道 PCM 数据
        """
        try:
            # 转换为 numpy 数组
            audio_array = np.frombuffer(data, dtype=np.int16)
            
            # 如果是多声道，转换为单声道
            if self._original_channels > 1:
                audio_array = audio_array.reshape(-1, self._original_channels)
                # 取平均值转为单声道
                audio_array = np.mean(audio_array, axis=1, dtype=np.int16)
            
            # 重采样到目标采样率
            if self._original_sample_rate != self.target_sample_rate:
                audio_array = self._resample_audio(audio_array)
            
            return audio_array
            
        except Exception as e:
            logger.error(f"音频数据处理失败: {e}")
            raise SystemError(
                ErrorCode.AUDIO_FORMAT_ERROR,
                ErrorSeverity.WARNING,
                f"音频格式转换失败: {e}"
            )
    
    def _resample_audio(self, audio_data: np.ndarray) -> np.ndarray:
        """
        重采样音频数据
        
        Args:
            audio_data: 输入音频数据
            
        Returns:
            重采样后的音频数据
        """
        try:
            # 使用 audioop 进行重采样
            # 先转换为 bytes
            audio_bytes = audio_data.astype(np.int16).tobytes()
            
            # 计算重采样比率
            ratio = self.target_sample_rate / self._original_sample_rate
            
            # 使用 audioop.ratecv 进行重采样
            resampled_bytes, _ = audioop.ratecv(
                audio_bytes,
                2,  # 16-bit samples
                1,  # mono
                self._original_sample_rate,
                self.target_sample_rate,
                None
            )
            
            # 转换回 numpy 数组
            resampled_array = np.frombuffer(resampled_bytes, dtype=np.int16)
            
            return resampled_array
            
        except Exception as e:
            logger.error(f"音频重采样失败: {e}")
            # 如果重采样失败，返回原始数据
            return audio_data
    
    def __del__(self):
        """析构函数，确保资源清理"""
        try:
            self.stop()
        except Exception:
            pass