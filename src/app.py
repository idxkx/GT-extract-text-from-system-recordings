# 主应用程序模块
"""
本模块实现主应用程序类，负责协调所有组件的工作。
包括音频采集、缓冲、分段、VAD、转写和输出的完整流程。
"""

import logging
import signal
import threading
import time
from typing import Optional, Dict, Any
import numpy as np

from models import AppConfig, SystemError, ErrorCode, ErrorSeverity
from config import ConfigManager
from audio.capture import AudioCaptureModule
from audio.buffer import AudioBuffer
from audio.segmenter import AudioSegmenter
from audio.vad import VoiceActivityDetector
from transcriber import TranscriberEngine
from output import create_output_handler, OutputHandler


logger = logging.getLogger(__name__)


class Application:
    """主应用程序"""
    
    def __init__(self, config: AppConfig):
        """
        初始化应用程序
        
        Args:
            config: 应用配置
        """
        self.config = config
        self._running = False
        self._stop_event = threading.Event()
        self._processing_thread: Optional[threading.Thread] = None
        
        # 组件实例
        self._audio_capture: Optional[AudioCaptureModule] = None
        self._audio_buffer: Optional[AudioBuffer] = None
        self._segmenter: Optional[AudioSegmenter] = None
        self._vad: Optional[VoiceActivityDetector] = None
        self._transcriber: Optional[TranscriberEngine] = None
        self._output_handler: Optional[OutputHandler] = None
        
        # 统计信息
        self._stats = {
            "start_time": None,
            "segments_processed": 0,
            "segments_with_speech": 0,
            "transcription_errors": 0,
            "last_error": None,
            "audio_capture_errors": 0,
            "processing_errors": 0
        }
        
        # 初始化组件
        self._initialize_components()
        
        # 设置信号处理
        self._setup_signal_handlers()
    
    def _initialize_components(self) -> None:
        """初始化所有组件"""
        try:
            logger.info("正在初始化应用程序组件...")
            
            # 初始化音频采集模块
            self._audio_capture = AudioCaptureModule(
                device_index=self.config.audio.device_index
            )
            
            # 初始化音频缓冲区
            self._audio_buffer = AudioBuffer(
                max_duration_seconds=30.0,  # 30秒缓冲
                sample_rate=self.config.audio.sample_rate
            )
            
            # 初始化音频分段器
            self._segmenter = AudioSegmenter(
                segment_duration=self.config.segment.duration,
                overlap_duration=self.config.segment.overlap,
                sample_rate=self.config.audio.sample_rate
            )
            
            # 初始化 VAD（如果启用）
            if self.config.vad.enabled:
                self._vad = VoiceActivityDetector(
                    threshold=self.config.vad.threshold,
                    sample_rate=self.config.audio.sample_rate
                )
                logger.info("VAD 已启用")
            else:
                logger.info("VAD 已禁用")
            
            # 初始化转写引擎
            self._transcriber = TranscriberEngine(
                model_size=self.config.model.size,
                device=self.config.model.device,
                compute_type=self.config.model.compute_type,
                model_path=self.config.model.model_path,
                local_files_only=self.config.model.local_files_only
            )
            
            # 初始化输出处理器
            self._output_handler = create_output_handler(
                console_enabled=self.config.output.console,
                file_path=self.config.output.file_path,
                websocket_port=self.config.output.websocket_port,
                show_timestamps=True,
                show_confidence=False
            )
            
            logger.info("所有组件初始化完成")
            
        except Exception as e:
            logger.error(f"组件初始化失败: {e}")
            raise SystemError(
                code=ErrorCode.MODEL_LOAD_FAILED,
                severity=ErrorSeverity.CRITICAL,
                message=f"应用程序初始化失败: {e}",
                recoverable=False
            )
    
    def _setup_signal_handlers(self) -> None:
        """设置信号处理器"""
        try:
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)
            logger.debug("信号处理器设置完成")
        except Exception as e:
            logger.warning(f"设置信号处理器失败: {e}")
    
    def _signal_handler(self, signum, frame) -> None:
        """信号处理函数"""
        logger.info(f"收到信号 {signum}，正在优雅停止...")
        self.stop()
    
    def start(self) -> None:
        """启动应用程序"""
        if self._running:
            logger.warning("应用程序已在运行")
            return
        
        try:
            logger.info("正在启动本地音频转文本系统...")
            
            # 重置统计信息
            self._stats["start_time"] = time.time()
            self._stats["segments_processed"] = 0
            self._stats["segments_with_speech"] = 0
            self._stats["transcription_errors"] = 0
            self._stats["last_error"] = None
            self._stats["audio_capture_errors"] = 0
            self._stats["processing_errors"] = 0
            
            # 清空缓冲区和重置分段器
            if self._audio_buffer:
                self._audio_buffer.clear()
            if self._segmenter:
                self._segmenter.reset()
            if self._vad:
                self._vad.reset()
            
            # 启动处理线程
            self._stop_event.clear()
            self._processing_thread = threading.Thread(
                target=self._processing_loop,
                name="AudioProcessingThread",
                daemon=True
            )
            self._processing_thread.start()
            
            # 启动音频采集
            self._audio_capture.start(self._audio_callback)
            
            self._running = True
            logger.info("系统启动成功，开始实时转写...")
            
        except Exception as e:
            self._running = False
            self._handle_error(e, "startup")
            raise
    
    def stop(self) -> None:
        """停止应用程序"""
        if not self._running:
            return
        
        logger.info("正在停止应用程序...")
        self._running = False
        self._stop_event.set()
        
        try:
            # 停止音频采集
            if self._audio_capture:
                self._audio_capture.stop()
            
            # 等待处理线程结束
            if self._processing_thread and self._processing_thread.is_alive():
                self._processing_thread.join(timeout=5.0)
                if self._processing_thread.is_alive():
                    logger.warning("处理线程未能在超时时间内结束")
            
            # 关闭输出处理器
            if self._output_handler:
                self._output_handler.close()
            
            # 打印统计信息
            self._print_final_stats()
            
            logger.info("应用程序已停止")
            
        except Exception as e:
            logger.error(f"停止应用程序时出错: {e}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """
        获取健康状态
        
        Returns:
            Dict[str, Any]: 健康状态信息
        """
        status = {
            "running": self._running,
            "uptime_seconds": 0,
            "components": {},
            "statistics": self._stats.copy()
        }
        
        if self._stats["start_time"]:
            status["uptime_seconds"] = time.time() - self._stats["start_time"]
        
        # 获取各组件状态
        if self._audio_capture:
            status["components"]["audio_capture"] = self._audio_capture.get_health_status()
        
        if self._audio_buffer:
            status["components"]["audio_buffer"] = {
                "available_samples": self._audio_buffer.available_samples(),
                "max_samples": self._audio_buffer.max_samples
            }
        
        if self._segmenter:
            status["components"]["segmenter"] = {
                "total_duration_processed": self._segmenter.total_duration_processed,
                "segment_count": self._segmenter.segment_count
            }
        
        if self._transcriber:
            status["components"]["transcriber"] = self._transcriber.get_model_info()
        
        return status
    
    def _audio_callback(self, data: np.ndarray) -> None:
        """
        音频数据回调函数
        
        Args:
            data: 音频数据
        """
        try:
            if not self._running or self._audio_buffer is None:
                return
            
            # 将音频数据写入缓冲区
            self._audio_buffer.write(data)
            
        except Exception as e:
            self._stats["audio_capture_errors"] += 1
            self._handle_error(e, "audio_callback")
    
    def _processing_loop(self) -> None:
        """处理循环"""
        logger.info("音频处理循环已启动")
        
        try:
            while self._running and not self._stop_event.is_set():
                try:
                    # 从缓冲区生成音频片段
                    for segment in self._segmenter.process(self._audio_buffer):
                        if not self._running:
                            break
                        
                        self._stats["segments_processed"] += 1
                        
                        # VAD 检测（如果启用）
                        if self._vad:
                            segment.has_speech = self._vad.detect(segment.data)
                            if not segment.has_speech:
                                logger.debug(f"跳过无语音片段: {segment.start_time:.2f}-{segment.end_time:.2f}s")
                                continue
                        
                        self._stats["segments_with_speech"] += 1
                        
                        # 转写音频片段
                        try:
                            transcription_result = self._transcriber.transcribe(
                                segment.data,
                                language=self.config.model.language
                            )
                            
                            # 输出结果
                            if self._output_handler:
                                self._output_handler.emit(transcription_result, segment)
                            
                        except SystemError as e:
                            self._stats["transcription_errors"] += 1
                            if e.severity == ErrorSeverity.CRITICAL:
                                raise  # 严重错误需要停止系统
                            else:
                                # 警告级别错误，记录并继续
                                self._handle_error(e, "transcription")
                        
                        except Exception as e:
                            self._stats["transcription_errors"] += 1
                            self._handle_error(e, "transcription")
                    
                    # 短暂休眠以避免过度占用 CPU
                    time.sleep(0.1)
                    
                except Exception as e:
                    self._stats["processing_errors"] += 1
                    self._handle_error(e, "processing_loop")
                    time.sleep(1.0)  # 出错后稍长时间休眠
        
        except Exception as e:
            logger.error(f"处理循环严重错误: {e}")
            self._handle_error(e, "processing_loop_critical")
        
        finally:
            logger.info("音频处理循环已结束")
    
    def _handle_error(self, error: Exception, component: str) -> None:
        """
        错误处理
        
        Args:
            error: 异常对象
            component: 出错的组件名称
        """
        error_msg = f"组件 {component} 出错: {error}"
        self._stats["last_error"] = error_msg
        
        if isinstance(error, SystemError):
            if error.severity == ErrorSeverity.CRITICAL:
                logger.critical(error_msg)
                # 严重错误需要停止系统
                self.stop()
            elif error.severity == ErrorSeverity.ERROR:
                logger.error(error_msg)
                # 错误级别，记录但继续运行
            else:
                logger.warning(error_msg)
        else:
            logger.error(error_msg)
    
    def _print_final_stats(self) -> None:
        """打印最终统计信息"""
        if not self._stats["start_time"]:
            return
        
        uptime = time.time() - self._stats["start_time"]
        
        logger.info("=== 运行统计 ===")
        logger.info(f"运行时长: {uptime:.1f} 秒")
        logger.info(f"处理片段总数: {self._stats['segments_processed']}")
        logger.info(f"包含语音片段: {self._stats['segments_with_speech']}")
        logger.info(f"转写错误次数: {self._stats['transcription_errors']}")
        logger.info(f"音频采集错误: {self._stats['audio_capture_errors']}")
        logger.info(f"处理错误次数: {self._stats['processing_errors']}")
        
        if self._stats["segments_processed"] > 0:
            success_rate = (self._stats["segments_processed"] - self._stats["transcription_errors"]) / self._stats["segments_processed"] * 100
            logger.info(f"转写成功率: {success_rate:.1f}%")
        
        if uptime > 0 and self._stats["segments_with_speech"] > 0:
            throughput = self._stats["segments_with_speech"] / uptime
            logger.info(f"处理吞吐量: {throughput:.2f} 片段/秒")
    
    def is_running(self) -> bool:
        """检查应用程序是否正在运行"""
        return self._running
    
    def __del__(self):
        """析构函数，确保资源清理"""
        try:
            self.stop()
        except Exception:
            pass