# 输出处理模块
"""
本模块实现各种输出处理器，用于将转写结果输出到不同的目标。
支持控制台输出、JSON 文件输出、WebSocket 输出和组合输出。
"""

import json
import logging
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Set
import asyncio
import websockets
from websockets.server import WebSocketServerProtocol

from models import TranscriptionResult, AudioSegment, ErrorCode, ErrorSeverity, SystemError


# ============================================================================
# 输出处理器基类
# ============================================================================

class OutputHandler(ABC):
    """输出处理器基类"""
    
    @abstractmethod
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """
        输出转写结果
        
        Args:
            result: 转写结果
            segment_info: 音频片段信息
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """关闭输出处理器，清理资源"""
        pass


# ============================================================================
# 控制台输出处理器
# ============================================================================

class ConsoleOutputHandler(OutputHandler):
    """控制台输出处理器"""
    
    def __init__(self, show_timestamps: bool = True, show_confidence: bool = False):
        """
        初始化控制台输出处理器
        
        Args:
            show_timestamps: 是否显示时间戳
            show_confidence: 是否显示置信度
        """
        self.show_timestamps = show_timestamps
        self.show_confidence = show_confidence
        self.logger = logging.getLogger(__name__)
    
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """输出转写结果到控制台"""
        try:
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            # 构建输出文本
            output_parts = []
            
            if self.show_timestamps:
                output_parts.append(f"[{timestamp}]")
            
            # 合并所有转写片段的文本
            full_text = " ".join(seg.text.strip() for seg in result.segments if seg.text.strip())
            
            if full_text:
                output_parts.append(f"({result.language})")
                output_parts.append(full_text)
                
                if self.show_confidence:
                    avg_confidence = sum(seg.confidence for seg in result.segments) / len(result.segments)
                    output_parts.append(f"[置信度: {avg_confidence:.2f}]")
            
            if output_parts:
                print(" ".join(output_parts))
                
        except Exception as e:
            self.logger.error(f"控制台输出失败: {e}")
    
    def close(self) -> None:
        """关闭控制台输出处理器（无需特殊处理）"""
        pass


# ============================================================================
# 文件输出处理器
# ============================================================================

class FileOutputHandler(OutputHandler):
    """文件输出处理器（JSON 格式）"""
    
    def __init__(self, file_path: str, append_mode: bool = True):
        """
        初始化文件输出处理器
        
        Args:
            file_path: 输出文件路径
            append_mode: 是否以追加模式写入
        """
        self.file_path = Path(file_path)
        self.append_mode = append_mode
        self.logger = logging.getLogger(__name__)
        self._lock = threading.Lock()
        
        # 确保输出目录存在
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 如果不是追加模式，清空文件
        if not append_mode and self.file_path.exists():
            self.file_path.unlink()
    
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """输出转写结果到 JSON 文件"""
        try:
            # 构建输出数据
            output_data = {
                "timestamp": datetime.now().isoformat(),
                "audio_segment": {
                    "start_time": segment_info.start_time,
                    "end_time": segment_info.end_time,
                    "has_speech": segment_info.has_speech
                },
                "transcription": {
                    "text": " ".join(seg.text.strip() for seg in result.segments if seg.text.strip()),
                    "segments": [
                        {
                            "text": seg.text,
                            "start": seg.start,
                            "end": seg.end,
                            "confidence": seg.confidence
                        }
                        for seg in result.segments
                    ],
                    "language": result.language,
                    "language_probability": result.language_probability,
                    "audio_duration": result.audio_duration
                }
            }
            
            # 线程安全地写入文件
            with self._lock:
                mode = 'a' if self.append_mode else 'w'
                with open(self.file_path, mode, encoding='utf-8') as f:
                    json.dump(output_data, f, ensure_ascii=False, indent=2)
                    f.write('\n')
                    
        except Exception as e:
            self.logger.error(f"文件输出失败: {e}")
            raise SystemError(
                code=ErrorCode.OUTPUT_FILE_ERROR,
                severity=ErrorSeverity.WARNING,
                message=f"文件输出失败: {e}",
                details=f"文件路径: {self.file_path}",
                recoverable=True
            )
    
    def close(self) -> None:
        """关闭文件输出处理器（无需特殊处理）"""
        pass


# ============================================================================
# WebSocket 输出处理器
# ============================================================================

class WebSocketOutputHandler(OutputHandler):
    """WebSocket 输出处理器（本地接口）"""
    
    def __init__(self, port: int = 8765, host: str = "127.0.0.1"):
        """
        初始化 WebSocket 输出处理器
        
        Args:
            port: WebSocket 服务器端口
            host: WebSocket 服务器主机地址
        """
        self.port = port
        self.host = host
        self.logger = logging.getLogger(__name__)
        self.clients: Set[WebSocketServerProtocol] = set()
        self.server = None
        self.loop = None
        self.server_thread = None
        self._running = False
        
        # 启动 WebSocket 服务器
        self._start_server()
    
    def _start_server(self) -> None:
        """启动 WebSocket 服务器"""
        try:
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
            self.logger.info(f"WebSocket 服务器启动在 {self.host}:{self.port}")
        except Exception as e:
            self.logger.error(f"WebSocket 服务器启动失败: {e}")
            raise SystemError(
                code=ErrorCode.WEBSOCKET_ERROR,
                severity=ErrorSeverity.ERROR,
                message=f"WebSocket 服务器启动失败: {e}",
                recoverable=False
            )
    
    def _run_server(self) -> None:
        """运行 WebSocket 服务器"""
        try:
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            
            async def handler(websocket):
                """WebSocket 连接处理器"""
                self.clients.add(websocket)
                self.logger.info(f"WebSocket 客户端连接: {websocket.remote_address}")
                try:
                    await websocket.wait_closed()
                finally:
                    self.clients.discard(websocket)
                    self.logger.info(f"WebSocket 客户端断开: {websocket.remote_address}")
            
            async def start_server_async():
                """异步启动服务器"""
                self.server = await websockets.serve(handler, self.host, self.port)
                self._running = True
                self.logger.info(f"WebSocket 服务器已启动在 {self.host}:{self.port}")
                # 保持服务器运行
                await asyncio.Future()  # 永远等待，直到被取消
            
            self.loop.run_until_complete(start_server_async())
            
        except asyncio.CancelledError:
            self.logger.info("WebSocket 服务器被取消")
        except Exception as e:
            self.logger.error(f"WebSocket 服务器运行错误: {e}")
    
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """通过 WebSocket 发送转写结果"""
        if not self._running or not self.clients:
            return
        
        try:
            # 构建输出数据
            output_data = {
                "timestamp": datetime.now().isoformat(),
                "audio_segment": {
                    "start_time": segment_info.start_time,
                    "end_time": segment_info.end_time,
                    "has_speech": segment_info.has_speech
                },
                "transcription": {
                    "text": " ".join(seg.text.strip() for seg in result.segments if seg.text.strip()),
                    "segments": [
                        {
                            "text": seg.text,
                            "start": seg.start,
                            "end": seg.end,
                            "confidence": seg.confidence
                        }
                        for seg in result.segments
                    ],
                    "language": result.language,
                    "language_probability": result.language_probability,
                    "audio_duration": result.audio_duration
                }
            }
            
            message = json.dumps(output_data, ensure_ascii=False)
            
            # 异步发送消息给所有连接的客户端
            if self.loop and self._running:
                asyncio.run_coroutine_threadsafe(
                    self._broadcast_message(message), 
                    self.loop
                )
                
        except Exception as e:
            self.logger.error(f"WebSocket 输出失败: {e}")
    
    async def _broadcast_message(self, message: str) -> None:
        """广播消息给所有客户端"""
        if not self.clients:
            return
        
        # 创建客户端列表的副本以避免并发修改
        clients_copy = self.clients.copy()
        
        for client in clients_copy:
            try:
                await client.send(message)
            except websockets.exceptions.ConnectionClosed:
                self.clients.discard(client)
            except Exception as e:
                self.logger.error(f"发送消息到客户端失败: {e}")
                self.clients.discard(client)
    
    def close(self) -> None:
        """关闭 WebSocket 服务器"""
        try:
            self._running = False
            
            if self.loop and not self.loop.is_closed():
                # 取消所有任务并停止循环
                def stop_loop():
                    for task in asyncio.all_tasks(self.loop):
                        task.cancel()
                    self.loop.stop()
                
                self.loop.call_soon_threadsafe(stop_loop)
            
            if self.server_thread and self.server_thread.is_alive():
                self.server_thread.join(timeout=5.0)
            
            self.logger.info("WebSocket 服务器已关闭")
            
        except Exception as e:
            self.logger.error(f"关闭 WebSocket 服务器失败: {e}")


# ============================================================================
# 组合输出处理器
# ============================================================================

class CompositeOutputHandler(OutputHandler):
    """组合输出处理器，支持同时输出到多个目标"""
    
    def __init__(self, handlers: List[OutputHandler]):
        """
        初始化组合输出处理器
        
        Args:
            handlers: 输出处理器列表
        """
        self.handlers = handlers
        self.logger = logging.getLogger(__name__)
    
    def emit(self, result: TranscriptionResult, segment_info: AudioSegment) -> None:
        """输出转写结果到所有处理器"""
        for handler in self.handlers:
            try:
                handler.emit(result, segment_info)
            except Exception as e:
                self.logger.error(f"输出处理器 {type(handler).__name__} 失败: {e}")
                # 继续处理其他输出器，不因单个失败而停止
    
    def close(self) -> None:
        """关闭所有输出处理器"""
        for handler in self.handlers:
            try:
                handler.close()
            except Exception as e:
                self.logger.error(f"关闭输出处理器 {type(handler).__name__} 失败: {e}")
    
    def add_handler(self, handler: OutputHandler) -> None:
        """添加输出处理器"""
        self.handlers.append(handler)
    
    def remove_handler(self, handler: OutputHandler) -> None:
        """移除输出处理器"""
        if handler in self.handlers:
            self.handlers.remove(handler)


# ============================================================================
# 输出处理器工厂函数
# ============================================================================

def create_output_handler(
    console_enabled: bool = True,
    file_path: Optional[str] = None,
    websocket_port: Optional[int] = None,
    websocket_host: str = "127.0.0.1",
    show_timestamps: bool = True,
    show_confidence: bool = False
) -> OutputHandler:
    """
    根据配置创建输出处理器
    
    Args:
        console_enabled: 是否启用控制台输出
        file_path: 文件输出路径，None 表示不启用文件输出
        websocket_port: WebSocket 端口，None 表示不启用 WebSocket 输出
        websocket_host: WebSocket 主机地址
        show_timestamps: 是否在控制台显示时间戳
        show_confidence: 是否在控制台显示置信度
        
    Returns:
        OutputHandler: 配置好的输出处理器
    """
    handlers = []
    
    # 添加控制台输出处理器
    if console_enabled:
        handlers.append(ConsoleOutputHandler(
            show_timestamps=show_timestamps,
            show_confidence=show_confidence
        ))
    
    # 添加文件输出处理器
    if file_path:
        handlers.append(FileOutputHandler(file_path))
    
    # 添加 WebSocket 输出处理器
    if websocket_port:
        handlers.append(WebSocketOutputHandler(
            port=websocket_port,
            host=websocket_host
        ))
    
    # 根据处理器数量返回合适的处理器
    if len(handlers) == 0:
        # 默认返回控制台输出处理器
        return ConsoleOutputHandler()
    elif len(handlers) == 1:
        return handlers[0]
    else:
        return CompositeOutputHandler(handlers)