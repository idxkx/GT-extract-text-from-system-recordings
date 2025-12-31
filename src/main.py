# CLI 入口点
"""
本地音频转文本系统的命令行入口点。
提供命令行参数解析、配置文件加载和信号处理功能。
"""

import argparse
import logging
import sys
import signal
import time
from pathlib import Path
from typing import Optional

import sys
from pathlib import Path

# 添加 src 目录到路径以支持直接运行
if __name__ == '__main__':
    src_path = Path(__file__).parent
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))

from config import ConfigManager
from app import Application
from models import AppConfig, SystemError, ErrorSeverity


def setup_logging(verbose: bool = False, log_file: Optional[str] = None) -> None:
    """
    设置日志配置
    
    Args:
        verbose: 是否启用详细日志
        log_file: 日志文件路径，None 表示只输出到控制台
    """
    log_level = logging.DEBUG if verbose else logging.INFO
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # 配置根日志记录器
    logging.basicConfig(
        level=log_level,
        format=log_format,
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 如果指定了日志文件，添加文件处理器
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(log_level)
            file_handler.setFormatter(logging.Formatter(log_format))
            logging.getLogger().addHandler(file_handler)
            logging.info(f"日志将同时输出到文件: {log_file}")
        except Exception as e:
            logging.warning(f"无法创建日志文件 {log_file}: {e}")
    
    # 设置第三方库的日志级别
    logging.getLogger('faster_whisper').setLevel(logging.WARNING)
    logging.getLogger('torch').setLevel(logging.WARNING)
    logging.getLogger('transformers').setLevel(logging.WARNING)


def create_argument_parser() -> argparse.ArgumentParser:
    """
    创建命令行参数解析器
    
    Returns:
        argparse.ArgumentParser: 参数解析器
    """
    parser = argparse.ArgumentParser(
        prog='local-audio-transcription',
        description='本地音频转文本系统 - 实时转写 Windows 系统音频输出',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  %(prog)s                          # 使用默认配置启动
  %(prog)s -c custom.yaml           # 使用自定义配置文件
  %(prog)s --create-config          # 创建默认配置文件
  %(prog)s -v                       # 启用详细日志
  %(prog)s --log-file app.log       # 将日志输出到文件
  %(prog)s --list-devices           # 列出可用的音频设备

配置文件格式:
  系统使用 YAML 格式的配置文件，包含音频采集、分段处理、
  语音识别模型和输出格式等设置。使用 --create-config 
  可以生成包含所有默认值的配置文件模板。

注意事项:
  - 系统需要 Windows 10/11 支持 WASAPI Loopback
  - 首次运行会下载 Whisper 模型文件（约 100MB-1GB）
  - 建议在有 GPU 的机器上使用 CUDA 加速
  - 使用 Ctrl+C 可以优雅停止程序
        """
    )
    
    # 配置相关参数
    parser.add_argument(
        '-c', '--config',
        type=str,
        default='config.yaml',
        help='配置文件路径 (默认: config.yaml)'
    )
    
    parser.add_argument(
        '--create-config',
        action='store_true',
        help='创建默认配置文件并退出'
    )
    
    # 日志相关参数
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='启用详细日志输出'
    )
    
    parser.add_argument(
        '--log-file',
        type=str,
        help='日志文件路径（可选）'
    )
    
    # 设备相关参数
    parser.add_argument(
        '--list-devices',
        action='store_true',
        help='列出可用的音频设备并退出'
    )
    
    # 模型相关参数
    parser.add_argument(
        '--model-size',
        type=str,
        choices=['tiny', 'base', 'small', 'medium', 'large-v2', 'large-v3'],
        help='覆盖配置文件中的模型大小设置'
    )
    
    parser.add_argument(
        '--device',
        type=str,
        choices=['cpu', 'cuda'],
        help='覆盖配置文件中的设备设置'
    )
    
    parser.add_argument(
        '--language',
        type=str,
        help='指定识别语言（如 zh, en），覆盖配置文件设置'
    )
    
    # 输出相关参数
    parser.add_argument(
        '--no-console',
        action='store_true',
        help='禁用控制台输出'
    )
    
    parser.add_argument(
        '--output-file',
        type=str,
        help='输出文件路径，覆盖配置文件设置'
    )
    
    parser.add_argument(
        '--websocket-port',
        type=int,
        help='WebSocket 服务端口，覆盖配置文件设置'
    )
    
    # 其他参数
    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 1.0.0'
    )
    
    return parser


def list_audio_devices() -> None:
    """列出可用的音频设备"""
    try:
        from audio.capture import AudioCaptureModule
        
        print("正在扫描音频设备...")
        capture = AudioCaptureModule()
        devices = capture.list_loopback_devices()
        
        if not devices:
            print("未找到支持 Loopback 的音频设备")
            return
        
        print(f"\n找到 {len(devices)} 个可用的音频输出设备:")
        print("-" * 80)
        print(f"{'索引':<6} {'设备名称':<40} {'采样率':<10} {'声道':<6} {'Loopback'}")
        print("-" * 80)
        
        for device in devices:
            loopback_str = "是" if device.is_loopback else "否"
            print(f"{device.index:<6} {device.name[:38]:<40} {device.sample_rate:<10} {device.channels:<6} {loopback_str}")
        
        print("-" * 80)
        print("\n使用说明:")
        print("1. 在配置文件中设置 audio.device_index 为对应的索引值")
        print("2. 设置为 null 表示使用系统默认输出设备")
        print("3. 只有支持 Loopback 的设备才能捕获系统音频")
        
    except Exception as e:
        print(f"列出音频设备时出错: {e}")
        sys.exit(1)


def load_and_override_config(args: argparse.Namespace) -> AppConfig:
    """
    加载配置文件并应用命令行参数覆盖
    
    Args:
        args: 解析后的命令行参数
        
    Returns:
        AppConfig: 最终的配置对象
    """
    config_path = Path(args.config)
    
    # 加载配置文件
    try:
        if config_path.exists():
            config = ConfigManager.load(config_path)
            logging.info(f"已加载配置文件: {config_path}")
        else:
            logging.warning(f"配置文件不存在: {config_path}，使用默认配置")
            config = AppConfig()
    except SystemError as e:
        if e.severity == ErrorSeverity.CRITICAL:
            logging.error(f"配置加载失败: {e.message}")
            if e.details:
                logging.error(f"详细信息: {e.details}")
            sys.exit(1)
        else:
            logging.warning(f"配置加载警告: {e.message}，使用默认配置")
            config = AppConfig()
    
    # 应用命令行参数覆盖
    if args.model_size:
        config.model.size = args.model_size
        logging.info(f"模型大小覆盖为: {args.model_size}")
    
    if args.device:
        config.model.device = args.device
        logging.info(f"设备覆盖为: {args.device}")
    
    if args.language:
        config.model.language = args.language
        logging.info(f"语言覆盖为: {args.language}")
    
    if args.no_console:
        config.output.console = False
        logging.info("控制台输出已禁用")
    
    if args.output_file:
        config.output.file_path = args.output_file
        logging.info(f"输出文件覆盖为: {args.output_file}")
    
    if args.websocket_port:
        config.output.websocket_port = args.websocket_port
        logging.info(f"WebSocket 端口覆盖为: {args.websocket_port}")
    
    return config


def main() -> int:
    """
    主函数
    
    Returns:
        int: 退出代码，0 表示成功
    """
    # 解析命令行参数
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # 设置日志
    setup_logging(args.verbose, args.log_file)
    
    # 处理特殊命令
    if args.create_config:
        config_path = Path(args.config)
        try:
            ConfigManager.create_default(config_path)
            print(f"默认配置文件已创建: {config_path}")
            print("请根据需要修改配置文件，然后重新运行程序")
            return 0
        except Exception as e:
            print(f"创建配置文件失败: {e}")
            return 1
    
    if args.list_devices:
        list_audio_devices()
        return 0
    
    # 加载配置
    try:
        config = load_and_override_config(args)
    except Exception as e:
        logging.error(f"配置处理失败: {e}")
        return 1
    
    # 创建并启动应用程序
    app = None
    try:
        logging.info("正在初始化本地音频转文本系统...")
        app = Application(config)
        
        logging.info("系统初始化完成，正在启动...")
        app.start()
        
        # 主循环 - 等待信号或用户中断
        try:
            while app.is_running():
                time.sleep(1.0)
        except KeyboardInterrupt:
            logging.info("收到用户中断信号")
        
        return 0
        
    except SystemError as e:
        logging.error(f"系统错误: {e.message}")
        if e.details:
            logging.error(f"详细信息: {e.details}")
        return 1
    except Exception as e:
        logging.error(f"未预期的错误: {e}")
        return 1
    finally:
        # 确保应用程序正确停止
        if app:
            try:
                app.stop()
            except Exception as e:
                logging.error(f"停止应用程序时出错: {e}")


def signal_handler(signum: int, frame) -> None:
    """
    信号处理函数（备用）
    
    Args:
        signum: 信号编号
        frame: 当前栈帧
    """
    logging.info(f"收到信号 {signum}，正在退出...")
    # 这里不需要做特殊处理，因为 Application 类已经设置了信号处理
    # 这个函数主要是为了确保在 Application 初始化之前也能处理信号


if __name__ == '__main__':
    # 设置基本的信号处理（在 Application 初始化之前）
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 运行主函数
    exit_code = main()
    sys.exit(exit_code)